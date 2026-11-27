"""Rørbots isolerede Python-analysemiljø.

Ansvar:
    Udføre Python-baserede analyser i et separat Bubblewrap-miljø.

Input:
    Python-kode, JSON-kompatible data og separate
    analyseparametre.

Output:
    Struktureret analyseresultat samt tekniske kørselsoplysninger.

Sikkerhed:
    Ingen direkte adgang til C5, PostgreSQL, projektfiler
    eller eksternt netværk.
    Begrænset eksekveringstid, hukommelse og output.

Status:
    Udviklingsmodul.
    Kun godkendt til kontrollerede udviklingstests.
    Ikke sikkerhedsgodkendt til vilkårlig AI-genereret kode.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
import time

from typing import Any

from projektstyring.backend.roerbot_analysis_security import (
    SECCOMP_BOOTSTRAP,
    SECURITY_POLICY_VERSION,
)


BWRAP_PATH = "/usr/bin/bwrap"
PYTHON_PATH = "/usr/bin/python"

MAX_CODE_BYTES = 64 * 1024
MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_PARAMETER_BYTES = 64 * 1024
MAX_OUTPUT_BYTES = 1024 * 1024

MAX_MEMORY_BYTES = 512 * 1024 * 1024
MAX_TEMP_BYTES = 16 * 1024 * 1024

MAX_CPU_SECONDS = 5
MAX_RUNTIME_SECONDS = 10

SANDBOX_VERSION = "1.3-development"


class AnalysisSandboxError(RuntimeError):
    """Analyse kunne ikke gennemføres forsvarligt."""


# Dette program er en fast del af vores egen backend.
# Det genereres ikke af AI.
#
# Ressourcegrænser etableres, før analyseprogrammet udføres.

SANDBOX_BOOTSTRAP = """
import json
import resource
import sys

resource.setrlimit(
    resource.RLIMIT_AS,
    ({memory}, {memory}),
)

resource.setrlimit(
    resource.RLIMIT_CPU,
    ({cpu}, {cpu}),
)

resource.setrlimit(
    resource.RLIMIT_FSIZE,
    ({output}, {output}),
)

resource.setrlimit(
    resource.RLIMIT_CORE,
    (0, 0),
)

resource.setrlimit(
    resource.RLIMIT_NOFILE,
    (64, 64),
)

{security_bootstrap}

payload = json.load(sys.stdin)


namespace = {{
    "__name__": "__analysis__",
    "data": payload["data"],
    "parameters": payload["parameters"],
}}

compiled = compile(
    payload["code"],
    "<roerbot_analysis>",
    "exec",
)

exec(compiled, namespace, namespace)

if "result" not in namespace:
    raise ValueError(
        "Analyseprogrammet har ikke defineret result."
    )

json.dump(
    namespace["result"],
    sys.stdout,
    ensure_ascii=False,
    allow_nan=False,
)
""".format(
    memory=MAX_MEMORY_BYTES,
    cpu=MAX_CPU_SECONDS,
    output=MAX_OUTPUT_BYTES,
    security_bootstrap=SECCOMP_BOOTSTRAP,
)


def _build_command() -> list[str]:
    """Opbyg fast sandbox-konfiguration.

    AI kan ikke ændre argumenter, mounts eller miljøvariabler.
    """

    return [
        BWRAP_PATH,
        "--unshare-all",
        "--unshare-user",
        "--unshare-pid",
        "--unshare-net",
        "--unshare-ipc",
        "--disable-userns",
        "--die-with-parent",
        "--new-session",
        "--cap-drop", "ALL",
        "--clearenv",
        "--ro-bind", "/usr", "/usr",
        "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib", "/lib64",
        "--symlink", "usr/bin", "/bin",
        "--proc", "/proc",
        "--dev", "/dev",
        "--size", str(MAX_TEMP_BYTES),
        "--tmpfs", "/tmp",
        "--dir", "/work",
        "--chdir", "/work",
        "--remount-ro", "/",
        "--setenv", "PATH", "/usr/bin",
        "--setenv", "HOME", "/work",
        PYTHON_PATH,
        "-I",
        "-B",
        "-c",
        SANDBOX_BOOTSTRAP,
    ]


def _fingerprint(value: bytes) -> str:
    """Beregn deterministisk SHA-256-fingeraftryk."""

    return hashlib.sha256(value).hexdigest()


def execute_analysis(
    code: str,
    data: Any,
    *,
    parameters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Udfør en kontrolleret analyse i Bubblewrap.

    Analyseprogrammet modtager variablerne data og
    parameters og placerer sit JSON-kompatible resultat
    i variablen result.

    Parametre overfoeres som data, aldrig som programkode.
    Faglig parametervalidering foretages inden eksekvering.

    Inputfingeraftrykket vedroerer fortsat alene data.
    Parameterfingeraftrykket identificerer parametrene.
    Eksekveringsfingeraftrykket omfatter hele inputpakken.

    Returnerer resultat og tekniske sporbarhedsoplysninger.

    Funktionen foretager ingen databaseændringer og
    gemmer ikke inputdata eller analyseprogrammer permanent.

    Må foreløbig kun anvendes til kontrollerede tests.
    """

    if not isinstance(code, str) or not code.strip():
        raise AnalysisSandboxError(
            "Analyseprogrammet mangler."
        )

    code_bytes = code.encode("utf-8")

    if len(code_bytes) > MAX_CODE_BYTES:
        raise AnalysisSandboxError(
            "Analyseprogrammet er for stort."
        )

    try:
        data_bytes = json.dumps(
            data,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")

    except (TypeError, ValueError) as error:
        raise AnalysisSandboxError(
            "Inputdata er ikke JSON-kompatible."
        ) from error

    if len(data_bytes) > MAX_INPUT_BYTES:
        raise AnalysisSandboxError(
            "Datagrundlaget er for stort."
        )

    # --------------------------------------------------------
    # SEPARATE ANALYSEPARAMETRE
    # --------------------------------------------------------
    #
    # Sandkassen kontrollerer transportformat og stoerrelse.
    # Parameterkontrakten kontrolleres af det kaldende lag.
    #
    # Parametre indsaettes aldrig direkte i programkoden.

    if parameters is None:
        parameters = {}

    if not isinstance(parameters, dict):
        raise AnalysisSandboxError(
            "Analyseparametre skal vaere et JSON-objekt."
        )

    if any(
        not isinstance(key, str)
        or not key.strip()
        for key in parameters
    ):
        raise AnalysisSandboxError(
            "Ugyldigt parameternavn."
        )

    try:
        parameter_bytes = json.dumps(
            parameters,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
        ).encode("utf-8")

    except (TypeError, ValueError, RecursionError) as error:
        raise AnalysisSandboxError(
            "Analyseparametre er ikke JSON-kompatible."
        ) from error

    if len(parameter_bytes) > MAX_PARAMETER_BYTES:
        raise AnalysisSandboxError(
            "Analyseparametrene er for store."
        )

    if (
        parameters
        and len(data_bytes) + len(parameter_bytes)
        > MAX_INPUT_BYTES
    ):
        raise AnalysisSandboxError(
            "Det samlede datagrundlag er for stort."
        )

    payload = json.dumps(
        {
            "code": code,
            "data": data,
            "parameters": parameters,
        },
        ensure_ascii=False,
        sort_keys=True,
        allow_nan=False,
    ).encode("utf-8")

    command = _build_command()

    started = time.monotonic()

    # Midlertidige filer anvendes frem for ubegrænsede
    # output-pipes. Filstørrelsen begrænses i sandboxen.
    #
    # Ingen af filernes stier monteres i sandboxen.
    # Kun standard input, output og error overføres.

    with (
        tempfile.TemporaryFile() as output_file,
        tempfile.TemporaryFile() as error_file,
        open(f"/proc/self/fd/{output_file.fileno()}", "wb") as sandbox_stdout,
        open(f"/proc/self/fd/{error_file.fileno()}", "wb") as sandbox_stderr,
    ):

        try:
            completed = subprocess.run(
                command,
                input=payload,
                stdout=sandbox_stdout,
                stderr=sandbox_stderr,
                timeout=MAX_RUNTIME_SECONDS,
                close_fds=True,
                env={
                    "PATH": "/usr/bin",
                    "LC_ALL": "C",
                },
                check=False,
            )

        except subprocess.TimeoutExpired as error:
            raise AnalysisSandboxError(
                "Analysens maksimale køretid blev overskredet."
            ) from error

        except OSError as error:
            raise AnalysisSandboxError(
                "Sandboxen kunne ikke startes."
            ) from error

        output_file.seek(0)
        error_file.seek(0)

        output_bytes = output_file.read(
            MAX_OUTPUT_BYTES + 1
        )

        error_bytes = error_file.read(
            MAX_OUTPUT_BYTES + 1
        )

    elapsed = time.monotonic() - started

    if len(output_bytes) >= MAX_OUTPUT_BYTES:
        raise AnalysisSandboxError(
            "Analysens output er for stort."
        )

    if len(error_bytes) >= MAX_OUTPUT_BYTES:
        raise AnalysisSandboxError(
            "Analysens fejloutput er for stort."
        )

    if completed.returncode != 0:
        details = error_bytes.decode(
            "utf-8",
            errors="replace",
        )[-2000:]

        raise AnalysisSandboxError(
            "Analyseprogrammet fejlede med exitkode "
            + str(completed.returncode)
            + ": "
            + details
        )

    try:
        result = json.loads(output_bytes)

    except (ValueError, UnicodeError) as error:
        raise AnalysisSandboxError(
            "Analyseprogrammet returnerede ugyldig JSON."
        ) from error

    return {
        "sandbox_version": SANDBOX_VERSION,
        "security_policy_version": SECURITY_POLICY_VERSION,
        "execution_status": "completed",
        "execution_seconds": round(elapsed, 6),
        "code_fingerprint": _fingerprint(code_bytes),
        "input_fingerprint": _fingerprint(data_bytes),
        "parameter_fingerprint": _fingerprint(parameter_bytes),
        "execution_fingerprint": _fingerprint(payload),
        "parameter_bytes": len(parameter_bytes),
        "output_fingerprint": _fingerprint(output_bytes),
        "code_bytes": len(code_bytes),
        "input_bytes": len(data_bytes),
        "output_bytes": len(output_bytes),
        "result": result,
        "production_security_approved": False,
        "business_meaning_verified": False,
    }

"""Systemkaldsfiltrering til Rørbots analysemiljø.

Ansvar:
    Definere og etablere en restriktiv Seccomp-politik
    inden udførelse af ikke-betroet analysekode.

Arkitektur:
    Sikkerhedspolitikken fastlægges af backend.
    AI har ingen indflydelse på tilladte systemkald.

Begrænsninger:
    Enkeltprocesbaseret analyse.
    Ingen underprocesser eller ekstra tråde.
    Ingen netværkssockets.
    Ingen ændring af namespaces eller ressourcegrænser.

Status:
    Udviklingsversion til kontrollerede sikkerhedstests.
"""

SECURITY_POLICY_VERSION = "1.0"


# Tilladte systemkald til almindelig Python-baseret
# databehandling i det isolerede Bubblewrap-miljø.

ALLOWED_SYSCALLS = (
    # Filadgang inden for det isolerede filsystem.
    "read",
    "write",
    "readv",
    "writev",
    "pread64",
    "close",
    "openat",
    "lseek",
    "fstat",
    "newfstatat",
    "stat",
    "lstat",
    "statx",
    "getdents64",
    "readlink",
    "readlinkat",
    "access",
    "faccessat",
    "faccessat2",
    "getcwd",
    "fstatfs",
    "statfs",

    # Hukommelseshåndtering.
    "brk",
    "mmap",
    "munmap",
    "mprotect",
    "mremap",
    "madvise",

    # Tid og tilfældige værdier.
    "clock_gettime",
    "clock_getres",
    "gettimeofday",
    "clock_nanosleep",
    "nanosleep",
    "getrandom",

    # Identifikation.
    "getpid",
    "getppid",
    "gettid",
    "getuid",
    "geteuid",
    "getgid",
    "getegid",
    "uname",

    # Python-runtime.
    "futex",
    "sched_yield",
    "sched_getaffinity",
    "rt_sigaction",
    "rt_sigprocmask",
    "rt_sigreturn",
    "sigaltstack",

    # Kontrolleret afslutning.
    "exit",
    "exit_group",
)


# Fast bootstrap-kode, som udføres inde i sandboxen.
# Der etableres ingen forbindelse til backend herfra.

SECCOMP_BOOTSTRAP = """
def install_analysis_security():

    import ctypes
    import errno

    lib = ctypes.CDLL(
        "/usr/lib/libseccomp.so.2",
        use_errno=True,
    )

    lib.seccomp_init.argtypes = [
        ctypes.c_uint32,
    ]

    lib.seccomp_init.restype = ctypes.c_void_p

    lib.seccomp_release.argtypes = [
        ctypes.c_void_p,
    ]

    lib.seccomp_release.restype = None

    lib.seccomp_syscall_resolve_name.argtypes = [
        ctypes.c_char_p,
    ]

    lib.seccomp_syscall_resolve_name.restype = (
        ctypes.c_int
    )

    lib.seccomp_rule_add_array.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint,
        ctypes.c_void_p,
    ]

    lib.seccomp_rule_add_array.restype = (
        ctypes.c_int
    )

    lib.seccomp_load.argtypes = [
        ctypes.c_void_p,
    ]

    lib.seccomp_load.restype = ctypes.c_int

    SCMP_ACT_ALLOW = 0x7FFF0000

    SCMP_ACT_ERRNO = (
        0x00050000 | errno.EPERM
    )

    context = lib.seccomp_init(
        SCMP_ACT_ERRNO
    )

    if not context:
        raise RuntimeError(
            "Seccomp kunne ikke initialiseres."
        )

    try:

        for name in ALLOWED_SYSCALLS:

            number = (
                lib.seccomp_syscall_resolve_name(
                    name.encode("ascii")
                )
            )

            if number < 0:
                raise RuntimeError(
                    "Ukendt systemkald: " + name
                )

            status = lib.seccomp_rule_add_array(
                context,
                SCMP_ACT_ALLOW,
                number,
                0,
                None,
            )

            if status != 0:
                raise RuntimeError(
                    "Seccomp-regel fejlede: "
                    + name
                    + ": "
                    + str(status)
                )

        status = lib.seccomp_load(context)

        if status != 0:
            raise RuntimeError(
                "Seccomp-filter kunne ikke aktiveres: "
                + str(status)
            )

    finally:
        lib.seccomp_release(context)


install_analysis_security()
"""

SECCOMP_BOOTSTRAP = (
    "ALLOWED_SYSCALLS = "
    + repr(ALLOWED_SYSCALLS)
    + "\n"
    + SECCOMP_BOOTSTRAP
)

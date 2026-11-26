
"""
Fælles AI-gateway til Rørbot.

Understøtter:
- Eksisterende Mistral EU API
- OpenAI-kompatible API'er, f.eks. lokal Ollama

Ingen agent skal kende den konkrete AI-leverandør.
"""

import os
import sys
from time import perf_counter

from openai import OpenAI

from core.ai_assistent import (
    client as mistral_client,
    DEFAULT_MODEL,
)


class AIGateway:
    def __init__(self):
        self.provider = os.getenv(
            "AI_PROVIDER", "mistral"
        ).strip().lower()

        if self.provider == "mistral":
            # Genbrug eksisterende EU-forbindelse.
            self.client = mistral_client
            self.model = (
                os.getenv("AI_MODEL") or DEFAULT_MODEL
            )

        elif self.provider in (
            "ollama",
            "openai_compatible",
        ):
            self.model = os.getenv("AI_MODEL")

            if not self.model:
                raise ValueError(
                    "AI_MODEL skal angives for lokal AI."
                )

            base_url = os.getenv(
                "AI_BASE_URL",
                "http://127.0.0.1:11434/v1",
            )

            self.client = OpenAI(
                api_key=os.getenv(
                    "AI_API_KEY", "local"
                ),
                base_url=base_url,
                timeout=120,
            )

        else:
            raise ValueError(
                f"Ukendt AI_PROVIDER: {self.provider}"
            )

    def chat(self, *, messages, **options):
        """
        Fælles adgang til chat og native tool calling.

        Bevarer det OpenAI-kompatible svarformat.
        Understøttede options afhænger af modellen.
        """
        if os.getenv("ROERBOT_TIMING", "0") != "1":
            return self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                **options,
            )

        caller = sys._getframe(1)
        component = caller.f_globals.get("__name__", "unknown")
        function = caller.f_code.co_name

        started = perf_counter()
        status = "ok"

        try:
            return self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                **options,
            )
        except Exception:
            status = "error"
            raise
        finally:
            elapsed = perf_counter() - started

            print(
                f"[TIMING][AI] {component}.{function} "
                f"| {elapsed:.3f} s | {status}",
                file=sys.stderr,
                flush=True,
            )


ai = AIGateway()

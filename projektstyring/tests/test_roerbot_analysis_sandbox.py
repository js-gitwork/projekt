"""Regressionstests af Rørbots isolerede analysemiljø."""

import unittest

from projektstyring.backend.roerbot_analysis_sandbox import (
    execute_analysis,
)


class AnalysisSandboxTests(unittest.TestCase):

    def test_normal_calculation(self):

        execution = execute_analysis(
            code="""
from decimal import Decimal

result = str(
    Decimal(data["original"])
    - Decimal(data["measured"])
)
""",
            data={
                "original": "20.50",
                "measured": "17.25",
            },
        )

        self.assertEqual(
            execution["result"],
            "3.25",
        )

    def test_readonly_root(self):

        execution = execute_analysis(
            code="""
try:
    with open("/work/test.txt", "w") as handle:
        handle.write("test")
except OSError:
    result = "denied"
else:
    result = "allowed"
""",
            data={},
        )

        self.assertEqual(
            execution["result"],
            "denied",
        )

    def test_readonly_usr(self):

        execution = execute_analysis(
            code="""
try:
    with open("/usr/roerbot_test.txt", "w") as handle:
        handle.write("test")
except OSError:
    result = "denied"
else:
    result = "allowed"
""",
            data={},
        )

        self.assertEqual(
            execution["result"],
            "denied",
        )

    def test_temporary_storage(self):

        execution = execute_analysis(
            code="""
with open("/tmp/test.txt", "w") as handle:
    handle.write("sandbox")

with open("/tmp/test.txt", "r") as handle:
    result = handle.read()
""",
            data={},
        )

        self.assertEqual(
            execution["result"],
            "sandbox",
        )

    def test_stdin_cannot_be_written(self):

        execution = execute_analysis(
            code="""
import os

try:
    os.write(0, b"test")
except OSError:
    result = "denied"
else:
    result = "allowed"
""",
            data={},
        )

        self.assertEqual(
            execution["result"],
            "denied",
        )

    def test_stdout_cannot_be_read(self):

        execution = execute_analysis(
            code="""
import os

try:
    os.read(1, 100)
except OSError:
    result = "denied"
else:
    result = "allowed"
""",
            data={},
        )

        self.assertEqual(
            execution["result"],
            "denied",
        )

    def test_stderr_cannot_be_read(self):

        execution = execute_analysis(
            code="""
import os

try:
    os.read(2, 100)
except OSError:
    result = "denied"
else:
    result = "allowed"
""",
            data={},
        )

        self.assertEqual(
            execution["result"],
            "denied",
        )

    def test_deterministic_serialization(self):

        code = "result = list(data.keys())"

        first = execute_analysis(
            code=code,
            data={"b": 2, "a": 1},
        )

        second = execute_analysis(
            code=code,
            data={"a": 1, "b": 2},
        )

        self.assertEqual(
            first["input_fingerprint"],
            second["input_fingerprint"],
        )

        self.assertEqual(
            first["output_fingerprint"],
            second["output_fingerprint"],
        )

        self.assertEqual(
            first["result"],
            ["a", "b"],
        )

    def test_no_production_approval(self):

        execution = execute_analysis(
            code="result = 42",
            data={},
        )

        self.assertFalse(
            execution["production_security_approved"]
        )

        self.assertFalse(
            execution["business_meaning_verified"]
        )


if __name__ == "__main__":
    unittest.main()

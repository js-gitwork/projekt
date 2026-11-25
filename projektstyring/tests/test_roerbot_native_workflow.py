
"""Test native-agentens samlede værktøjsrute uden eksterne kald."""

from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import patch

from projektstyring.backend import roerbot_native_pilot as pilot


def make_response(name, arguments, number):
    """Simulér ét native Mistral-værktøjskald."""

    call_id = f"test-call-{number}"

    call = SimpleNamespace(
        id=call_id,
        function=SimpleNamespace(
            name=name,
            arguments=json.dumps(arguments),
        ),
    )

    message = SimpleNamespace(
        tool_calls=[call],
        content=None,
        model_dump=lambda **kwargs: {
            "role": "assistant",
            "tool_calls": [
                {
                    "id": call_id,
                    "type": "function",
                    "function": {
                        "name": name,
                        "arguments": json.dumps(arguments),
                    },
                }
            ],
        },
    )

    return SimpleNamespace(
        choices=[SimpleNamespace(message=message)]
    )


class TestNativeWorkflow(unittest.TestCase):

    def test_discovery_read_and_clarification(self):
        responses = [
            make_response(
                "discover_project_tables",
                {"search": "ETPRO"},
                1,
            ),
            make_response(
                "describe_table",
                {"table": "ETPRODAG"},
                2,
            ),
            make_response(
                "read_project_rows",
                {
                    "table": "ETPRODAG",
                    "columns": [
                        "ROWNUMBER",
                        "OPGAVE",
                        "COSTTYPE",
                    ],
                },
                3,
            ),
            make_response(
                "request_clarification",
                {
                    "question": (
                        "Hvad betyder opgavekoderne "
                        "i ETPRODAG?"
                    ),
                    "context": (
                        "Der findes flere opgavekoder, "
                        "men deres betydning er ukendt."
                    ),
                    "options": [
                        "Koderne beskriver arbejdsaktiviteter",
                        "Koderne beskriver omkostningsarter",
                        "De har en anden betydning",
                    ],
                    "evidence": [
                        "ETPRODAG har feltet OPGAVE.",
                        "Eksempeldata indeholder flere koder.",
                    ],
                    "missing_information": (
                        "En verificeret kodeforklaring."
                    ),
                },
                4,
            ),
        ]

        metadata = [
            {"column_name": "ROWNUMBER", "data_type": "int"},
            {"column_name": "PROJNUMBER", "data_type": "varchar"},
            {"column_name": "OPGAVE", "data_type": "int"},
            {"column_name": "COSTTYPE", "data_type": "int"},
        ]

        project_result = {
            "project_id": "V167310",
            "tables": [
                {
                    "schema_name": "dbo",
                    "table_name": "ETPRODAG",
                    "row_count": 2,
                }
            ],
            "tables_checked": 1,
            "errors": [],
        }

        read_result = {
            "source": "c5",
            "table": "ETPRODAG",
            "project_id": "V167310",
            "rows": [
                {
                    "ROWNUMBER": 1,
                    "OPGAVE": 17,
                    "COSTTYPE": 0,
                },
                {
                    "ROWNUMBER": 2,
                    "OPGAVE": 23,
                    "COSTTYPE": 0,
                },
            ],
            "returned_rows": 2,
            "total_rows": 2,
            "limit": 100,
            "offset": 0,
            "has_more": False,
        }

        output = io.StringIO()

        with (
            patch.object(
                pilot,
                "initialize_knowledge_source",
            ),
            patch.object(
                pilot.ai,
                "chat",
                side_effect=responses,
            ) as chat,
            patch.object(
                pilot,
                "execute_discovery_tool",
                return_value=project_result,
            ) as discovery,
            patch.object(
                pilot,
                "describe_c5_table",
                return_value=metadata,
            ) as describe,
            patch.object(
                pilot,
                "read_project_data",
                return_value=read_result,
            ) as reader,
            redirect_stdout(output),
        ):
            pilot.main(
                question=(
                    "Undersøg opgavekoderne i ETPRODAG "
                    "på projekt V167310."
                ),
                project_id="V167310",
            )

        self.assertEqual(chat.call_count, 4)

        discovery.assert_called_once_with(
            "discover_project_tables",
            {"search": "ETPRO"},
            project_id="V167310",
        )

        self.assertGreaterEqual(
            describe.call_count,
            1,
        )

        reader.assert_called_once_with(
            table="ETPRODAG",
            project_id="V167310",
            columns=[
                "ROWNUMBER",
                "OPGAVE",
                "COSTTYPE",
            ],
            limit=100,
            offset=0,
        )

        text = output.getvalue()

        self.assertIn(
            "RØRBOT BEDER OM AFKLARING",
            text,
        )
        self.assertIn(
            "Hvad betyder opgavekoderne",
            text,
        )
        self.assertIn(
            "needs_clarification",
            text,
        )
        self.assertIn("Gemt: False", text)

        print("Projektopdagelse: OK")
        print("Tabelbeskrivelse: OK")
        print("Generel projektlæsning: OK")
        print("Afklaringsfunktion: OK")
        print("Agenten stoppede efter fire kald: OK")


if __name__ == "__main__":
    unittest.main(verbosity=2)

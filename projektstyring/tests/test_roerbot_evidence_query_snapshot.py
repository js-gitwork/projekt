"""Tests af integritetskontrol for evidensforespørgsler."""

import unittest

from copy import deepcopy

from projektstyring.backend.roerbot_evidence_query import (
    create_evidence_query,
    execute_evidence_query,
    validate_evidence_query_snapshot,
)


def make_entry(
    key,
    classification,
    description,
    **definition,
):

    return {
        "knowledge_key": key,
        "knowledge_type": "field_meaning",
        "description": description,
        "definition": definition,
        "verification_status": "discovered",
        "source_assessment": {
            "classification": classification,
        },
    }


class EvidenceSnapshotTests(unittest.TestCase):

    def setUp(self):

        self.index = {
            "entries": {
                "direct": make_entry(
                    "direct",
                    "documented_field_metadata",
                    "Opmålt længde",
                    table="TESTTABLE",
                    field="MEASURED",
                ),
            }
        }

        self.query = create_evidence_query(
            project_id="VTEST",
            concepts=["Opmålt længde"],
            fields=["TESTTABLE.MEASURED"],
            required_keys=["direct"],
        )

        original = execute_evidence_query(
            query=self.query,
            knowledge_index=self.index,
        )

        self.original_fingerprint = original[
            "context_fingerprint"
        ]

    def validate(self, index=None):

        return validate_evidence_query_snapshot(
            query=self.query,
            expected_fingerprint=(
                self.original_fingerprint
            ),
            knowledge_index=(
                self.index
                if index is None
                else index
            ),
        )

    def test_unchanged_snapshot(self):

        result = self.validate()

        self.assertTrue(result["valid"])

        self.assertFalse(
            result["requires_review"]
        )

    def test_changed_direct_evidence(self):

        changed = deepcopy(self.index)

        changed["entries"]["direct"][
            "description"
        ] = "Ændret feltbetydning"

        result = self.validate(changed)

        self.assertFalse(result["valid"])

        self.assertTrue(
            result["requires_review"]
        )

        self.assertIn(
            "evidence_query_context_changed",
            result["issues"],
        )

    def test_irrelevant_metadata(self):

        changed = deepcopy(self.index)

        changed["entries"]["unrelated"] = make_entry(
            "unrelated",
            "documented_field_metadata",
            "Valutakurs",
            table="PAYMENTTABLE",
            field="RATE",
        )

        result = self.validate(changed)

        self.assertTrue(result["valid"])

    def test_removed_required_evidence(self):

        changed = deepcopy(self.index)

        del changed["entries"]["direct"]

        result = self.validate(changed)

        self.assertFalse(result["valid"])

        self.assertIn(
            "evidence_query_incomplete",
            result["issues"],
        )

        self.assertEqual(
            result["missing_required_keys"],
            ["direct"],
        )

    def test_new_conflicting_binding(self):

        changed = deepcopy(self.index)

        changed["entries"]["alternative"] = make_entry(
            "alternative",
            "reviewed_field_binding",
            "Alternativ opmålt længde",
            table="TESTTABLE",
            field="OTHER",
            concept="Opmålt længde",
            meaning="En alternativ feltfortolkning",
            project="VTEST",
        )

        result = self.validate(changed)

        self.assertFalse(result["valid"])

        self.assertTrue(
            result["requires_review"]
        )

    def test_invalid_fingerprint(self):

        with self.assertRaises(ValueError):

            validate_evidence_query_snapshot(
                query=self.query,
                expected_fingerprint="invalid",
                knowledge_index=self.index,
            )

    def test_no_automatic_business_verification(self):

        result = self.validate()

        self.assertTrue(result["valid"])

        self.assertFalse(
            result["business_meaning_verified"]
        )

    def test_input_not_modified(self):

        original = deepcopy(self.index)

        self.validate()

        self.assertEqual(
            original,
            self.index,
        )


if __name__ == "__main__":
    unittest.main()

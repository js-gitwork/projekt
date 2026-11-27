"""Deterministiske tests af Rørbots evidensforespørgsler."""

import unittest

from copy import deepcopy

from projektstyring.backend.roerbot_evidence_query import (
    create_evidence_query,
    execute_evidence_query,
)


def entry(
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


class EvidenceQueryTests(unittest.TestCase):

    def setUp(self):

        self.index = {
            "entries": {
                "direct": entry(
                    "direct",
                    "documented_field_metadata",
                    "Opmålt længde",
                    table="TESTTABLE",
                    field="MEASURED",
                ),
                "unrelated": entry(
                    "unrelated",
                    "documented_field_metadata",
                    "Betalingsbetingelser",
                    table="PAYMENTTABLE",
                    field="PAYMENT",
                ),
                "statement": entry(
                    "statement",
                    "user_business_statement",
                    "Faglig registreringspraksis",
                    statement=(
                        "Medarbejderen registrerer "
                        "den opmålte længde."
                    ),
                    scope="single_project",
                    project="VTEST",
                ),
                "other_project": entry(
                    "other_project",
                    "user_business_statement",
                    "Opmålt længde",
                    project="VOTHER",
                ),
            }
        }

        self.query = create_evidence_query(
            project_id="VTEST",
            concepts=["Opmålt længde"],
            fields=["TESTTABLE.MEASURED"],
            required_keys=["direct"],
        )

    def execute(self, index=None):

        return execute_evidence_query(
            query=self.query,
            knowledge_index=(
                self.index
                if index is None
                else index
            ),
        )

    def test_direct_evidence(self):

        result = self.execute()

        self.assertIn(
            "direct",
            result["evidence_keys"],
        )

    def test_business_statement(self):

        result = self.execute()

        self.assertIn(
            "statement",
            result["evidence_keys"],
        )

    def test_unrelated_metadata(self):

        result = self.execute()

        self.assertNotIn(
            "unrelated",
            result["evidence_keys"],
        )

    def test_other_project(self):

        result = self.execute()

        self.assertNotIn(
            "other_project",
            result["evidence_keys"],
        )

    def test_identical_fingerprint(self):

        first = self.execute()
        second = self.execute()

        self.assertEqual(
            first["context_fingerprint"],
            second["context_fingerprint"],
        )

    def test_unrelated_new_evidence(self):

        first = self.execute()

        changed = deepcopy(self.index)

        changed["entries"]["new_unrelated"] = entry(
            "new_unrelated",
            "documented_field_metadata",
            "Valutakurs",
            table="CURRENCYTABLE",
            field="RATE",
        )

        second = self.execute(changed)

        self.assertEqual(
            first["context_fingerprint"],
            second["context_fingerprint"],
        )

    def test_changed_direct_evidence(self):

        first = self.execute()

        changed = deepcopy(self.index)

        changed["entries"]["direct"][
            "description"
        ] = "Ændret feltbeskrivelse"

        second = self.execute(changed)

        self.assertNotEqual(
            first["context_fingerprint"],
            second["context_fingerprint"],
        )

    def test_new_business_statement(self):

        first = self.execute()

        changed = deepcopy(self.index)

        changed["entries"]["new_statement"] = entry(
            "new_statement",
            "user_business_statement",
            "Ny faglig forklaring",
            statement=(
                "Den opmålte længde registreres "
                "efter kontrol."
            ),
            project="VTEST",
        )

        second = self.execute(changed)

        self.assertNotEqual(
            first["context_fingerprint"],
            second["context_fingerprint"],
        )

    def test_new_field_observation(self):

        first = self.execute()

        changed = deepcopy(self.index)

        changed["entries"]["observation"] = entry(
            "observation",
            "observed_field_comparison",
            "Feltsammenligning",
            table="TESTTABLE",
            left_field="MEASURED",
            right_field="OTHER",
            project="VTEST",
        )

        second = self.execute(changed)

        self.assertIn(
            "observation",
            second["evidence_keys"],
        )

        self.assertNotEqual(
            first["context_fingerprint"],
            second["context_fingerprint"],
        )

    def test_removed_required_evidence(self):

        changed = deepcopy(self.index)

        del changed["entries"]["direct"]

        result = self.execute(changed)

        self.assertFalse(
            result["query_complete"]
        )

        self.assertEqual(
            result["missing_required_keys"],
            ["direct"],
        )

    def test_guidance_is_not_primary_evidence(self):

        changed = deepcopy(self.index)

        changed["entries"]["binding"] = entry(
            "binding",
            "reviewed_field_binding",
            "Alternativ opmålt længde",
            table="TESTTABLE",
            field="ALTERNATIVE",
            project="VTEST",
        )

        result = self.execute(changed)

        self.assertIn(
            "binding",
            result["guidance_keys"],
        )

        self.assertNotIn(
            "binding",
            result["evidence_keys"],
        )

    def test_catalog_order_independent(self):

        changed = deepcopy(self.index)

        changed["entries"] = dict(
            reversed(
                list(changed["entries"].items())
            )
        )

        self.assertEqual(
            self.execute()["context_fingerprint"],
            self.execute(changed)["context_fingerprint"],
        )

    def test_input_not_modified(self):

        original = deepcopy(self.index)

        self.execute()

        self.assertEqual(
            original,
            self.index,
        )


    def test_related_field_documentation(self):

        changed = deepcopy(self.index)

        changed["entries"]["comparison"] = entry(
            "comparison",
            "observed_field_comparison",
            "Feltsammenligning",
            table="TESTTABLE",
            left_field="MEASURED",
            right_field="ALTERNATIVE",
            project="VTEST",
        )

        changed["entries"]["alternative_doc"] = entry(
            "alternative_doc",
            "documented_field_metadata",
            "Alternativ registrering",
            table="TESTTABLE",
            field="ALTERNATIVE",
        )

        result = self.execute(changed)

        self.assertIn(
            "alternative_doc",
            result["evidence_keys"],
        )

        self.assertIn(
            "TESTTABLE.ALTERNATIVE",
            result["related_fields"],
        )

    def test_new_conflicting_binding(self):

        first = self.execute()

        changed = deepcopy(self.index)

        changed["entries"]["conflicting"] = entry(
            "conflicting",
            "reviewed_field_binding",
            "Alternativ opmålt længde",
            table="TESTTABLE",
            field="ALTERNATIVE",
            concept="Opmålt længde",
            meaning="En anden feltfortolkning",
            project="VTEST",
        )

        second = self.execute(changed)

        self.assertNotEqual(
            first["context_fingerprint"],
            second["context_fingerprint"],
        )

        self.assertIn(
            "conflicting",
            second["guidance_keys"],
        )

        self.assertNotIn(
            "conflicting",
            second["evidence_keys"],
        )

    def test_no_circular_fingerprint_dependency(self):

        changed = deepcopy(self.index)

        changed["entries"]["binding"] = entry(
            "binding",
            "reviewed_field_binding",
            "Alternativ opmålt længde",
            table="TESTTABLE",
            field="ALTERNATIVE",
            concept="Opmålt længde",
            meaning="Alternativ fortolkning",
            project="VTEST",
            context_fingerprint="original",
            evidence_fingerprint="original",
        )

        first = self.execute(changed)

        changed["entries"]["binding"][
            "definition"
        ]["context_fingerprint"] = "changed"

        changed["entries"]["binding"][
            "definition"
        ]["evidence_fingerprint"] = "changed"

        second = self.execute(changed)

        self.assertEqual(
            first["context_fingerprint"],
            second["context_fingerprint"],
        )

    def test_changed_guidance_meaning(self):

        changed = deepcopy(self.index)

        changed["entries"]["binding"] = entry(
            "binding",
            "reviewed_field_binding",
            "Alternativ opmålt længde",
            table="TESTTABLE",
            field="ALTERNATIVE",
            meaning="Oprindelig fortolkning",
            project="VTEST",
        )

        first = self.execute(changed)

        changed["entries"]["binding"][
            "definition"
        ]["meaning"] = "Ændret fortolkning"

        second = self.execute(changed)

        self.assertNotEqual(
            first["context_fingerprint"],
            second["context_fingerprint"],
        )

    def test_required_guidance_is_incomplete(self):

        changed = deepcopy(self.index)

        changed["entries"]["binding"] = entry(
            "binding",
            "reviewed_field_binding",
            "Alternativ opmålt længde",
            table="TESTTABLE",
            field="ALTERNATIVE",
            project="VTEST",
        )

        query = create_evidence_query(
            project_id="VTEST",
            concepts=["Opmålt længde"],
            fields=["TESTTABLE.MEASURED"],
            required_keys=["direct", "binding"],
        )

        result = execute_evidence_query(
            query=query,
            knowledge_index=changed,
        )

        self.assertFalse(
            result["query_complete"]
        )

        self.assertEqual(
            result["required_guidance_keys"],
            ["binding"],
        )


if __name__ == "__main__":
    unittest.main()

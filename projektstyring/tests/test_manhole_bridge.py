import unittest
from datetime import datetime

from projektstyring.backend.c5_sync.manhole_bridge import (
    collect_requirements,
)
from projektstyring.vpmanhole.service import (
    normalize_installation_no,
)


def make_row(
    manhole="200050S",
    position="",
    total=1,
    ds437=0,
    completed=False,
    side=1,
    project_id="V167500",
):
    payload = {
        "POSITIONTXT": position,
        "BRXND1": "",
        "BRXND2": "",
        "BRXND1RENOV": 0,
        "BRXND2RENOV": 0,
        "BR1DS437": 0,
        "BR2DS437": 0,
    }

    payload[f"BRXND{side}"] = manhole
    payload[f"BRXND{side}RENOV"] = total
    payload[f"BR{side}DS437"] = ds437

    payload[f"BRXND{side}RENOVDATO"] = (
        datetime(2026, 12, 1)
        if completed
        else datetime(1900, 1, 1)
    )

    payload[f"BRXND{side}RENOVINIT"] = (
        "TEST" if completed else "\x02"
    )

    return project_id, payload


class TestManholeBridge(unittest.TestCase):

    def test_total_without_installation(self):
        result = collect_requirements([make_row()])
        item = result[("V167500", "200050S")]

        self.assertTrue(item["total"])
        self.assertFalse(item["ds437"])
        self.assertTrue(item["needs_photos"])
        self.assertEqual(item["marked_positions"], {"0"})

    def test_ds437_without_installation(self):
        result = collect_requirements([
            make_row(total=0, ds437=1)
        ])

        item = result[("V167500", "200050S")]

        self.assertFalse(item["total"])
        self.assertTrue(item["ds437"])
        self.assertTrue(item["needs_photos"])
        self.assertEqual(item["marked_positions"], {"0"})

    def test_multiple_standalone_manholes(self):
        result = collect_requirements([
            make_row(manhole="200050S"),
            make_row(manhole="200051S"),
            make_row(manhole="200052S"),
        ])

        self.assertEqual(len(result), 3)

        for item in result.values():
            self.assertEqual(
                item["marked_positions"], {"0"}
            )

    def test_real_installation_has_priority(self):
        result = collect_requirements([
            make_row(position=""),
            make_row(position="3,0"),
        ])

        item = result[("V167500", "200050S")]

        self.assertEqual(item["marked_positions"], {"3"})

    def test_existing_numbered_installation(self):
        result = collect_requirements([
            make_row(position="12,0")
        ])

        item = result[("V167500", "200050S")]

        self.assertEqual(item["marked_positions"], {"12"})

    def test_completed_standalone_manhole(self):
        result = collect_requirements([
            make_row(completed=True)
        ])

        item = result[("V167500", "200050S")]

        self.assertTrue(item["has_c5_completion"])
        self.assertFalse(item["needs_photos"])

    def test_unmarked_manhole_is_not_imported(self):
        result = collect_requirements([
            make_row(total=0, ds437=0)
        ])

        self.assertEqual(result, {})

    def test_empty_position_formats(self):
        for position in ("", None, " ", "\x02"):
            with self.subTest(position=position):
                result = collect_requirements([
                    make_row(position=position)
                ])

                item = result[("V167500", "200050S")]

                self.assertEqual(
                    item["marked_positions"], {"0"}
                )

    def test_invalid_position_is_not_installation_zero(self):
        result = collect_requirements([
            make_row(position="1\x021")
        ])

        self.assertEqual(result, {})

    def test_standalone_manhole_on_side_two(self):
        result = collect_requirements([
            make_row(side=2)
        ])

        item = result[("V167500", "200050S")]

        self.assertEqual(item["marked_positions"], {"0"})

    def test_projects_remain_separate(self):
        result = collect_requirements([
            make_row(project_id="V167500"),
            make_row(project_id="V167501"),
        ])

        self.assertEqual(len(result), 2)

    def test_vpmanhole_accepts_installation_zero(self):
        self.assertEqual(
            normalize_installation_no("0"),
            "0",
        )

    def test_duplicate_rows_do_not_duplicate_manholes(self):
        result = collect_requirements([
            make_row(),
            make_row(),
            make_row(),
        ])

        self.assertEqual(len(result), 1)

    def test_multiple_numbered_installations_remain_distinct(self):
        result = collect_requirements([
            make_row(position=""),
            make_row(position="3"),
            make_row(position="4"),
        ])

        item = result[("V167500", "200050S")]

        self.assertEqual(
            item["marked_positions"], {"3", "4"}
        )


if __name__ == "__main__":
    unittest.main()

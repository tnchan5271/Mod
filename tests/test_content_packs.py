import unittest

from thien_dao.kernel.constants import FAMILY_LAW_VALUES, REPUTATION_DIMENSIONS
from thien_dao.l4_content import get_content_pack, list_content_packs


class ContentPackTest(unittest.TestCase):
    def test_registry_contains_three_independent_playstyle_packs(self) -> None:
        packs = list_content_packs()
        self.assertEqual(
            {pack["id"] for pack in packs},
            {"tieu_dao_thien_ha", "immortal_dynasties", "living_world"},
        )
        pack = get_content_pack("tieu_dao_thien_ha")
        pack["recipes"][0]["inputs"]["herb"] = 99
        self.assertEqual(
            get_content_pack("tieu_dao_thien_ha")["recipes"][0]["inputs"]["herb"],
            2,
        )
        with self.assertRaises(KeyError):
            get_content_pack("missing")

    def test_pack_references_use_existing_domain_rules(self) -> None:
        goal_kinds = {"breakthrough", "found_faction", "avenge", "create_doctrine"}
        for summary in list_content_packs():
            pack = get_content_pack(summary["id"])
            for law, value in pack["family_laws"].items():
                self.assertIn(value, FAMILY_LAW_VALUES[law])
            for goal in pack["goals"]:
                self.assertIn(goal["kind"], goal_kinds)
                self.assertGreater(goal["required"], 0)
            for recipe in pack["recipes"]:
                self.assertTrue(recipe["inputs"])
                self.assertTrue(recipe["outputs"])
                self.assertGreater(recipe["duration_years"], 0)
            for event in pack["events"]:
                self.assertTrue(event["kind"])
                self.assertIsInstance(event["public"], bool)
            if "reputation_dimensions" in pack:
                self.assertEqual(
                    tuple(pack["reputation_dimensions"]), REPUTATION_DIMENSIONS
                )


if __name__ == "__main__":
    unittest.main()

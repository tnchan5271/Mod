import unittest

from thien_dao import (
    Branch,
    Character,
    Clan,
    Contract,
    Faction,
    Goal,
    Memory,
    Party,
    PersonalContract,
    Sect,
    SocialRole,
    Simulation,
    War,
    WorldEvent,
)
from thien_dao.l3_views import organization_view, personal_view, world_view


class ViewTest(unittest.TestCase):
    def setUp(self) -> None:
        self.simulation = Simulation(
            Sect(id="sect", name="Test Sect", master_id="player", treasury=500),
            seed=1,
        )
        player = Character(
            id="player",
            name="Player",
            role="master",
            inventory={"pill": 2},
            titles=["Test Title"],
            party_id="party",
            social_roles=[SocialRole(id="role", kind="patron")],
            goals=[Goal(id="goal", kind="breakthrough", target="next")],
            memories=[Memory(year=0, kind="on_rescue", summary="rescued")],
            secrets={"private": "value"},
        )
        npc = Character(
            id="npc",
            name="NPC",
            role="elder",
            clan_id="clan",
            branch_id="branch",
        )
        tan_tu = Character(
            id="tan_tu",
            name="Tan Tu",
            role="tan_tu",
            affiliation="tan_tu",
        )
        self.simulation.characters = {
            character.id: character for character in (player, npc, tan_tu)
        }
        self.simulation.branches["branch"] = Branch(
            id="branch", name="Branch", leader_id="npc"
        )
        self.simulation.clans["clan"] = Clan(
            id="clan", name="Clan", leader_id="npc"
        )
        self.simulation.contracts["branch"] = Contract(branch_id="branch")
        self.simulation.personal_contracts["contract"] = PersonalContract(
            id="contract",
            patron_id="player",
            client_id="npc",
            kind="patron",
            start_year=0,
            duration_years=10,
            status="active",
        )
        self.simulation.parties["party"] = Party(
            id="party",
            name="Party",
            leader_id="player",
            member_ids=["player", "npc"],
        )
        self.simulation.factions["faction"] = Faction(
            id="faction", name="Faction", leader_id="npc"
        )
        self.simulation.wars["war"] = War(
            id="war", attacker_id="sect", defender_id="faction"
        )
        self.simulation.world_events["world_event_0"] = WorldEvent(
            id="world_event_0",
            year=0,
            kind="private",
            summary="private event",
            actor_ids=["npc"],
            public=False,
        )
        self.simulation.world_event_sequence = 1

    def test_personal_view_is_scoped_and_read_only(self) -> None:
        view = personal_view(self.simulation, "player")
        self.assertEqual(view["character"]["id"], "player")
        self.assertEqual(view["character"]["status"], "active")
        self.assertEqual(len(view["contracts"]), 1)
        self.assertEqual(view["party"]["id"], "party")
        self.assertNotIn("secrets", view["character"])
        view["character"]["inventory"]["pill"] = 99
        view["party"]["member_ids"].append("intruder")
        self.assertEqual(self.simulation.characters["player"].inventory["pill"], 2)
        self.assertEqual(
            self.simulation.parties["party"].member_ids, ["player", "npc"]
        )

    def test_organization_view_projects_members_and_related_records(self) -> None:
        clan = organization_view(self.simulation, "clan", "clan")
        self.assertEqual(clan["members"], ["npc"])
        self.assertEqual(clan["organization"]["name"], "Clan")
        branch = organization_view(self.simulation, "branch", "branch")
        self.assertEqual(branch["related"]["contract"]["branch_id"], "branch")
        sect = organization_view(self.simulation, "sect", "sect")
        self.assertEqual(sect["members"], ["npc", "player"])
        with self.assertRaises(ValueError):
            organization_view(self.simulation, "unknown", "sect")
        with self.assertRaises(KeyError):
            organization_view(self.simulation, "clan", "missing")

    def test_world_view_respects_event_visibility(self) -> None:
        public = world_view(self.simulation)
        self.assertEqual(public["events"], [])
        self.assertEqual(len(public["active_wars"]), 1)
        private = world_view(self.simulation, "npc")
        self.assertEqual(len(private["events"]), 1)
        private["events"][0]["summary"] = "changed"
        self.assertEqual(
            self.simulation.world_events["world_event_0"].summary,
            "private event",
        )
        with self.assertRaises(KeyError):
            world_view(self.simulation, "missing")


if __name__ == "__main__":
    unittest.main()

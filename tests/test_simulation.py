import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from thien_dao import Branch, Character, Clan, Contract, Faction, Sect, Territory, Simulation
from thien_dao.simulation import HISTORY_LIMIT, WORLD_EVENT_LIMIT


class SimulationTest(unittest.TestCase):
    def make_simulation(self) -> Simulation:
        simulation = Simulation(
            Sect(
                id="sect",
                name="Test Sect",
                master_id="player",
                treasury=100,
            ),
            seed=3,
        )
        characters = [
            Character(
                id="player",
                name="Player",
                role="master",
                power={
                    "cultivation": 90,
                    "office": 70,
                    "wealth": 50,
                    "military": 60,
                    "relationships": 60,
                    "doctrine": 80,
                },
            ),
            Character(
                id="ly",
                name="Ly",
                role="elder",
                administration=95,
                crafting=60,
                ambition=90,
                power={
                    "cultivation": 32,
                    "office": 80,
                    "wealth": 45,
                    "military": 10,
                    "relationships": 55,
                    "doctrine": 40,
                },
                loyalty={"sect": 60, "master": 46, "clan": 95},
                clan_id="clan_ly",
                branch_id="branch_cloud",
            ),
            Character(
                id="tran",
                name="Tran",
                role="elder",
                combat=95,
                ambition=65,
                power={
                    "cultivation": 50,
                    "office": 55,
                    "wealth": 20,
                    "military": 95,
                    "relationships": 35,
                    "doctrine": 30,
                },
                loyalty={"sect": 85, "master": 80, "clan": 70},
                clan_id="clan_tran",
                branch_id="branch_war",
            ),
            Character(
                id="vuong",
                name="Vuong",
                role="elder",
                administration=70,
                crafting=100,
                ambition=55,
                power={
                    "cultivation": 28,
                    "office": 45,
                    "wealth": 90,
                    "military": 5,
                    "relationships": 40,
                    "doctrine": 25,
                },
                loyalty={"sect": 75, "master": 65, "clan": 90},
                clan_id="clan_vuong",
                branch_id="branch_alchemy",
            ),
        ]
        for character in characters:
            simulation.characters[character.id] = character
        simulation.branches = {
            "branch_cloud": Branch(
                "branch_cloud",
                "Cloud Branch",
                "ly",
                inventory={"herb": 80, "pill": 0},
                treasury=200,
            ),
            "branch_war": Branch(
                "branch_war",
                "War Branch",
                "tran",
                inventory={"herb": 40, "pill": 10},
                treasury=150,
            ),
            "branch_alchemy": Branch(
                "branch_alchemy",
                "Alchemy Branch",
                "vuong",
                inventory={"herb": 120, "pill": 0},
                treasury=180,
            ),
        }
        simulation.clans = {
            "clan_ly": Clan("clan_ly", "Ly Clan", "ly"),
            "clan_tran": Clan("clan_tran", "Tran Clan", "tran"),
            "clan_vuong": Clan("clan_vuong", "Vuong Clan", "vuong"),
        }
        simulation.contracts = {
            "branch_cloud": Contract("branch_cloud", 0.35, 20, 3, 0.25),
            "branch_war": Contract("branch_war", 0.15, 60, 2, 0.6),
            "branch_alchemy": Contract("branch_alchemy", 0.2, 0, 4, 0.5),
        }
        return simulation

    def add_tan_tu(self, simulation: Simulation, character_id: str) -> Character:
        character = Character(
            id=character_id,
            name=character_id.title(),
            role="tan_tu",
            affiliation="tan_tu",
            power={"cultivation": 80, "relationships": 40},
            loyalty={"sect": 0, "master": 0, "clan": 0, "tan_tu": 90},
        )
        simulation.characters[character_id] = character
        return character

    def test_tan_tu_is_independent_from_sect_politics(self) -> None:
        simulation = self.make_simulation()
        character = self.add_tan_tu(simulation, "nguyen")
        result = simulation.register_tan_tu("nguyen", "tan_tu_group")
        self.assertEqual(result["affiliation"], "tan_tu")
        self.assertEqual(simulation.tan_tu_members("tan_tu_group"), ["nguyen"])
        character.grievance = 100
        character.ambition = 100
        simulation.update_politics()
        self.assertEqual(character.grievance, 100)
        votes = simulation.council_vote("production_reserve", 2)["votes"]
        self.assertNotIn("nguyen", votes)
        with self.assertRaises(ValueError):
            simulation.issue_order("player", "nguyen", "train_troops", "militia")
        with self.assertRaises(ValueError):
            simulation.delegate_authority("war", "nguyen")
        conflict = simulation.resolve_conflict("nguyen", "attack_sect", "defend_sect")
        self.assertEqual(conflict["decision"], "independent")

    def test_tan_tu_does_not_affect_sect_lifecycle(self) -> None:
        simulation = self.make_simulation()
        baseline = simulation.update_lifecycle()["average_grievance"]
        character = self.add_tan_tu(simulation, "nguyen")
        character.grievance = 100
        result = simulation.update_lifecycle()
        self.assertEqual(result["average_grievance"], baseline)

    def test_tan_tu_group_and_snapshot_round_trip(self) -> None:
        simulation = self.make_simulation()
        self.add_tan_tu(simulation, "nguyen")
        self.add_tan_tu(simulation, "linh")
        simulation.register_tan_tu("nguyen", "tan_tu_group")
        simulation.register_tan_tu("linh", "tan_tu_group")
        self.assertEqual(
            simulation.tan_tu_members("tan_tu_group"), ["linh", "nguyen"]
        )
        self.assertGreater(
            simulation.tan_tu_influence("tan_tu_group", "war"), 0
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tan_tu_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())
        self.assertEqual(
            loaded.tan_tu_members("tan_tu_group"), ["linh", "nguyen"]
        )
        legacy = simulation.snapshot()
        for key in (
            "tan_tu",
            "personal_contracts",
            "favors",
            "reputation_changes",
            "world_events",
            "legacies",
            "parties",
            "party_invitations",
            "party_tasks",
            "elder_seats",
            "craft_recipes",
            "production_batches",
            "trade_routes",
            "shipments",
            "mercenary_contracts",
            "marriages",
            "family_links",
            "armies",
            "vassal_contracts",
            "schema_version",
            "party_sequence",
        ):
            legacy.pop(key, None)
        for raw in legacy["characters"].values():
            raw.pop("affiliation", None)
            raw.pop("tan_tu_id", None)
            raw.pop("party_id", None)
            raw.pop("inventory", None)
            raw.pop("social_roles", None)
            raw.pop("reputation", None)
            raw.pop("titles", None)
            raw.pop("achievements", None)
            raw.pop("bloodline", None)
        for raw in legacy["clans"].values():
            raw.pop("family_laws", None)
        for raw in legacy["wars"].values():
            raw.pop("army_ids", None)
            raw.pop("vassal_contract_ids", None)
        for raw in legacy["branches"].values():
            raw.pop("ledger", None)
        for raw in legacy["factions"].values():
            raw.pop("leader_id", None)
            raw.pop("treasury", None)
            raw.pop("ledger", None)
        for raw in legacy.get("shipments", {}).values():
            raw.pop("source_type", None)
            raw.pop("source_id", None)
            raw.pop("refunded", None)
        for raw in legacy.get("production_batches", {}).values():
            raw.pop("refunded", None)
        legacy["sect"].pop("inventory", None)
        restored = Simulation.from_snapshot(legacy)
        self.assertEqual(restored.characters["player"].affiliation, "sect")
        self.assertEqual(restored.characters["player"].social_roles, [])
        self.assertIsNone(restored.characters["player"].party_id)
        self.assertEqual(restored.characters["player"].inventory, {})
        self.assertEqual(restored.characters["player"].reputation, {})
        self.assertEqual(restored.tan_tu, {})
        self.assertEqual(restored.marriages, {})
        self.assertEqual(restored.family_links, {})
        self.assertEqual(restored.characters["player"].bloodline, {})
        self.assertEqual(restored.clans["clan_ly"].family_laws, {})
        self.assertEqual(restored.armies, {})
        self.assertEqual(restored.vassal_contracts, {})
        self.assertEqual(restored.sect.inventory, {})
        self.assertEqual(restored.snapshot()["schema_version"], 2)
        self.assertTrue(all(war.army_ids == [] for war in restored.wars.values()))

    def test_tan_tu_requires_leaving_existing_organization(self) -> None:
        simulation = self.make_simulation()
        with self.assertRaises(ValueError):
            simulation.register_tan_tu("ly")
        with self.assertRaises(ValueError):
            simulation.register_tan_tu("player")

    def test_personal_contract_creates_and_expires_social_role(self) -> None:
        simulation = self.make_simulation()
        character = self.add_tan_tu(simulation, "nguyen")
        contract = simulation.offer_personal_contract(
            "ly", "nguyen", "khanh_khanh", 2, {"stipend": 100}
        )
        with self.assertRaises(ValueError):
            simulation.renegotiate_personal_contract(
                contract.id, "nguyen", {"stipend": 1}
            )
        simulation.renegotiate_personal_contract(
            contract.id, "ly", {"stipend": 120}
        )
        result = simulation.respond_personal_contract(
            contract.id, "nguyen", "accept"
        )
        self.assertEqual(result["status"], "active")
        self.assertEqual(contract.terms["stipend"], 120)
        self.assertEqual(len(character.social_roles), 1)
        self.assertEqual(character.social_roles[0].kind, "khanh_khanh")
        simulation.run_years(2)
        self.assertFalse(character.social_roles[0].active)
        self.assertEqual(contract.status, "expired")

    def test_personal_contract_can_be_rejected(self) -> None:
        simulation = self.make_simulation()
        character = self.add_tan_tu(simulation, "nguyen")
        contract = simulation.offer_personal_contract(
            "ly", "nguyen", "cung_phung", 5
        )
        result = simulation.respond_personal_contract(
            contract.id, "nguyen", "reject"
        )
        self.assertEqual(result["status"], "rejected")
        self.assertEqual(character.social_roles, [])
        with self.assertRaises(ValueError):
            simulation.respond_personal_contract(contract.id, "nguyen", "accept")

    def test_favor_can_be_fulfilled_or_declined(self) -> None:
        simulation = self.make_simulation()
        character = self.add_tan_tu(simulation, "nguyen")
        favor = simulation.record_favor("ly", "nguyen", "on_rescue", 1)
        accepted = simulation.respond_favor(favor.id, "nguyen", "accept")
        self.assertEqual(accepted["status"], "fulfilled")
        heavy = simulation.record_favor("ly", "nguyen", "on_rescue", 20)
        declined = simulation.respond_favor(heavy.id, "nguyen", "accept")
        self.assertEqual(declined["status"], "declined")
        self.assertEqual(declined["reason"], "capacity")
        with self.assertRaises(ValueError):
            simulation.respond_favor(heavy.id, "ly", "accept")
        self.assertEqual(character.grievance, 3)

    def test_world_feed_respects_private_event_visibility(self) -> None:
        simulation = self.make_simulation()
        private = simulation.record_world_event(
            "secret_meeting", "Ly meets a patron", ["ly"], public=False
        )
        public = simulation.record_world_event(
            "market", "Herb prices rise", public=True
        )
        ly_feed = simulation.world_feed("ly")
        tran_feed = simulation.world_feed("tran")
        self.assertIn(private.id, {event["id"] for event in ly_feed})
        self.assertNotIn(private.id, {event["id"] for event in tran_feed})
        self.assertIn(public.id, {event["id"] for event in tran_feed})
        simulation.run_years(10)
        self.assertTrue(
            any(
                event["kind"] == "world_pulse"
                for event in simulation.world_feed()
            )
        )

    def test_personal_legacy_requires_death_and_designated_heir(self) -> None:
        simulation = self.make_simulation()
        owner = self.add_tan_tu(simulation, "nguyen")
        self.add_tan_tu(simulation, "linh")
        self.add_tan_tu(simulation, "other")
        legacy = simulation.leave_legacy(
            "nguyen", "doctrine", "linh", {"school": "sword"}
        )
        with self.assertRaises(ValueError):
            simulation.claim_legacy(legacy.id, "linh")
        with self.assertRaises(ValueError):
            simulation.claim_legacy(legacy.id, "other")
        owner.alive = False
        result = simulation.claim_legacy(legacy.id, "linh")
        self.assertEqual(result["status"], "claimed")
        self.assertEqual(legacy.claimed_by, "linh")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "society_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())
        self.assertEqual(loaded.legacies[legacy.id].claimed_by, "linh")

    def test_reputation_spreads_through_witnesses_after_delay(self) -> None:
        simulation = self.make_simulation()
        self.add_tan_tu(simulation, "nguyen")
        sect_scope = simulation.sect.id
        change = simulation.record_reputation(
            "nguyen",
            "nghe_danh",
            40,
            scope="world",
            witness_ids=["ly"],
            delay_years=2,
        )
        self.assertEqual(
            simulation.reputation_score("nguyen", "nghe_danh", "world"), 40
        )
        self.assertEqual(
            simulation.reputation_score("nguyen", "nghe_danh", sect_scope), 0
        )
        simulation.run_years(2)
        self.assertEqual(change.status, "spread")
        self.assertEqual(
            simulation.reputation_score("nguyen", "nghe_danh", sect_scope), 20
        )
        self.assertEqual(
            simulation.reputation_score("nguyen", "nghe_danh", "clan_ly"), 20
        )
        self.assertEqual(
            simulation.reputation_score("nguyen", "nghe_danh", "clan_tran"), 0
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "reputation_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())

    def test_titles_and_reputation_change_favor_decision(self) -> None:
        simulation = self.make_simulation()
        character = self.add_tan_tu(simulation, "nguyen")
        character.cultivation = 220
        simulation.record_achievement("nguyen", "sword_victories", 3)
        self.assertIn("Thanh Y Kiếm Khách", character.titles)
        self.assertIn("Vô Danh Ẩn Sĩ", character.titles)
        early = simulation.record_favor("ly", "nguyen", "on_rescue", 7)
        early_result = simulation.respond_favor(early.id, "nguyen", "accept")
        self.assertEqual(early_result["reason"], "capacity")
        for scope in ("world", simulation.sect.id, "clan_ly"):
            simulation.record_reputation("nguyen", "uy_tin", 100, scope=scope)
        self.assertGreater(simulation.social_attitude("ly", "nguyen"), 50)
        later = simulation.record_favor("ly", "nguyen", "on_rescue", 7)
        later_result = simulation.respond_favor(later.id, "nguyen", "accept")
        self.assertEqual(later_result["status"], "fulfilled")

    def test_party_invitation_consent_leave_and_disband(self) -> None:
        simulation = self.make_simulation()
        leader = self.add_tan_tu(simulation, "nguyen")
        member = self.add_tan_tu(simulation, "linh")
        other = self.add_tan_tu(simulation, "other")
        party = simulation.create_party("nguyen", "Blue Sword")
        invitation = simulation.invite_to_party(party.id, "linh")
        with self.assertRaises(ValueError):
            simulation.respond_party_invitation(invitation.id, "other", "accept")
        accepted = simulation.respond_party_invitation(
            invitation.id, "linh", "accept"
        )
        self.assertEqual(accepted["status"], "accepted")
        self.assertEqual(simulation.party_members(party.id), ["linh", "nguyen"])
        left = simulation.leave_party(party.id, "nguyen")
        self.assertFalse(left["disbanded"])
        self.assertEqual(party.leader_id, "linh")
        self.assertIsNone(leader.party_id)
        disbanded = simulation.leave_party(party.id, "linh")
        self.assertTrue(disbanded["disbanded"])
        self.assertNotIn(party.id, simulation.parties)
        second = simulation.create_party("nguyen", "Second Party")
        second_invitation = simulation.invite_to_party(second.id, "other")
        declined = simulation.respond_party_invitation(
            second_invitation.id, "other", "decline"
        )
        self.assertEqual(declined["status"], "declined")
        self.assertIsNone(other.party_id)
        self.assertIsNone(member.party_id)

    def test_party_task_requires_consent_and_completes(self) -> None:
        simulation = self.make_simulation()
        self.add_tan_tu(simulation, "nguyen")
        self.add_tan_tu(simulation, "linh")
        self.add_tan_tu(simulation, "other")
        party = simulation.create_party("nguyen", "Blue Sword")
        invitation = simulation.invite_to_party(party.id, "linh")
        simulation.respond_party_invitation(invitation.id, "linh", "accept")
        task = simulation.create_party_task(party.id, "hunt", "beast", required=1)
        with self.assertRaises(ValueError):
            simulation.respond_party_task(task.id, "other", "accept")
        simulation.respond_party_task(task.id, "linh", "decline")
        self.assertEqual(task.status, "open")
        simulation.respond_party_task(task.id, "nguyen", "accept")
        self.assertEqual(task.status, "active")
        simulation.update_party_tasks()
        self.assertEqual(task.status, "completed")
        self.assertEqual(task.progress, 1)
        second = simulation.create_party_task(party.id, "hunt", "beast", required=1)
        simulation.respond_party_task(second.id, "nguyen", "decline")
        simulation.respond_party_task(second.id, "linh", "decline")
        self.assertEqual(second.status, "declined")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "party_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())

    def test_patron_contracts_and_influence_expire(self) -> None:
        simulation = self.make_simulation()
        self.add_tan_tu(simulation, "nguyen")
        contract = simulation.offer_personal_contract(
            "ly", "nguyen", "khanh_khanh", 5
        )
        simulation.respond_personal_contract(contract.id, "nguyen", "accept")
        contracts = simulation.patron_contracts("nguyen")
        self.assertEqual(len(contracts), 1)
        self.assertEqual(contracts[0]["patron_id"], "ly")
        self.assertGreater(
            simulation.patron_influence("nguyen", "sect_leadership"), 0
        )
        simulation.run_years(5)
        self.assertEqual(simulation.patron_contracts("nguyen"), [])
        self.assertEqual(
            simulation.patron_influence("nguyen", "sect_leadership"), 0
        )

    def test_elder_seat_scopes_council_and_save(self) -> None:
        simulation = self.make_simulation()
        simulation.appoint_elder("ly", "resource_distribution", 2)
        members = simulation.council_members("resource_distribution")
        self.assertEqual({member.id for member in members}, {"player", "ly"})
        vote = simulation.council_vote("tribute_rate_cap", 0.2)
        self.assertEqual(set(vote["votes"]), {"player", "ly"})
        with self.assertRaises(ValueError):
            simulation.delegate_authority("resource_distribution", "tran")
        self.add_tan_tu(simulation, "nguyen")
        with self.assertRaises(ValueError):
            simulation.appoint_elder("nguyen", "war")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "elder_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())

    def test_elder_term_expiration_revokes_delegation(self) -> None:
        simulation = self.make_simulation()
        tran = simulation.characters["tran"]
        tran.loyalty = {"sect": 100, "master": 100, "clan": 70}
        tran.satisfaction = 100
        tran.ambition = 100
        seat = simulation.appoint_elder("tran", "war", 1)
        result = simulation.delegate_authority("war", "tran")
        self.assertTrue(result["accepted"])
        self.assertEqual(simulation.sect.delegations["war"], "tran")
        simulation.run_years(1)
        self.assertEqual(seat.status, "expired")
        self.assertNotIn("war", simulation.sect.delegations)

    def test_personal_production_consumes_and_delivers(self) -> None:
        simulation = self.make_simulation()
        owner = self.add_tan_tu(simulation, "nguyen")
        owner.inventory = {"herb": 10}
        owner.crafting = 50
        simulation.register_recipe(
            "recovery",
            "Hồi phục đan",
            {"herb": 2},
            {"pill": 1},
            required_skill=50,
            duration_years=1,
        )
        batch = simulation.start_production(
            "recovery", 2, "nguyen", character_id="nguyen"
        )
        self.assertEqual(owner.inventory["herb"], 6)
        self.assertEqual(batch.consumed["herb"], 4)
        simulation.run_years(2)
        self.assertEqual(batch.status, "completed")
        self.assertEqual(owner.inventory["pill"], 2)
        self.assertEqual(batch.produced["pill"], 2)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "industry_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())

    def test_failed_production_refunds_once(self) -> None:
        simulation = self.make_simulation()
        owner = self.add_tan_tu(simulation, "nguyen")
        owner.inventory = {"herb": 5}
        owner.crafting = 50
        simulation.register_recipe(
            "recovery",
            "Hồi phục đan",
            {"herb": 2},
            {"pill": 1},
            required_skill=50,
        )
        batch = simulation.start_production(
            "recovery", 1, "nguyen", character_id="nguyen"
        )
        self.assertEqual(owner.inventory["herb"], 3)
        del simulation.craft_recipes["recovery"]
        simulation.update_production()
        self.assertEqual(batch.status, "failed")
        self.assertTrue(batch.refunded)
        self.assertEqual(owner.inventory["herb"], 5)
        simulation.update_production()
        self.assertEqual(owner.inventory["herb"], 5)
        with self.assertRaises(ValueError):
            simulation.cancel_production(batch.id)

    def test_production_refund_waits_for_missing_owner(self) -> None:
        simulation = self.make_simulation()
        owner = self.add_tan_tu(simulation, "nguyen")
        owner.inventory = {"herb": 5}
        owner.crafting = 50
        simulation.register_recipe(
            "recovery",
            "Hồi phục đan",
            {"herb": 2},
            {"pill": 1},
            required_skill=50,
        )
        batch = simulation.start_production(
            "recovery", 1, "nguyen", character_id="nguyen"
        )
        del simulation.characters["nguyen"]
        del simulation.craft_recipes["recovery"]
        simulation.update_production()
        self.assertEqual(batch.status, "active")
        self.assertFalse(batch.refunded)
        simulation.characters["nguyen"] = owner
        simulation.update_production()
        self.assertEqual(batch.status, "failed")
        self.assertTrue(batch.refunded)
        self.assertEqual(owner.inventory["herb"], 5)

    def test_branch_production_requires_leader_and_cancel_refunds(self) -> None:
        simulation = self.make_simulation()
        self.add_tan_tu(simulation, "nguyen")
        branch = simulation.branches["branch_alchemy"]
        branch.inventory = {"herb": 20, "pill": 0}
        simulation.register_recipe(
            "pill",
            "Luyện đan",
            {"herb": 2},
            {"pill": 1},
            required_skill=50,
        )
        with self.assertRaises(ValueError):
            simulation.start_production(
                "pill", 1, "nguyen", branch_id=branch.id
            )
        batch = simulation.start_production(
            "pill", 1, "vuong", branch_id=branch.id
        )
        self.assertEqual(branch.inventory["herb"], 18)
        result = simulation.cancel_production(batch.id)
        self.assertEqual(result["status"], "cancelled")
        self.assertEqual(branch.inventory["herb"], 20)
        self.assertEqual(branch.inventory["pill"], 0)

    def test_production_validates_skill_and_materials(self) -> None:
        simulation = self.make_simulation()
        owner = self.add_tan_tu(simulation, "nguyen")
        owner.inventory = {"herb": 0}
        owner.crafting = 0
        simulation.register_recipe(
            "recovery",
            "Hồi phục đan",
            {"herb": 2},
            {"pill": 1},
            required_skill=50,
        )
        with self.assertRaises(ValueError):
            simulation.start_production(
                "recovery", 1, "nguyen", character_id="nguyen"
            )
        owner.crafting = 50
        with self.assertRaises(ValueError):
            simulation.start_production(
                "recovery", 1, "nguyen", character_id="nguyen"
            )
        self.assertEqual(owner.inventory["herb"], 0)

    def test_personal_shipment_consumes_and_delivers(self) -> None:
        simulation = self.make_simulation()
        sender = self.add_tan_tu(simulation, "nguyen")
        recipient = self.add_tan_tu(simulation, "linh")
        sender.inventory = {"herb": 10}
        recipient.inventory = {}
        route = simulation.create_trade_route(
            "Mountain Road",
            "character",
            "nguyen",
            "character",
            "linh",
            transport_years=2,
        )
        with self.assertRaises(ValueError):
            simulation.dispatch_shipment(route.id, "nguyen", {"herb": 999})
        self.assertEqual(sender.inventory["herb"], 10)
        shipment = simulation.dispatch_shipment(route.id, "nguyen", {"herb": 4})
        self.assertEqual(sender.inventory["herb"], 6)
        self.assertEqual(shipment.status, "in_transit")
        simulation.run_years(2)
        self.assertEqual(shipment.status, "delivered")
        self.assertEqual(recipient.inventory["herb"], 4)
        self.assertEqual(sender.inventory["herb"], 6)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "logistics_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())

    def test_failed_shipment_refunds_once(self) -> None:
        simulation = self.make_simulation()
        sender = self.add_tan_tu(simulation, "nguyen")
        self.add_tan_tu(simulation, "linh")
        sender.inventory = {"herb": 5}
        route = simulation.create_trade_route(
            "Mountain Road",
            "character",
            "nguyen",
            "character",
            "linh",
            transport_years=1,
        )
        shipment = simulation.dispatch_shipment(route.id, "nguyen", {"herb": 2})
        self.assertEqual(sender.inventory["herb"], 3)
        del simulation.characters["linh"]
        simulation.update_shipments()
        self.assertEqual(shipment.status, "failed")
        self.assertTrue(shipment.refunded)
        self.assertEqual(sender.inventory["herb"], 5)
        simulation.update_shipments()
        self.assertEqual(sender.inventory["herb"], 5)
        with self.assertRaises(ValueError):
            simulation.cancel_shipment(shipment.id)

    def test_shipment_cancel_waits_for_missing_source(self) -> None:
        simulation = self.make_simulation()
        sender = self.add_tan_tu(simulation, "nguyen")
        self.add_tan_tu(simulation, "linh")
        sender.inventory = {"herb": 5}
        route = simulation.create_trade_route(
            "Mountain Road",
            "character",
            "nguyen",
            "character",
            "linh",
        )
        shipment = simulation.dispatch_shipment(route.id, "nguyen", {"herb": 2})
        del simulation.characters["nguyen"]
        with self.assertRaises(ValueError):
            simulation.cancel_shipment(shipment.id)
        self.assertEqual(shipment.status, "in_transit")
        self.assertFalse(shipment.refunded)
        simulation.characters["nguyen"] = sender
        result = simulation.cancel_shipment(shipment.id)
        self.assertEqual(result["status"], "cancelled")
        self.assertEqual(result["refunded"], {"herb": 2})
        self.assertEqual(sender.inventory["herb"], 5)
        simulation.update_shipments()
        self.assertEqual(sender.inventory["herb"], 5)

    def test_branch_shipment_requires_leader_and_cancel_refunds(self) -> None:
        simulation = self.make_simulation()
        self.add_tan_tu(simulation, "nguyen")
        source = simulation.branches["branch_alchemy"]
        target = simulation.branches["branch_war"]
        source.inventory = {"herb": 20}
        target.inventory = {"herb": 0}
        route = simulation.create_trade_route(
            "War Road", "branch", source.id, "branch", target.id
        )
        with self.assertRaises(ValueError):
            simulation.dispatch_shipment(route.id, "nguyen", {"herb": 5})
        shipment = simulation.dispatch_shipment(route.id, "vuong", {"herb": 5})
        self.assertEqual(source.inventory["herb"], 15)
        result = simulation.cancel_shipment(shipment.id)
        self.assertEqual(result["status"], "cancelled")
        self.assertEqual(source.inventory["herb"], 20)
        self.assertEqual(target.inventory["herb"], 0)

    def test_shipment_validates_items_and_routes(self) -> None:
        simulation = self.make_simulation()
        self.add_tan_tu(simulation, "nguyen")
        self.add_tan_tu(simulation, "linh")
        with self.assertRaises(ValueError):
            simulation.create_trade_route(
                "Loop", "character", "nguyen", "character", "nguyen"
            )
        route = simulation.create_trade_route(
            "Road", "character", "nguyen", "character", "linh"
        )
        with self.assertRaises(ValueError):
            simulation.dispatch_shipment(route.id, "nguyen", {})
        self.assertEqual(simulation.shipments, {})

    def test_war_objective_and_supply_logistics(self) -> None:
        simulation = self.make_simulation()
        simulation.factions["enemy"] = Faction(
            "enemy", "Enemy", military=10, territory_defense=10
        )
        result = simulation.declare_war("enemy", objective="rescue")
        war = simulation.wars[result["war_id"]]
        self.assertEqual(war.objective, "rescue")
        supplier = self.add_tan_tu(simulation, "nguyen")
        supplier.inventory = {"pill": 2}
        simulation.send_war_supplies(war.id, "nguyen", {"pill": 2})
        self.assertEqual(supplier.inventory["pill"], 0)
        self.assertEqual(war.supplies["pill"], 2)
        simulation.update_war_logistics()
        self.assertEqual(war.supplies["pill"], 1)
        self.assertEqual(war.supply_shortage, 0)
        simulation.update_war_logistics()
        self.assertNotIn("pill", war.supplies)
        simulation.update_war_logistics()
        self.assertEqual(war.supply_shortage, 1)

    def test_mercenary_contract_requires_consent_and_pays(self) -> None:
        simulation = self.make_simulation()
        simulation.factions["enemy"] = Faction("enemy", "Enemy")
        war_id = simulation.declare_war("enemy")["war_id"]
        mercenary = self.add_tan_tu(simulation, "nguyen")
        mercenary.power["military"] = 80
        self.add_tan_tu(simulation, "linh")
        contract = simulation.hire_mercenary(war_id, "nguyen", 100)
        treasury = simulation.sect.treasury
        self.assertEqual(contract.status, "offered")
        self.assertEqual(simulation.sect.treasury, treasury)
        with self.assertRaises(ValueError):
            simulation.respond_mercenary_contract(contract.id, "linh", "accept")
        result = simulation.respond_mercenary_contract(
            contract.id, "nguyen", "accept"
        )
        self.assertEqual(result["status"], "active")
        self.assertEqual(result["fee_paid"], 100)
        self.assertEqual(simulation.sect.treasury, treasury - 100)
        self.assertEqual(simulation.wars[war_id].mercenary_ids, ["nguyen"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "mercenary_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())

    def test_mercenary_can_decline_without_payment(self) -> None:
        simulation = self.make_simulation()
        simulation.factions["enemy"] = Faction("enemy", "Enemy")
        war_id = simulation.declare_war("enemy")["war_id"]
        self.add_tan_tu(simulation, "nguyen")
        contract = simulation.hire_mercenary(war_id, "nguyen", 100)
        treasury = simulation.sect.treasury
        result = simulation.respond_mercenary_contract(
            contract.id, "nguyen", "decline"
        )
        self.assertEqual(result["status"], "declined")
        self.assertEqual(result["fee_paid"], 0)
        self.assertEqual(simulation.sect.treasury, treasury)
        self.assertEqual(simulation.wars[war_id].mercenary_ids, [])

    def test_influence_depends_on_issue(self) -> None:
        simulation = self.make_simulation()
        war = simulation.influence("war")
        production = simulation.influence("production")
        self.assertGreater(war["tran"], war["ly"])
        self.assertGreater(production["vuong"], production["tran"])
        self.assertAlmostEqual(sum(war.values()), 100, places=1)

    def test_transactions_update_ledger_and_reject_overdraft(self) -> None:
        simulation = self.make_simulation()
        simulation.transact(-30, "test expense", "player")
        simulation.transact(20, "test income", "player")
        self.assertEqual(simulation.sect.treasury, 90)
        self.assertEqual(len(simulation.sect.ledger), 2)
        with self.assertRaises(ValueError):
            simulation.transact(-1000, "invalid", "player")
        self.assertEqual(simulation.sect.treasury, 90)

    def test_production_consumes_herbs_and_delivers_pills(self) -> None:
        simulation = self.make_simulation()
        simulation.produce()
        branch = simulation.branches["branch_alchemy"]
        self.assertEqual(branch.inventory["herb"], 110)
        self.assertEqual(branch.inventory["pill"], 1)
        self.assertEqual(simulation.sect.treasury, 82)
        self.assertEqual(simulation.sect.inventory["pill"], 9)
        self.assertEqual(
            simulation.sect.treasury
            + sum(branch.treasury for branch in simulation.branches.values()),
            630,
        )

    def test_policy_cap_reduces_tribute(self) -> None:
        simulation = self.make_simulation()
        before = simulation.sect.treasury + sum(
            branch.treasury for branch in simulation.branches.values()
        )
        simulation.set_policy("tribute_rate_cap", 0.1)
        simulation.collect_tribute()
        after = simulation.sect.treasury + sum(
            branch.treasury for branch in simulation.branches.values()
        )
        self.assertEqual(after, before)
        uncapped = self.make_simulation()
        uncapped.collect_tribute()
        self.assertLess(simulation.sect.treasury, uncapped.sect.treasury)

    def test_production_reserve_keeps_pills(self) -> None:
        simulation = self.make_simulation()
        simulation.set_policy("production_reserve", 2)
        simulation.produce()
        branch = simulation.branches["branch_alchemy"]
        self.assertEqual(branch.inventory["pill"], 2)
        self.assertEqual(simulation.sect.treasury, 88)
        self.assertEqual(simulation.sect.inventory["pill"], 6)
        self.assertEqual(
            simulation.sect.treasury
            + sum(branch.treasury for branch in simulation.branches.values()),
            630,
        )

    def test_council_can_approve_or_reject_policy(self) -> None:
        simulation = self.make_simulation()
        simulation.set_policy("council_approval_required", True)
        rejected = simulation.set_policy("tribute_rate_cap", 0.2)
        self.assertFalse(rejected["passed"])
        self.assertNotIn("tribute_rate_cap", simulation.sect.policies)
        ly = simulation.characters["ly"]
        ly.loyalty["sect"] = 100
        ly.satisfaction = 100
        approved = simulation.set_policy("tribute_rate_cap", 0.2)
        self.assertTrue(approved["passed"])
        self.assertEqual(simulation.sect.policies["tribute_rate_cap"], 0.2)

    def test_contract_renegotiation_accepts_beneficial_changes(self) -> None:
        simulation = self.make_simulation()
        result = simulation.renegotiate_contract(
            "branch_cloud", {"tribute_rate": 0.2, "autonomy": 0.5}
        )
        contract = simulation.contracts["branch_cloud"]
        self.assertTrue(result["accepted"])
        self.assertEqual(contract.tribute_rate, 0.2)
        self.assertEqual(contract.autonomy, 0.5)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("contract_renegotiated", kinds)

    def test_contract_renegotiation_rejects_burdensome_changes(self) -> None:
        simulation = self.make_simulation()
        result = simulation.renegotiate_contract(
            "branch_cloud", {"military_obligation": 40}
        )
        leader = simulation.characters["ly"]
        self.assertFalse(result["accepted"])
        self.assertEqual(simulation.contracts["branch_cloud"].military_obligation, 20)
        self.assertEqual(leader.grievance, 15)
        self.assertEqual(leader.satisfaction, 45)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("contract_rejected", kinds)

    def test_contract_renegotiation_validates_changes(self) -> None:
        simulation = self.make_simulation()
        with self.assertRaises(ValueError):
            simulation.renegotiate_contract("branch_cloud", {})
        with self.assertRaises(ValueError):
            simulation.renegotiate_contract("branch_cloud", {"tribute_rate": 1.5})
        with self.assertRaises(ValueError):
            simulation.renegotiate_contract("branch_cloud", {"unknown": 1})

    def test_inheritance_can_be_split_across_heirs(self) -> None:
        simulation = self.make_simulation()
        result = simulation.assign_inheritance(
            {"chinh_quyen": "ly", "dao_thong": "tran", "tai_san": "vuong"}
        )
        self.assertEqual(result["chinh_quyen"], "ly")
        self.assertEqual(result["dao_thong"], "tran")
        self.assertEqual(result["tai_san"], "vuong")
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("inheritance_assigned", kinds)
        with self.assertRaises(ValueError):
            simulation.assign_inheritance({"unknown": "ly"})

    def test_succession_can_be_contested(self) -> None:
        simulation = self.make_simulation()
        heir = simulation.characters["ly"]
        heir.legitimacy = {"canh_gioi": 100}
        result = simulation.succeed("ly")
        self.assertFalse(result["completed"])
        self.assertEqual(simulation.sect.master_id, "player")
        self.assertEqual(heir.grievance, 10)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("succession_contested", kinds)

    def test_succession_recognizes_legitimate_heir(self) -> None:
        simulation = self.make_simulation()
        heir = simulation.characters["ly"]
        heir.legitimacy = {
            "di_chieu": 80,
            "huyet_thong": 80,
            "su_thua": 80,
            "canh_gioi": 80,
            "cong_lao": 80,
            "truong_lao": 80,
            "tin_vat": 80,
            "chu_ha": 80,
        }
        result = simulation.succeed("ly")
        self.assertTrue(result["completed"])
        self.assertEqual(result["legitimacy"], 80.0)
        self.assertEqual(result["council_support"], 100.0)
        self.assertEqual(simulation.sect.master_id, "ly")
        self.assertEqual(simulation.sect.inheritance["chinh_quyen"], "ly")
        self.assertEqual(simulation.characters["player"].role, "elder")
        self.assertEqual(heir.role, "master")
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("succession", kinds)

    def test_goal_completion_applies_power_and_history(self) -> None:
        simulation = self.make_simulation()
        ly = simulation.characters["ly"]
        ly.cultivation = 500
        goal = simulation.add_goal("ly", "breakthrough", "next_realm", required=5)
        simulation.update_goals()
        self.assertTrue(goal.completed)
        self.assertEqual(ly.cultivation, 510)
        self.assertEqual(ly.power["cultivation"], 42)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("goal_completed", kinds)

    def test_memory_pressure_increases_grievance(self) -> None:
        simulation = self.make_simulation()
        ly = simulation.characters["ly"]
        before = ly.grievance
        memory = simulation.add_memory(
            "ly", "punishment", "Test punishment", weight=8
        )
        simulation.update_politics()
        self.assertEqual(memory.weight, 8)
        self.assertGreater(ly.grievance, before)

    def test_goal_and_memory_validation(self) -> None:
        simulation = self.make_simulation()
        with self.assertRaises(ValueError):
            simulation.add_goal("ly", "unknown", "target")
        with self.assertRaises(ValueError):
            simulation.add_goal("ly", "avenge", "ly")
        with self.assertRaises(ValueError):
            simulation.add_goal("ly", "breakthrough", "next_realm", required=0)
        with self.assertRaises(ValueError):
            simulation.add_memory("ly", "punishment", "Invalid", weight=0)

    def test_conflict_resolution_follows_clan(self) -> None:
        simulation = self.make_simulation()
        ly = simulation.characters["ly"]
        ly.traits = ["trong_tinh", "ho_doan"]
        result = simulation.resolve_conflict("ly", "attack_clan", "defend_clan")
        self.assertEqual(result["decision"], "follow_clan")
        self.assertEqual(ly.loyalty["clan"], 98)
        self.assertEqual(ly.loyalty["sect"], 58)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("conflict_resolved", kinds)

    def test_conflict_resolution_can_defect_to_clan(self) -> None:
        simulation = self.make_simulation()
        ly = simulation.characters["ly"]
        ly.traits = ["trong_tinh", "ho_doan"]
        ly.grievance = 60
        result = simulation.resolve_conflict("ly", "attack_clan", "defend_clan")
        self.assertEqual(result["decision"], "defect_clan")
        self.assertEqual(ly.faction_id, "clan_ly")
        self.assertEqual(ly.loyalty["sect"], 50)
        self.assertEqual(ly.loyalty["master"], 36)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("defected_to_clan", kinds)

    def test_conflict_resolution_can_mediate(self) -> None:
        simulation = self.make_simulation()
        tran = simulation.characters["tran"]
        tran.traits = ["can_trong"]
        result = simulation.resolve_conflict("tran", "attack_clan", "defend_clan")
        self.assertEqual(result["decision"], "mediate")
        self.assertEqual(tran.loyalty["sect"], 86)
        self.assertEqual(tran.loyalty["clan"], 71)
        self.assertEqual(tran.satisfaction, 53)

    def test_conflict_resolution_validation_and_alignment(self) -> None:
        simulation = self.make_simulation()
        with self.assertRaises(KeyError):
            simulation.resolve_conflict("missing", "attack", "defend")
        with self.assertRaises(ValueError):
            simulation.resolve_conflict("ly", "", "defend")
        aligned = simulation.resolve_conflict("ly", "defend", "defend")
        self.assertEqual(aligned["decision"], "aligned")

    def test_delegation_is_accepted_and_controls_regency(self) -> None:
        simulation = self.make_simulation()
        vuong = simulation.characters["vuong"]
        vuong.loyalty = {"sect": 100, "master": 100, "clan": 90}
        vuong.satisfaction = 100
        result = simulation.delegate_authority("sect_leadership", "vuong")
        self.assertTrue(result["accepted"])
        self.assertEqual(
            simulation.sect.delegations["sect_leadership"], "vuong"
        )
        simulation.seclude("player", 5)
        self.assertEqual(simulation.sect.regent_id, "vuong")
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("authority_delegated", kinds)
        self.assertIn("seclusion_start", kinds)

    def test_delegation_can_be_rejected(self) -> None:
        simulation = self.make_simulation()
        ly = simulation.characters["ly"]
        ly.loyalty = {"sect": 0, "master": 0, "clan": 95}
        ly.satisfaction = 0
        ly.ambition = 0
        result = simulation.delegate_authority("war", "ly")
        self.assertFalse(result["accepted"])
        self.assertNotIn("war", simulation.sect.delegations)
        self.assertEqual(ly.grievance, 5)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("authority_rejected", kinds)

    def test_revoke_authority(self) -> None:
        simulation = self.make_simulation()
        tran = simulation.characters["tran"]
        tran.loyalty = {"sect": 100, "master": 100, "clan": 70}
        tran.satisfaction = 100
        simulation.delegate_authority("war", "tran")
        result = simulation.revoke_authority("war")
        self.assertTrue(result["revoked"])
        self.assertNotIn("war", simulation.sect.delegations)
        self.assertEqual(tran.loyalty["master"], 95)
        self.assertEqual(tran.grievance, 10)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("authority_revoked", kinds)

    def test_authority_validation(self) -> None:
        simulation = self.make_simulation()
        with self.assertRaises(ValueError):
            simulation.delegate_authority("unknown", "tran")
        with self.assertRaises(KeyError):
            simulation.delegate_authority("war", "missing")
        with self.assertRaises(KeyError):
            simulation.revoke_authority("war")
        simulation.characters["tran"].alive = False
        with self.assertRaises(ValueError):
            simulation.delegate_authority("war", "tran")

    def test_produce_pills_order_consumes_herbs_and_completes(self) -> None:
        simulation = self.make_simulation()
        result = simulation.issue_order(
            "player", "ly", "produce_pills", "branch_cloud", required=5
        )
        self.assertTrue(result["accepted"])
        order = simulation.orders[result["order_id"]]
        simulation.update_orders()
        simulation.update_orders()
        branch = simulation.branches["branch_cloud"]
        self.assertEqual(order.status, "completed")
        self.assertEqual(branch.inventory["herb"], 70)
        self.assertEqual(branch.inventory["pill"], 5)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("order_completed", kinds)

    def test_train_troops_order_completes(self) -> None:
        simulation = self.make_simulation()
        result = simulation.issue_order(
            "player", "tran", "train_troops", "militia", required=10
        )
        self.assertTrue(result["accepted"])
        order = simulation.orders[result["order_id"]]
        for _ in range(3):
            simulation.update_orders()
        self.assertEqual(order.status, "completed")
        self.assertEqual(simulation.characters["tran"].power["military"], 96)

    def test_training_charges_treasury_and_fails_without_funds(self) -> None:
        simulation = self.make_simulation()
        result = simulation.issue_order(
            "player", "tran", "train_troops", "militia", required=10
        )
        self.assertTrue(result["accepted"])
        for _ in range(3):
            simulation.update_orders()
        order = simulation.orders[result["order_id"]]
        self.assertEqual(order.status, "completed")
        self.assertEqual(simulation.sect.treasury, 99)
        self.assertEqual(simulation.characters["tran"].power["military"], 96)

        unfunded = self.make_simulation()
        unfunded.sect.treasury = 0
        result = unfunded.issue_order(
            "player", "tran", "train_troops", "militia", required=10
        )
        self.assertTrue(result["accepted"])
        for _ in range(3):
            unfunded.update_orders()
        order = unfunded.orders[result["order_id"]]
        self.assertEqual(order.status, "failed")
        self.assertEqual(unfunded.sect.treasury, 0)
        self.assertEqual(unfunded.characters["tran"].power["military"], 95)

    def test_order_can_be_rejected(self) -> None:
        simulation = self.make_simulation()
        ly = simulation.characters["ly"]
        ly.loyalty = {"sect": 0, "master": 0, "clan": 95}
        ly.satisfaction = 0
        ly.ambition = 0
        result = simulation.issue_order(
            "player", "ly", "produce_pills", "branch_cloud", required=5
        )
        self.assertFalse(result["accepted"])
        order = simulation.orders[result["order_id"]]
        simulation.update_orders()
        self.assertEqual(order.status, "rejected")
        self.assertEqual(order.progress, 0)
        self.assertEqual(simulation.branches["branch_cloud"].inventory["herb"], 80)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("order_rejected", kinds)

    def test_order_validation(self) -> None:
        simulation = self.make_simulation()
        with self.assertRaises(ValueError):
            simulation.issue_order("player", "tran", "unknown", "militia")
        with self.assertRaises(ValueError):
            simulation.issue_order("player", "tran", "train_troops", "")
        with self.assertRaises(ValueError):
            simulation.issue_order(
                "player", "tran", "train_troops", "militia", required=0
            )
        with self.assertRaises(KeyError):
            simulation.issue_order("player", "ly", "produce_pills", "missing_branch")
        with self.assertRaises(ValueError):
            simulation.issue_order("player", "player", "train_troops", "militia")

    def test_territory_produces_herbs_and_depletes(self) -> None:
        simulation = self.make_simulation()
        simulation.territories["t1"] = Territory(
            "t1",
            "Cloud Mountain",
            "branch_cloud",
            fertility=20,
            specialization="herb_farm",
        )
        simulation.update_territories()
        branch = simulation.branches["branch_cloud"]
        self.assertEqual(branch.inventory["herb"], 83)
        self.assertEqual(simulation.territories["t1"].fertility, 19)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("territory_depleted", kinds)

    def test_build_and_specialize_territory(self) -> None:
        simulation = self.make_simulation()
        simulation.sect.treasury = 500
        simulation.territories["t1"] = Territory(
            "t1", "Cloud Mountain", "branch_cloud"
        )
        result = simulation.build_territory("t1", "linh_dien")
        self.assertEqual(result["cost"], 100)
        self.assertEqual(simulation.sect.treasury, 400)
        self.assertEqual(simulation.territories["t1"].buildings["linh_dien"], 1)
        self.assertEqual(simulation.territories["t1"].prosperity, 55)
        self.assertEqual(simulation.sect.ledger[-1]["amount"], -100)
        simulation.specialize_territory("t1", "trade")
        simulation.update_territories()
        branch = simulation.branches["branch_cloud"]
        self.assertEqual(branch.treasury, 202)
        self.assertEqual(branch.inventory["herb"], 88)
        self.assertEqual(simulation.territories["t1"].prosperity, 57)

    def test_territory_validation(self) -> None:
        simulation = self.make_simulation()
        simulation.territories["t1"] = Territory(
            "t1", "Cloud Mountain", "branch_cloud"
        )
        with self.assertRaises(KeyError):
            simulation.build_territory("missing", "linh_dien")
        with self.assertRaises(ValueError):
            simulation.build_territory("t1", "unknown")
        with self.assertRaises(ValueError):
            simulation.specialize_territory("t1", "unknown")
        simulation.sect.treasury = 0
        with self.assertRaises(ValueError):
            simulation.build_territory("t1", "dan_cac")

    def test_war_attacker_can_win_with_pill_support(self) -> None:
        simulation = self.make_simulation()
        simulation.factions["enemy"] = Faction(
            "enemy", "Enemy Sect", military=100, territory_defense=50
        )
        war = simulation.declare_war("enemy")
        branch = simulation.branches["branch_cloud"]
        branch.inventory["pill"] = 100
        result = simulation.fight_war(
            war["war_id"], support_branch_id="branch_cloud", pill_support=100
        )
        self.assertEqual(result["status"], "attacker_won")
        self.assertEqual(branch.inventory["pill"], 0)
        self.assertGreater(result["loot"], 0)
        self.assertLess(simulation.factions["enemy"].military, 100)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("war_won", kinds)

    def test_war_defender_can_win(self) -> None:
        simulation = self.make_simulation()
        simulation.factions["enemy"] = Faction(
            "enemy", "Enemy Sect", military=1000, territory_defense=100
        )
        war = simulation.declare_war("enemy")
        result = simulation.fight_war(war["war_id"])
        self.assertEqual(result["status"], "defender_won")
        self.assertGreater(result["attacker_losses"], 0)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("war_defended", kinds)

    def test_war_validation(self) -> None:
        simulation = self.make_simulation()
        with self.assertRaises(KeyError):
            simulation.declare_war("missing")
        simulation.factions["enemy"] = Faction("enemy", "Enemy Sect")
        war = simulation.declare_war("enemy")
        with self.assertRaises(ValueError):
            simulation.declare_war("enemy")
        with self.assertRaises(KeyError):
            simulation.fight_war("missing")
        with self.assertRaises(ValueError):
            simulation.fight_war(war["war_id"], pill_support=-1)
        with self.assertRaises(ValueError):
            simulation.fight_war(war["war_id"], pill_support=1)
        with self.assertRaises(ValueError):
            simulation.fight_war(
                war["war_id"], support_branch_id="branch_cloud", pill_support=1
            )

    def test_observe_hides_secrets_without_intel(self) -> None:
        simulation = self.make_simulation()
        simulation.characters["ly"].secrets = {"real_power": 500, "lifespan": 30}
        public = simulation.observe_character("player", "ly")
        self.assertEqual(public["name"], "Ly")
        self.assertEqual(public["intel"]["confidence"], 0)
        self.assertEqual(public["intel"]["secrets"], {})
        self.assertNotIn("real_power", public)

    def test_gather_intelligence_reveals_secrets(self) -> None:
        simulation = self.make_simulation()
        ly = simulation.characters["ly"]
        ly.secrets = {"real_power": 500, "lifespan": 30, "plan": "rebel"}
        result = simulation.issue_order(
            "player", "tran", "gather_intelligence", "ly", required=5
        )
        self.assertTrue(result["accepted"])
        order = simulation.orders[result["order_id"]]
        simulation.update_orders()
        self.assertEqual(order.status, "completed")
        after = simulation.observe_character("player", "ly")
        self.assertEqual(after["intel"]["secrets"], ly.secrets)
        self.assertEqual(after["intel"]["confidence"], 55)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("intel_gathered", kinds)

    def test_intelligence_order_validation(self) -> None:
        simulation = self.make_simulation()
        with self.assertRaises(KeyError):
            simulation.issue_order("player", "tran", "gather_intelligence", "missing")
        with self.assertRaises(ValueError):
            simulation.issue_order("player", "tran", "gather_intelligence", "tran")
        with self.assertRaises(KeyError):
            simulation.observe_character("missing", "ly")
        with self.assertRaises(KeyError):
            simulation.observe_character("player", "missing")

    def test_gift_and_peace(self) -> None:
        simulation = self.make_simulation()
        simulation.sect.treasury = 1000
        simulation.factions["enemy"] = Faction("enemy", "Enemy Sect")
        war = simulation.declare_war("enemy")
        rejected = simulation.sign_peace(war["war_id"])
        self.assertFalse(rejected["accepted"])
        self.assertEqual(simulation.wars[war["war_id"]].status, "active")
        simulation.send_gift("enemy", 200)
        self.assertEqual(simulation.factions["enemy"].attitude, 20)
        self.assertEqual(simulation.sect.treasury, 800)
        accepted = simulation.sign_peace(war["war_id"])
        self.assertTrue(accepted["accepted"])
        self.assertEqual(simulation.wars[war["war_id"]].status, "peace")
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("diplomatic_gift", kinds)
        self.assertIn("peace_rejected", kinds)
        self.assertIn("war_peace", kinds)

    def test_alliance_requires_attitude_and_blocks_war(self) -> None:
        simulation = self.make_simulation()
        simulation.sect.treasury = 1000
        simulation.factions["enemy"] = Faction("enemy", "Enemy Sect")
        rejected = simulation.form_alliance("enemy")
        self.assertFalse(rejected["accepted"])
        self.assertFalse(simulation.factions["enemy"].allied)
        simulation.send_gift("enemy", 500)
        accepted = simulation.form_alliance("enemy")
        self.assertTrue(accepted["accepted"])
        self.assertTrue(simulation.factions["enemy"].allied)
        with self.assertRaises(ValueError):
            simulation.declare_war("enemy")
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("alliance_rejected", kinds)
        self.assertIn("alliance_formed", kinds)

    def test_diplomacy_validation(self) -> None:
        simulation = self.make_simulation()
        with self.assertRaises(KeyError):
            simulation.send_gift("missing", 100)
        simulation.factions["enemy"] = Faction("enemy", "Enemy Sect")
        with self.assertRaises(ValueError):
            simulation.send_gift("enemy", 0)
        with self.assertRaises(ValueError):
            simulation.send_gift("enemy", -1)
        simulation.sect.treasury = 0
        with self.assertRaises(ValueError):
            simulation.send_gift("enemy", 100)
        with self.assertRaises(KeyError):
            simulation.sign_peace("missing")
        with self.assertRaises(KeyError):
            simulation.form_alliance("missing")
        war = simulation.declare_war("enemy")
        simulation.wars[war["war_id"]].status = "peace"
        with self.assertRaises(ValueError):
            simulation.sign_peace(war["war_id"])

    def test_register_disciple_builds_lineage(self) -> None:
        simulation = self.make_simulation()
        result = simulation.register_disciple("player", "ly")
        self.assertEqual(result["lineage_id"], "player")
        self.assertEqual(simulation.characters["player"].lineage_id, "player")
        self.assertEqual(simulation.characters["ly"].master_id, "player")
        self.assertEqual(simulation.characters["ly"].lineage_id, "player")
        self.assertEqual(simulation.lineage_members("player"), ["ly", "player"])
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("disciple_registered", kinds)
        with self.assertRaises(ValueError):
            simulation.register_disciple("tran", "ly")
        with self.assertRaises(ValueError):
            simulation.register_disciple("player", "player")

    def test_lineage_influence_and_activation(self) -> None:
        simulation = self.make_simulation()
        simulation.register_disciple("player", "ly")
        simulation.register_disciple("player", "tran")
        ly = simulation.characters["ly"]
        ly.grievance = 40
        ly.ambition = 0
        simulation.update_politics()
        self.assertEqual(ly.faction_id, "player")
        self.assertGreater(
            simulation.lineage_influence("player", "sect_leadership"), 0
        )
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("lineage_activated", kinds)

    def test_lineage_bonus_in_legitimacy(self) -> None:
        simulation = self.make_simulation()
        ly = simulation.characters["ly"]
        ly.legitimacy = {
            "di_chieu": 50,
            "huyet_thong": 50,
            "su_thua": 50,
            "canh_gioi": 50,
            "cong_lao": 50,
            "truong_lao": 50,
            "tin_vat": 50,
            "chu_ha": 50,
        }
        self.assertEqual(simulation.legitimacy_score("ly"), 50)
        simulation.register_disciple("player", "ly")
        self.assertEqual(simulation.legitimacy_score("ly"), 60)

    def test_lifecycle_decline_and_collapse(self) -> None:
        simulation = self.make_simulation()
        simulation.sect.treasury = 0
        simulation.sect.vitality = 10
        simulation.sect.stability = 10
        for character in simulation.characters.values():
            if character.is_active(simulation.year):
                character.grievance = 100
        first = simulation.update_lifecycle()
        self.assertEqual(first["stage"], "declining")
        self.assertEqual(simulation.sect.vitality, 7)
        self.assertEqual(simulation.sect.stability, 5)
        second = simulation.update_lifecycle()
        self.assertEqual(second["stage"], "collapsed")
        self.assertEqual(simulation.sect.stability, 0)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("lifecycle_changed", kinds)

    def test_lifecycle_revival(self) -> None:
        simulation = self.make_simulation()
        simulation.sect.treasury = 1000
        simulation.sect.vitality = 48
        simulation.sect.stability = 48
        simulation.sect.stage = "declining"
        for character in simulation.characters.values():
            if character.is_active(simulation.year):
                character.grievance = 0
        result = simulation.update_lifecycle()
        self.assertEqual(result["stage"], "revived")
        self.assertEqual(simulation.sect.vitality, 50)
        self.assertEqual(simulation.sect.stability, 50)

    def test_lifecycle_prosperous(self) -> None:
        simulation = self.make_simulation()
        simulation.sect.treasury = 1000
        simulation.sect.vitality = 78
        simulation.sect.stability = 78
        simulation.sect.stage = "rising"
        for character in simulation.characters.values():
            if character.is_active(simulation.year):
                character.grievance = 0
        result = simulation.update_lifecycle()
        self.assertEqual(result["stage"], "prosperous")
        self.assertEqual(simulation.sect.vitality, 80)
        self.assertEqual(simulation.sect.stability, 80)

    def test_seclusion_installs_regent_and_ends_automatically(self) -> None:
        simulation = self.make_simulation()
        simulation.seclude("player", 5)
        self.assertEqual(simulation.sect.regent_id, "tran")
        simulation.run_years(5)
        self.assertEqual(simulation.year, 5)
        self.assertIsNone(simulation.characters["player"].secluded_until)
        self.assertIsNone(simulation.sect.regent_id)
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("seclusion_start", kinds)
        self.assertIn("seclusion_end", kinds)

    def test_grievance_can_replace_regent(self) -> None:
        simulation = self.make_simulation()
        simulation.seclude("player", 5)
        ly = simulation.characters["ly"]
        ly.grievance = 100
        ly.ambition = 100
        ly.power["doctrine"] = 100
        simulation.advance_year()
        self.assertEqual(simulation.sect.regent_id, "ly")
        kinds = {event["kind"] for event in simulation.sect.history}
        self.assertIn("regent_changed", kinds)

    def test_clan_assets_marriage_membership_and_snapshot(self) -> None:
        simulation = self.make_simulation()
        wanderer = self.add_tan_tu(simulation, "nguyen")
        simulation.register_clan_member("nguyen", "clan_ly")
        self.assertEqual(wanderer.affiliation, "clan")
        self.assertEqual(wanderer.clan_id, "clan_ly")
        with self.assertRaises(ValueError):
            simulation.register_clan_member("nguyen", "clan_tran")
        simulation.transact_clan("clan_ly", 50, "family estate", "ly")
        clan = simulation.clans["clan_ly"]
        self.assertEqual(clan.treasury, 150)
        self.assertEqual(clan.ledger[-1]["balance"], 150)
        with self.assertRaises(ValueError):
            simulation.transact_clan("clan_ly", -1000, "overdraft")
        marriage = simulation.marry_clans(
            "clan_ly", "ly", "clan_tran", "tran"
        )
        self.assertEqual(marriage.status, "offered")
        first_consent = simulation.respond_marriage(marriage.id, "ly", "accept")
        self.assertEqual(first_consent["status"], "offered")
        self.assertEqual(clan.stability, 70)
        second_consent = simulation.respond_marriage(marriage.id, "tran", "accept")
        self.assertEqual(second_consent["status"], "active")
        self.assertEqual(marriage.status, "active")
        self.assertEqual(clan.stability, 72)
        self.assertEqual(simulation.clans["clan_tran"].stability, 72)
        with self.assertRaises(ValueError):
            simulation.marry_clans(
                "clan_ly", "ly", "clan_tran", "tran"
            )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "clan_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())
        self.assertEqual(loaded.marriages[marriage.id].spouse_id, "tran")

    def test_marriage_requires_both_partners_consent(self) -> None:
        simulation = self.make_simulation()
        simulation.characters["ly"].loyalty["clan"] = 0
        simulation.characters["tran"].loyalty["clan"] = 0
        marriage = simulation.marry_clans(
            "clan_ly", "ly", "clan_tran", "tran"
        )
        self.assertEqual(marriage.status, "offered")
        simulation.respond_marriage(marriage.id, "ly", "accept")
        self.assertEqual(marriage.status, "offered")
        self.assertEqual(simulation.clans["clan_ly"].stability, 70)
        declined = simulation.respond_marriage(marriage.id, "tran", "decline")
        self.assertEqual(declined["status"], "declined")
        self.assertEqual(marriage.status, "declined")
        self.assertEqual(simulation.clans["clan_ly"].stability, 70)
        self.assertEqual(simulation.clans["clan_tran"].stability, 70)
        with self.assertRaises(ValueError):
            simulation.respond_marriage(marriage.id, "ly", "accept")

    def test_clan_succession_can_complete_or_be_contested(self) -> None:
        simulation = self.make_simulation()
        heir = Character(
            id="ly_heir",
            name="Ly Heir",
            role="disciple",
            affiliation="clan",
            clan_id="clan_ly",
            loyalty={"sect": 50, "master": 50, "clan": 90, "tan_tu": 0},
            legitimacy={"huyet_thong": 100},
        )
        simulation.characters[heir.id] = heir
        simulation.designate_clan_heir("clan_ly", heir.id)
        result = simulation.succeed_clan("clan_ly")
        self.assertTrue(result["completed"])
        self.assertEqual(simulation.clans["clan_ly"].leader_id, heir.id)
        self.assertIsNone(simulation.clans["clan_ly"].heir_id)
        self.assertEqual(heir.role, "clan_leader")
        self.assertEqual(simulation.characters["ly"].role, "elder")
        contested_heir = Character(
            id="tran_heir",
            name="Tran Heir",
            role="disciple",
            affiliation="clan",
            clan_id="clan_tran",
            loyalty={"sect": 50, "master": 50, "clan": 20, "tan_tu": 0},
            legitimacy={"huyet_thong": 100},
        )
        simulation.characters[contested_heir.id] = contested_heir
        simulation.clans["clan_tran"].stability = 20
        simulation.designate_clan_heir("clan_tran", contested_heir.id)
        contested = simulation.succeed_clan("clan_tran")
        self.assertFalse(contested["completed"])
        self.assertEqual(simulation.clans["clan_tran"].leader_id, "tran")
        self.assertEqual(contested_heir.grievance, 10)
        unproven_heir = Character(
            id="vuong_heir",
            name="Vuong Heir",
            role="disciple",
            affiliation="clan",
            clan_id="clan_vuong",
            loyalty={"sect": 50, "master": 50, "clan": 90, "tan_tu": 0},
        )
        simulation.characters[unproven_heir.id] = unproven_heir
        simulation.designate_clan_heir("clan_vuong", unproven_heir.id)
        unproven = simulation.succeed_clan("clan_vuong")
        self.assertFalse(unproven["completed"])
        self.assertEqual(unproven["legitimacy"], 0.0)

    def test_clan_lifecycle_and_legacy_snapshot_defaults(self) -> None:
        simulation = self.make_simulation()
        for character in simulation.characters.values():
            if character.clan_id == "clan_ly":
                character.clan_id = None
        clan = simulation.clans["clan_ly"]
        clan.treasury = 0
        clan.vitality = 5
        clan.stability = 5
        simulation.update_clans()
        self.assertEqual(clan.stage, "declining")
        simulation.update_clans()
        self.assertEqual(clan.stage, "collapsed")
        heir = Character(
            id="ly_heir",
            name="Ly Heir",
            role="disciple",
            affiliation="clan",
            clan_id="clan_ly",
        )
        simulation.characters[heir.id] = heir
        clan.treasury = 100
        clan.vitality = 60
        clan.stability = 60
        clan.stage = "declining"
        simulation.update_clans()
        self.assertEqual(clan.stage, "revived")
        legacy = simulation.snapshot()
        legacy.pop("marriages", None)
        for raw in legacy["clans"].values():
            for key in (
                "treasury",
                "inventory",
                "vitality",
                "stability",
                "stage",
                "heir_id",
                "ledger",
            ):
                raw.pop(key, None)
        restored = Simulation.from_snapshot(legacy)
        self.assertEqual(restored.clans["clan_ly"].treasury, 100)
        self.assertEqual(restored.clans["clan_ly"].stage, "founding")
        self.assertEqual(restored.marriages, {})

    def test_family_tree_multigenerational_bloodline_and_cycles(self) -> None:
        simulation = self.make_simulation()
        ly = simulation.characters["ly"]
        ly.bloodline = {"thien_phu": 80}
        child = Character(
            id="ly_child",
            name="Ly Child",
            role="disciple",
            affiliation="clan",
            clan_id="clan_ly",
            bloodline={"can_co": 40},
        )
        grandchild = Character(
            id="ly_grandchild",
            name="Ly Grandchild",
            role="disciple",
            affiliation="clan",
            clan_id="clan_ly",
        )
        simulation.characters[child.id] = child
        simulation.characters[grandchild.id] = grandchild
        simulation.record_parent_child("clan_ly", "ly", child.id)
        simulation.record_parent_child("clan_ly", child.id, grandchild.id)
        self.assertEqual(simulation.family_generation("ly"), 0)
        self.assertEqual(simulation.family_generation(child.id), 1)
        self.assertEqual(simulation.family_generation(grandchild.id), 2)
        self.assertEqual(
            simulation.family_ancestors(grandchild.id), ["ly", "ly_child"]
        )
        self.assertEqual(
            set(simulation.family_descendants("ly")), {child.id, grandchild.id}
        )
        self.assertEqual(
            simulation.bloodline_traits(grandchild.id),
            {"can_co": 20, "thien_phu": 20},
        )
        self.assertEqual(simulation.bloodline_score(grandchild.id), 40)
        tree = simulation.family_tree("clan_ly")
        self.assertEqual(len(tree["links"]), 2)
        self.assertEqual(tree["generations"][grandchild.id], 2)
        with self.assertRaises(ValueError):
            simulation.record_parent_child("clan_ly", grandchild.id, "ly")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "family_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())
        self.assertEqual(loaded.family_generation(grandchild.id), 2)

    def test_family_laws_control_succession_marriage_and_discipline(self) -> None:
        simulation = self.make_simulation()
        ly = simulation.characters["ly"]
        ly.bloodline = {"thien_phu": 100}
        child = Character(
            id="ly_child",
            name="Ly Child",
            role="disciple",
            affiliation="clan",
            clan_id="clan_ly",
            age=30,
        )
        simulation.characters[child.id] = child
        simulation.record_parent_child("clan_ly", "ly", child.id)
        simulation.set_family_law("clan_ly", "succession", "primogeniture")
        succession = simulation.succeed_clan("clan_ly")
        self.assertTrue(succession["completed"])
        self.assertEqual(succession["heir_id"], child.id)
        self.assertEqual(simulation.clans["clan_ly"].leader_id, child.id)
        grandchild = Character(
            id="ly_grandchild",
            name="Ly Grandchild",
            role="disciple",
            affiliation="clan",
            clan_id="clan_tran",
        )
        simulation.characters[grandchild.id] = grandchild
        simulation.record_parent_child("clan_tran", child.id, grandchild.id)
        self.assertEqual(simulation.family_generation(grandchild.id), 2)
        simulation.set_family_law("clan_tran", "marriage", "no_close_relative")
        with self.assertRaises(ValueError):
            simulation.marry_clans(
                "clan_ly", child.id, "clan_tran", grandchild.id
            )
        simulation.set_family_law("clan_ly", "marriage", "clan_only")
        with self.assertRaises(ValueError):
            simulation.marry_clans("clan_ly", child.id, "clan_tran", "tran")
        spouse = Character(
            id="ly_spouse",
            name="Ly Spouse",
            role="disciple",
            affiliation="clan",
            clan_id="clan_ly",
        )
        simulation.characters[spouse.id] = spouse
        previous_stability = simulation.clans["clan_ly"].stability
        marriage = simulation.marry_clans(
            "clan_ly", child.id, "clan_ly", spouse.id
        )
        simulation.respond_marriage(marriage.id, child.id, "accept")
        simulation.respond_marriage(marriage.id, spouse.id, "accept")
        self.assertEqual(
            simulation.clans["clan_ly"].stability, previous_stability + 2
        )
        simulation.set_family_law("clan_ly", "discipline", "family")
        punished = simulation.judge_clan_member("clan_ly", "ly", "punish")
        self.assertEqual(punished["grievance"], 20)
        simulation.set_family_law("clan_ly", "discipline", "sect")
        with self.assertRaises(ValueError):
            simulation.judge_clan_member("clan_ly", "ly", "pardon")
        pardoned = simulation.judge_clan_member(
            "clan_ly", "ly", "pardon", actor_id="player"
        )
        self.assertEqual(pardoned["grievance"], 0)

    def test_clan_estate_distribution_conserves_assets(self) -> None:
        simulation = self.make_simulation()
        clan = simulation.clans["clan_ly"]
        clan.treasury = 300
        clan.inventory = {"herb": 10, "pill": 4}
        child = Character(
            id="ly_child",
            name="Ly Child",
            role="disciple",
            affiliation="clan",
            clan_id="clan_ly",
        )
        simulation.characters[child.id] = child
        simulation.record_parent_child("clan_ly", "ly", child.id)
        result = simulation.distribute_clan_estate("clan_ly", child.id)
        self.assertEqual(result["treasury_transferred"], 300)
        self.assertEqual(clan.treasury, 0)
        self.assertEqual(clan.inventory, {})
        self.assertEqual(child.inventory["linh_thach"], 300)
        self.assertEqual(child.inventory["herb"], 10)
        self.assertEqual(child.inventory["pill"], 4)
        self.assertEqual(clan.ledger[-1]["amount"], -300)
        equal_simulation = self.make_simulation()
        equal_clan = equal_simulation.clans["clan_ly"]
        equal_clan.treasury = 300
        equal_clan.inventory = {"herb": 10}
        equal_child = Character(
            id="ly_child",
            name="Ly Child",
            role="disciple",
            affiliation="clan",
            clan_id="clan_ly",
        )
        equal_simulation.characters[equal_child.id] = equal_child
        equal_simulation.set_family_law("clan_ly", "inheritance", "equal")
        equal_simulation.distribute_clan_estate("clan_ly")
        self.assertEqual(equal_clan.treasury, 0)
        self.assertEqual(equal_clan.inventory, {})
        self.assertEqual(equal_simulation.characters["ly"].inventory["linh_thach"], 150)
        self.assertEqual(equal_child.inventory["linh_thach"], 150)
        self.assertEqual(equal_simulation.characters["ly"].inventory["herb"], 5)
        self.assertEqual(equal_child.inventory["herb"], 5)

    def test_army_assets_logistics_and_snapshot(self) -> None:
        simulation = self.make_simulation()
        simulation.sect.inventory = {"troops": 100, "weapon": 20, "food": 10}
        army = simulation.create_army(
            "sect",
            simulation.sect.id,
            "Cloud Guard",
            "player",
            troops=100,
            equipment={"weapon": 20},
            supplies={"food": 10},
        )
        self.assertEqual(simulation.sect.inventory, {})
        self.assertGreater(simulation.army_power(army.id), 0)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "army_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())
        simulation.recruit_troops(army.id, 50, 100)
        self.assertEqual(army.troop_count, 150)
        self.assertEqual(simulation.sect.treasury, 0)
        with self.assertRaises(ValueError):
            simulation.recruit_troops(army.id, 1, 1)
        simulation.sect.inventory["food"] = 5
        simulation.send_army_supplies(army.id, {"food": 5})
        self.assertEqual(army.supplies["food"], 15)
        simulation.update_armies()
        self.assertEqual(army.supplies["food"], 14)
        returned = simulation.disband_army(army.id)
        self.assertEqual(returned["returned"]["troops"], 150)
        self.assertEqual(army.status, "disbanded")
        self.assertEqual(simulation.army_power(army.id), 0)
        self.assertEqual(
            simulation.sect.inventory,
            {"troops": 150, "weapon": 20, "food": 14},
        )

    def test_army_contributes_to_war_power(self) -> None:
        simulation = self.make_simulation()
        simulation.factions["enemy"] = Faction(
            "enemy", "Enemy", military=1, territory_defense=1
        )
        simulation.sect.inventory = {"troops": 100, "food": 10}
        army = simulation.create_army(
            "sect",
            simulation.sect.id,
            "War Guard",
            "player",
            troops=100,
            supplies={"food": 10},
        )
        war = simulation.declare_war("enemy")
        simulation.assign_army_to_war(army.id, war["war_id"])
        result = simulation.fight_war(war["war_id"])
        baseline = self.make_simulation()
        baseline.factions["enemy"] = Faction(
            "enemy", "Enemy", military=1, territory_defense=1
        )
        baseline_war = baseline.declare_war("enemy")
        baseline_result = baseline.fight_war(baseline_war["war_id"])
        self.assertGreater(result["attacker_power"], baseline_result["attacker_power"])

    def test_vassal_consent_tribute_war_and_termination(self) -> None:
        simulation = self.make_simulation()
        contract = simulation.offer_vassal_contract(
            "branch",
            "branch_cloud",
            terms={"allow_exit": True},
        )
        with self.assertRaises(ValueError):
            simulation.respond_vassal_contract(contract.id, "player", "accept")
        response = simulation.respond_vassal_contract(contract.id, "ly", "accept")
        self.assertEqual(response["status"], "active")
        simulation.update_vassals()
        self.assertEqual(simulation.branches["branch_cloud"].treasury, 180)
        self.assertEqual(simulation.sect.treasury, 120)
        branch = simulation.branches["branch_cloud"]
        branch.inventory.update({"troops": 50, "weapon": 10, "food": 5})
        army = simulation.create_army(
            "branch",
            "branch_cloud",
            "Cloud vassal guard",
            "ly",
            troops=50,
            equipment={"weapon": 10},
            supplies={"food": 5},
        )
        self.assertGreater(simulation.vassal_military(), 0)
        simulation.factions["enemy"] = Faction("enemy", "Enemy")
        war = simulation.declare_war("enemy")
        call = simulation.call_vassal_to_war(contract.id, war["war_id"], "player")
        self.assertEqual(call["status"], "offered")
        self.assertNotIn(contract.id, simulation.wars[war["war_id"]].vassal_contract_ids)
        with self.assertRaises(ValueError):
            simulation.respond_vassal_war_call(
                contract.id, war["war_id"], "player", "accept"
            )
        accepted = simulation.respond_vassal_war_call(
            contract.id, war["war_id"], "ly", "accept"
        )
        self.assertEqual(accepted["status"], "accepted")
        self.assertIn(contract.id, simulation.wars[war["war_id"]].vassal_contract_ids)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "vassal_war_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(
            loaded.vassal_contracts[contract.id].war_consents[war["war_id"]],
            "accepted",
        )
        terminated = simulation.terminate_vassal_contract(contract.id, "ly")
        self.assertEqual(terminated["status"], "terminated")
        self.assertNotIn(contract.id, simulation.wars[war["war_id"]].vassal_contract_ids)
        self.assertEqual(simulation.vassal_military(), 0)
        self.assertEqual(simulation.armies[army.id].owner_id, "branch_cloud")

    def test_vassal_obligation_rejection_and_expiry(self) -> None:
        simulation = self.make_simulation()
        rejected = simulation.offer_vassal_contract(
            "clan",
            "clan_tran",
            terms={"tribute_rate": 1, "military_obligation": 1000, "autonomy": 0},
        )
        response = simulation.respond_vassal_contract(rejected.id, "tran", "accept")
        self.assertEqual(response["status"], "rejected")
        contract = simulation.offer_vassal_contract(
            "clan",
            "clan_vuong",
            terms={"military_obligation": 10, "allow_exit": True},
            duration_years=1,
        )
        simulation.respond_vassal_contract(contract.id, "vuong", "accept")
        leader = simulation.characters["vuong"]
        previous_grievance = leader.grievance
        report = simulation.update_vassals()
        self.assertFalse(report[contract.id]["obligation_met"])
        self.assertEqual(leader.grievance, previous_grievance + 5)
        simulation.year = 1
        expired = simulation.update_vassals()
        self.assertEqual(expired[contract.id]["status"], "expired")

    def test_vassal_suspension_resumes_when_leader_returns(self) -> None:
        simulation = self.make_simulation()
        contract = simulation.offer_vassal_contract("branch", "branch_cloud")
        simulation.respond_vassal_contract(contract.id, "ly", "accept")
        leader = simulation.characters["ly"]
        leader.secluded_until = 5
        suspended = simulation.update_vassals()
        self.assertEqual(suspended[contract.id]["status"], "suspended")
        simulation.year = 5
        resumed = simulation.update_vassals()
        self.assertEqual(resumed[contract.id]["status"], "active")

    def test_vassal_war_call_requires_specific_consent(self) -> None:
        simulation = self.make_simulation()
        contract = simulation.offer_vassal_contract(
            "branch", "branch_cloud", terms={"military_obligation": 0}
        )
        simulation.respond_vassal_contract(contract.id, "ly", "accept")
        simulation.factions["enemy"] = Faction("enemy", "Enemy")
        war = simulation.declare_war("enemy")
        call = simulation.call_vassal_to_war(contract.id, war["war_id"], "player")
        self.assertEqual(call["status"], "offered")
        self.assertEqual(simulation.wars[war["war_id"]].vassal_contract_ids, [])
        declined = simulation.respond_vassal_war_call(
            contract.id, war["war_id"], "ly", "decline"
        )
        self.assertEqual(declined["status"], "declined")
        self.assertEqual(contract.war_consents[war["war_id"]], "declined")
        self.assertEqual(simulation.wars[war["war_id"]].vassal_contract_ids, [])

    def test_clan_registration_cleans_tan_tu_group_state(self) -> None:
        simulation = self.make_simulation()
        leader = self.add_tan_tu(simulation, "wandering_strong")
        member = self.add_tan_tu(simulation, "nguyen")
        simulation.register_tan_tu(leader.id, "wandering_group")
        simulation.register_tan_tu(member.id, "wandering_group")
        result = simulation.register_clan_member(leader.id, "clan_ly")
        self.assertEqual(result["affiliation"], "clan")
        self.assertIsNone(leader.tan_tu_id)
        self.assertEqual(leader.faction_id, "clan_ly")
        self.assertEqual(simulation.tan_tu["wandering_group"].leader_id, member.id)
        self.assertEqual(simulation.tan_tu_members("wandering_group"), [member.id])
        simulation.register_clan_member(member.id, "clan_vuong")
        self.assertIsNone(member.tan_tu_id)
        self.assertEqual(member.faction_id, "clan_vuong")
        self.assertIsNone(simulation.tan_tu["wandering_group"].leader_id)
        self.assertEqual(simulation.tan_tu_members("wandering_group"), [])

    def test_sect_and_clan_shipments_require_owner_leader(self) -> None:
        simulation = self.make_simulation()
        self.add_tan_tu(simulation, "linh")
        clan = simulation.clans["clan_ly"]
        clan.inventory = {"herb": 5}
        target = simulation.branches["branch_war"]
        target.inventory = {"herb": 0}
        clan_route = simulation.create_trade_route(
            "Clan Road", "clan", clan.id, "branch", target.id
        )
        with self.assertRaises(ValueError):
            simulation.dispatch_shipment(clan_route.id, "tran", {"herb": 2})
        shipment = simulation.dispatch_shipment(clan_route.id, "ly", {"herb": 2})
        self.assertEqual(clan.inventory["herb"], 3)
        simulation.update_shipments()
        self.assertEqual(shipment.status, "delivered")
        self.assertEqual(target.inventory["herb"], 2)

        simulation.sect.inventory = {"herb": 4}
        sect_route = simulation.create_trade_route(
            "Sect Road", "sect", simulation.sect.id, "character", "linh"
        )
        with self.assertRaises(ValueError):
            simulation.dispatch_shipment(sect_route.id, "ly", {"herb": 4})
        sect_shipment = simulation.dispatch_shipment(
            sect_route.id, "player", {"herb": 4}
        )
        self.assertEqual(simulation.sect.inventory["herb"], 0)
        simulation.update_shipments()
        self.assertEqual(sect_shipment.status, "delivered")
        self.assertEqual(simulation.characters["linh"].inventory["herb"], 4)

    def test_party_ids_are_not_reused_after_disband(self) -> None:
        simulation = self.make_simulation()
        first = simulation.create_party("player", "first")
        second = simulation.create_party("ly", "second")
        simulation.leave_party(first.id, "player")
        third = simulation.create_party("tran", "third")
        self.assertEqual(first.id, "party_0")
        self.assertEqual(second.id, "party_1")
        self.assertEqual(third.id, "party_2")
        self.assertEqual(simulation.party_members(second.id), ["ly"])
        self.assertEqual(simulation.party_members(third.id), ["tran"])
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "party_save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.party_sequence, simulation.party_sequence)
        fourth = loaded.create_party("vuong", "fourth")
        self.assertEqual(fourth.id, "party_3")

    def test_order_requires_authorized_issuer(self) -> None:
        simulation = self.make_simulation()
        tán_tu = self.add_tan_tu(simulation, "nguyen")
        with self.assertRaises(ValueError):
            simulation.issue_order(tán_tu.id, "tran", "train_troops", "militia")
        with self.assertRaises(ValueError):
            simulation.issue_order("ly", "tran", "train_troops", "militia")
        simulation.sect.delegations["war"] = "ly"
        result = simulation.issue_order("ly", "tran", "train_troops", "militia")
        self.assertIn(result["status"], {"active", "rejected"})

    def test_war_excludes_independent_tan_tu_from_power_and_losses(self) -> None:
        simulation = self.make_simulation()
        for character in simulation.characters.values():
            character.power["military"] = 0
        player = simulation.characters["player"]
        player.power["military"] = 100
        tán_tu = self.add_tan_tu(simulation, "nguyen")
        tán_tu.power["military"] = 1000
        simulation.factions["enemy"] = Faction(
            "enemy", "Enemy", military=100000, territory_defense=100000
        )
        war = simulation.declare_war("enemy")
        result = simulation.fight_war(war["war_id"])
        self.assertLess(result["attacker_power"], 121)
        self.assertEqual(tán_tu.power["military"], 1000)
        self.assertLess(player.power["military"], 100)

    def test_mercenary_power_is_counted_once(self) -> None:
        simulation = self.make_simulation()
        for character in simulation.characters.values():
            character.power["military"] = 0
        mercenary = self.add_tan_tu(simulation, "nguyen")
        mercenary.power["military"] = 80
        simulation.factions["enemy"] = Faction(
            "enemy", "Enemy", military=100000, territory_defense=100000
        )
        war_id = simulation.declare_war("enemy")["war_id"]
        contract = simulation.hire_mercenary(war_id, mercenary.id, 1)
        simulation.respond_mercenary_contract(contract.id, mercenary.id, "accept")
        result = simulation.fight_war(war_id)
        self.assertLess(result["attacker_power"], 80)

    def test_atomic_save_preserves_original_and_recovers_backup(self) -> None:
        simulation = self.make_simulation()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "atomic_save.json"
            simulation.save(path)
            original = path.read_text(encoding="utf-8")
            simulation.sect.treasury = 777
            with mock.patch(
                "thien_dao.kernel.persistence.os.replace",
                side_effect=OSError("simulated replace failure"),
            ):
                with self.assertRaises(OSError):
                    simulation.save(path)
            self.assertEqual(path.read_text(encoding="utf-8"), original)
            self.assertTrue(Path(str(path) + ".bak").exists())
            path.write_text("{broken json", encoding="utf-8")
            recovered = Simulation.load(path)
            self.assertEqual(recovered.sect.treasury, 100)

    def test_snapshot_schema_version_and_legacy_defaults(self) -> None:
        simulation = self.make_simulation()
        legacy = simulation.snapshot()
        legacy.pop("schema_version")
        restored = Simulation.from_snapshot(legacy)
        self.assertEqual(restored.snapshot()["schema_version"], 2)
        unsupported = simulation.snapshot()
        unsupported["schema_version"] = 999
        with self.assertRaises(ValueError):
            Simulation.from_snapshot(unsupported)
        invalid = simulation.snapshot()
        invalid["schema_version"] = True
        with self.assertRaises(ValueError):
            Simulation.from_snapshot(invalid)

    def test_history_and_world_events_are_bounded_with_monotonic_ids(self) -> None:
        simulation = Simulation(
            Sect(id="sect", name="Empty", master_id="player"), seed=3
        )
        for index in range(HISTORY_LIMIT + 20):
            simulation.record_history("test", "player", str(index))
        self.assertEqual(len(simulation.sect.history), HISTORY_LIMIT)
        self.assertEqual(simulation.sect.history[-1]["summary"], str(HISTORY_LIMIT + 19))
        for index in range(WORLD_EVENT_LIMIT + 20):
            simulation.record_world_event("test", str(index))
        self.assertEqual(len(simulation.world_events), WORLD_EVENT_LIMIT)
        self.assertEqual(simulation.world_event_sequence, WORLD_EVENT_LIMIT + 20)
        self.assertEqual(len(set(simulation.world_events)), WORLD_EVENT_LIMIT)
        restored = Simulation.from_snapshot(simulation.snapshot())
        event = restored.record_world_event("after_load", "after load")
        self.assertEqual(event.id, f"world_event_{WORLD_EVENT_LIMIT + 20}")
        self.assertEqual(len(restored.world_events), WORLD_EVENT_LIMIT)
        legacy = simulation.snapshot()
        legacy.pop("world_event_sequence")
        legacy["world_events"] = dict(reversed(list(legacy["world_events"].items())))
        legacy_restored = Simulation.from_snapshot(legacy)
        legacy_event = legacy_restored.record_world_event("after_legacy", "after legacy")
        self.assertEqual(legacy_event.id, f"world_event_{WORLD_EVENT_LIMIT + 20}")

    def test_quiet_time_skip_matches_annual_simulation(self) -> None:
        def empty_simulation() -> Simulation:
            return Simulation(
                Sect(id="sect", name="Empty", master_id="player"), seed=3
            )

        fast = empty_simulation()
        annual = empty_simulation()
        fast.run_years(100)
        for _ in range(100):
            annual.advance_year()
        self.assertEqual(fast.snapshot(), annual.snapshot())

    def test_large_quiet_skip_retains_latest_bounded_pulses(self) -> None:
        simulation = Simulation(
            Sect(
                id="sect",
                name="Empty",
                master_id="player",
                vitality=0,
                stability=0,
                stage="collapsed",
            ),
            seed=3,
        )
        with mock.patch.object(
            simulation, "advance_year", wraps=simulation.advance_year
        ) as advance:
            simulation.run_years(6000)
        self.assertEqual(advance.call_count, 0)
        self.assertEqual(simulation.year, 6000)
        self.assertEqual(len(simulation.world_events), WORLD_EVENT_LIMIT)
        self.assertEqual(simulation.world_event_sequence, 600)
        events = list(simulation.world_events.values())
        self.assertEqual(events[0].year, 1010)
        self.assertEqual(events[-1].year, 6000)

    def test_json_save_load_round_trip(self) -> None:
        simulation = self.make_simulation()
        simulation.add_goal("ly", "breakthrough", "next_realm", required=100)
        simulation.add_memory("ly", "punishment", "Test memory", weight=3)
        simulation.issue_order("player", "tran", "train_troops", "militia", required=10)
        simulation.territories["t1"] = Territory(
            "t1", "Cloud Mountain", "branch_cloud"
        )
        simulation.factions["enemy"] = Faction("enemy", "Enemy Sect", attitude=20)
        war = simulation.declare_war("enemy")
        simulation.sign_peace(war["war_id"])
        simulation.characters["ly"].secrets = {"real_power": 500}
        simulation.issue_order("player", "tran", "gather_intelligence", "ly", required=5)
        simulation.register_disciple("player", "ly")
        simulation.sect.vitality = 40
        simulation.sect.stability = 40
        simulation.sect.stage = "declining"
        simulation.seclude("player", 3)
        simulation.run_years(2)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save.json"
            simulation.save(path)
            loaded = Simulation.load(path)
        self.assertEqual(loaded.snapshot(), simulation.snapshot())


if __name__ == "__main__":
    unittest.main()

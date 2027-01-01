import unittest

import thien_dao.models as compatibility_models
from thien_dao import Simulation, l1_social, l2_simulation
from thien_dao.kernel import constants as kernel_constants
from thien_dao.l1_social import models as social_models
from thien_dao.l1_social.authority import AuthorityMixin
from thien_dao.l1_social.contracts import ContractMixin
from thien_dao.l1_social.ownership import OwnershipMixin
from thien_dao.l1_social.reputation import ReputationMixin
from thien_dao.l1_social.identity import IdentityMixin
from thien_dao.l1_social.intelligence import IntelligenceMixin
from thien_dao.l1_social.memory import MemoryMixin
from thien_dao.l1_social.party import PartyMixin
from thien_dao.l1_social.power import PowerMixin
from thien_dao.l1_social.relationships import RelationshipMixin
from thien_dao.l2_simulation import constants as simulation_constants
from thien_dao.l2_simulation import models as simulation_models
from thien_dao.l2_simulation.chronicle import ChronicleMixin
from thien_dao.l2_simulation.diplomacy import DiplomacyMixin
from thien_dao.l2_simulation.dynasty import DynastyMixin
from thien_dao.l2_simulation.economy import EconomyMixin
from thien_dao.l2_simulation.military import MilitaryMixin
from thien_dao.l2_simulation.orders import OrderMixin
from thien_dao.l2_simulation.politics import PoliticsMixin
from thien_dao.l2_simulation.scheduler import SchedulerMixin


class ArchitectureTest(unittest.TestCase):
    def test_compatibility_models_are_the_layer_models(self) -> None:
        self.assertIs(compatibility_models.Character, social_models.Character)
        self.assertIs(compatibility_models.Marriage, social_models.Marriage)
        self.assertIs(compatibility_models.War, simulation_models.War)
        self.assertIs(compatibility_models.Shipment, simulation_models.Shipment)

    def test_layer_packages_export_the_same_models(self) -> None:
        self.assertIs(l1_social.Character, social_models.Character)
        self.assertIs(l2_simulation.War, simulation_models.War)

    def test_relationship_methods_are_exposed_through_l1_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, RelationshipMixin))
        self.assertIs(Simulation.family_tree, RelationshipMixin.family_tree)
        self.assertIs(
            Simulation.register_clan_member,
            RelationshipMixin.register_clan_member,
        )

    def test_contract_methods_are_exposed_through_l1_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, ContractMixin))
        self.assertIs(Simulation.respond_marriage, ContractMixin.respond_marriage)
        self.assertIs(
            Simulation.respond_vassal_war_call,
            ContractMixin.respond_vassal_war_call,
        )

    def test_authority_methods_are_exposed_through_l1_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, AuthorityMixin))
        self.assertIs(Simulation.set_policy, AuthorityMixin.set_policy)
        self.assertIs(Simulation.issue_order, AuthorityMixin.issue_order)
        self.assertIs(Simulation.seclude, AuthorityMixin.seclude)

    def test_ownership_methods_are_exposed_through_l1_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, OwnershipMixin))
        self.assertIs(Simulation.transact, OwnershipMixin.transact)
        self.assertIs(
            Simulation.distribute_clan_estate,
            OwnershipMixin.distribute_clan_estate,
        )
        self.assertIs(Simulation._owner_inventory, OwnershipMixin._owner_inventory)

    def test_reputation_methods_are_exposed_through_l1_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, ReputationMixin))
        self.assertIs(Simulation.record_reputation, ReputationMixin.record_reputation)
        self.assertIs(Simulation.social_attitude, ReputationMixin.social_attitude)

    def test_memory_methods_are_exposed_through_l1_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, MemoryMixin))
        self.assertIs(Simulation.add_memory, MemoryMixin.add_memory)
        self.assertIs(Simulation.update_goals, MemoryMixin.update_goals)
        self.assertIs(Simulation.leave_legacy, MemoryMixin.leave_legacy)

    def test_economy_methods_are_exposed_through_l2_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, EconomyMixin))
        self.assertIs(Simulation.start_production, EconomyMixin.start_production)
        self.assertIs(Simulation.dispatch_shipment, EconomyMixin.dispatch_shipment)
        self.assertIs(Simulation.update_territories, EconomyMixin.update_territories)

    def test_military_methods_are_exposed_through_l2_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, MilitaryMixin))
        self.assertIs(Simulation.create_army, MilitaryMixin.create_army)
        self.assertIs(Simulation.fight_war, MilitaryMixin.fight_war)
        self.assertIs(Simulation.update_vassals, MilitaryMixin.update_vassals)

    def test_dynasty_methods_are_exposed_through_l2_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, DynastyMixin))
        self.assertIs(Simulation.succeed, DynastyMixin.succeed)
        self.assertIs(Simulation.succeed_clan, DynastyMixin.succeed_clan)
        self.assertIs(Simulation.legitimacy_score, DynastyMixin.legitimacy_score)

    def test_scheduler_methods_are_exposed_through_l2_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, SchedulerMixin))
        self.assertIs(Simulation.advance_year, SchedulerMixin.advance_year)
        self.assertIs(Simulation.run_years, SchedulerMixin.run_years)
        self.assertIs(Simulation.update_lifecycle, SchedulerMixin.update_lifecycle)

    def test_diplomacy_methods_are_exposed_through_l2_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, DiplomacyMixin))
        self.assertIs(Simulation.send_gift, DiplomacyMixin.send_gift)
        self.assertIs(Simulation.sign_peace, DiplomacyMixin.sign_peace)
        self.assertIs(Simulation.form_alliance, DiplomacyMixin.form_alliance)

    def test_chronicle_methods_are_exposed_through_l2_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, ChronicleMixin))
        self.assertIs(Simulation.record_history, ChronicleMixin.record_history)
        self.assertIs(Simulation.world_feed, ChronicleMixin.world_feed)
        self.assertIs(
            Simulation.record_world_event, ChronicleMixin.record_world_event
        )

    def test_power_methods_are_exposed_through_l1_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, PowerMixin))
        self.assertIs(Simulation.influence, PowerMixin.influence)
        self.assertIs(Simulation._score, PowerMixin._score)

    def test_politics_methods_are_exposed_through_l2_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, PoliticsMixin))
        self.assertIs(Simulation.update_politics, PoliticsMixin.update_politics)
        self.assertIs(Simulation.resolve_conflict, PoliticsMixin.resolve_conflict)

    def test_order_methods_are_exposed_through_l2_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, OrderMixin))
        self.assertIs(Simulation.update_orders, OrderMixin.update_orders)

    def test_identity_methods_are_exposed_through_l1_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, IdentityMixin))
        self.assertIs(Simulation.register_tan_tu, IdentityMixin.register_tan_tu)
        self.assertIs(Simulation.register_disciple, IdentityMixin.register_disciple)
        self.assertIs(Simulation.patron_contracts, IdentityMixin.patron_contracts)

    def test_party_methods_are_exposed_through_l1_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, PartyMixin))
        self.assertIs(Simulation.create_party, PartyMixin.create_party)
        self.assertIs(Simulation.respond_party_task, PartyMixin.respond_party_task)
        self.assertIs(Simulation.update_party_tasks, PartyMixin.update_party_tasks)

    def test_intelligence_methods_are_exposed_through_l1_mixin(self) -> None:
        self.assertTrue(issubclass(Simulation, IntelligenceMixin))
        self.assertIs(
            Simulation.reveal_intelligence, IntelligenceMixin.reveal_intelligence
        )
        self.assertIs(Simulation.observe_character, IntelligenceMixin.observe_character)

    def test_constants_are_shared_without_copying(self) -> None:
        self.assertIs(
            compatibility_models.AFFILIATIONS, kernel_constants.AFFILIATIONS
        )
        self.assertIs(
            compatibility_models.WAR_OBJECTIVES,
            simulation_constants.WAR_OBJECTIVES,
        )


if __name__ == "__main__":
    unittest.main()

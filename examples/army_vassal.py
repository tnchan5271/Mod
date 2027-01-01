import json

from thien_dao import Faction
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    simulation.sect.inventory = {"troops": 100, "weapon": 20, "food": 10}
    sect_army = simulation.create_army(
        "sect",
        simulation.sect.id,
        "Thien Dao Guard",
        "player",
        troops=100,
        equipment={"weapon": 20},
        supplies={"food": 10},
    )
    contract = simulation.offer_vassal_contract(
        "branch", "branch_cloud", terms={"allow_exit": True}
    )
    response = simulation.respond_vassal_contract(contract.id, "ly", "accept")
    branch = simulation.branches["branch_cloud"]
    branch.inventory.update({"troops": 50, "weapon": 10, "food": 5})
    vassal_army = simulation.create_army(
        "branch",
        "branch_cloud",
        "Thanh Van Vassal Guard",
        "ly",
        troops=50,
        equipment={"weapon": 10},
        supplies={"food": 5},
    )
    simulation.update_vassals()
    simulation.factions["enemy"] = Faction("enemy", "Enemy Clan")
    war = simulation.declare_war("enemy")
    simulation.assign_army_to_war(sect_army.id, war["war_id"])
    simulation.call_vassal_to_war(contract.id, war["war_id"], "player")
    simulation.respond_vassal_war_call(
        contract.id, war["war_id"], "ly", "accept"
    )
    battle = simulation.fight_war(war["war_id"])
    print(
        json.dumps(
            {
                "vassal_response": response,
                "sect_army": {
                    "id": sect_army.id,
                    "power": simulation.army_power(sect_army.id),
                },
                "vassal_army": {
                    "id": vassal_army.id,
                    "power": simulation.army_power(vassal_army.id),
                },
                "battle": battle,
                "deterrence": simulation.deterrence_report(),
                "sect_ledger_tail": simulation.sect.ledger[-3:],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

import json

from thien_dao import Character, Faction
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    simulation.factions["enemy"] = Faction("enemy", "Enemy", military=10)
    war_id = simulation.declare_war("enemy", objective="rescue")["war_id"]
    for character_id, name in (("nguyen", "Nguyên"), ("linh", "Linh")):
        simulation.characters[character_id] = Character(
            id=character_id,
            name=name,
            role="tan_tu",
            affiliation="tan_tu",
            power={"military": 80, "relationships": 60},
            inventory={"pill": 2} if character_id == "nguyen" else {},
            loyalty={"sect": 0, "master": 0, "clan": 0, "tan_tu": 90},
        )
    simulation.send_war_supplies(war_id, "nguyen", {"pill": 2})
    contract = simulation.hire_mercenary(war_id, "linh", 50)
    simulation.respond_mercenary_contract(contract.id, "linh", "accept")
    simulation.run_years(1)
    war = simulation.wars[war_id]
    print(
        json.dumps(
            {
                "objective": war.objective,
                "supplies": war.supplies,
                "supply_shortage": war.supply_shortage,
                "mercenary_status": contract.status,
                "mercenary_ids": war.mercenary_ids,
                "treasury": simulation.sect.treasury,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

import json

from thien_dao import Faction
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    simulation.factions["enemy"] = Faction(
        "enemy", "Enemy Sect", military=100, territory_defense=50
    )
    war = simulation.declare_war("enemy")
    simulation.branches["branch_cloud"].inventory["pill"] = 100
    result = simulation.fight_war(
        war["war_id"], support_branch_id="branch_cloud", pill_support=100
    )
    print(
        json.dumps(
            {
                "war": result,
                "faction_military": simulation.factions["enemy"].military,
                "branch_cloud": simulation.branches["branch_cloud"].inventory,
                "sect_treasury": simulation.sect.treasury,
                "last_events": simulation.sect.history[-2:],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

import json

from thien_dao import Territory
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    simulation.territories["t1"] = Territory(
        "t1", "Thanh Van Ling Son", "branch_cloud", fertility=20
    )
    simulation.specialize_territory("t1", "herb_farm")
    build_result = simulation.build_territory("t1", "linh_dien")
    simulation.update_territories()
    territory = simulation.territories["t1"]
    print(
        json.dumps(
            {
                "build": build_result,
                "territory": {
                    "fertility": territory.fertility,
                    "prosperity": territory.prosperity,
                    "specialization": territory.specialization,
                    "buildings": territory.buildings,
                },
                "branch_cloud": simulation.branches["branch_cloud"].inventory,
                "sect_treasury": simulation.sect.treasury,
                "last_events": simulation.sect.history[-3:],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

import json

from thien_dao import Faction
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    simulation.factions["enemy"] = Faction(
        "enemy", "Enemy Sect", military=100, territory_defense=50
    )
    war = simulation.declare_war("enemy")
    rejected = simulation.sign_peace(war["war_id"])
    simulation.send_gift("enemy", 200)
    peace = simulation.sign_peace(war["war_id"])
    simulation.send_gift("enemy", 300)
    alliance = simulation.form_alliance("enemy")
    print(
        json.dumps(
            {
                "peace_rejected": rejected,
                "peace": peace,
                "alliance": alliance,
                "attitude": simulation.factions["enemy"].attitude,
                "allied": simulation.factions["enemy"].allied,
                "war_status": simulation.wars[war["war_id"]].status,
                "sect_treasury": simulation.sect.treasury,
                "last_events": simulation.sect.history[-4:],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

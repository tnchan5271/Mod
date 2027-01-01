import json

from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    vuong = simulation.characters["vuong"]
    vuong.loyalty = {"sect": 100, "master": 100, "clan": 90}
    vuong.satisfaction = 100
    result = simulation.delegate_authority("sect_leadership", "vuong")
    simulation.seclude("player", 10)
    print(
        json.dumps(
            {
                "delegation": result,
                "delegations": simulation.sect.delegations,
                "regent_during_seclusion": simulation.sect.regent_id,
                "last_events": simulation.sect.history[-2:],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

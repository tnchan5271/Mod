import json

from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    resource_seat = simulation.appoint_elder(
        "ly", "resource_distribution", term_years=5
    )
    vote = simulation.council_vote("tribute_rate_cap", 0.2)
    tran = simulation.characters["tran"]
    tran.loyalty = {"sect": 100, "master": 100, "clan": 70}
    tran.satisfaction = 100
    tran.ambition = 100
    war_seat = simulation.appoint_elder("tran", "war", term_years=1)
    delegation = simulation.delegate_authority("war", "tran")
    simulation.run_years(1)
    print(
        json.dumps(
            {
                "council_votes": vote["votes"],
                "resource_seat_status": resource_seat.status,
                "war_seat_status": war_seat.status,
                "delegation_accepted": delegation["accepted"],
                "war_delegation_after_term": simulation.sect.delegations.get("war"),
                "elder_events": [
                    event["kind"]
                    for event in simulation.sect.history
                    if event["kind"].startswith("elder_")
                    or event["kind"] == "authority_revoked"
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

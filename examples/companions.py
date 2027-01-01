import json

from thien_dao import Character
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    for character_id, name, combat in (
        ("nguyen", "Nguyên", 85),
        ("linh", "Linh", 65),
    ):
        simulation.characters[character_id] = Character(
            id=character_id,
            name=name,
            role="tan_tu",
            affiliation="tan_tu",
            combat=combat,
            crafting=60,
            administration=70,
            power={"combat": combat, "crafting": 60, "relationships": 70},
            loyalty={"sect": 0, "master": 0, "clan": 0, "tan_tu": 90},
        )
    party = simulation.create_party("nguyen", "Blue Sword")
    invitation = simulation.invite_to_party(party.id, "linh")
    simulation.respond_party_invitation(invitation.id, "linh", "accept")
    contract = simulation.offer_personal_contract(
        "ly", "nguyen", "khanh_khanh", 10, {"stipend": 500}
    )
    simulation.respond_personal_contract(contract.id, "nguyen", "accept")
    task = simulation.create_party_task(
        party.id, "hunt", "white_beast", required=5
    )
    simulation.respond_party_task(task.id, "nguyen", "accept")
    simulation.respond_party_task(task.id, "linh", "accept")
    simulation.run_years(1)
    print(
        json.dumps(
            {
                "party_members": simulation.party_members(party.id),
                "task_status": task.status,
                "task_progress": task.progress,
                "patron_contracts": len(simulation.patron_contracts("nguyen")),
                "patron_influence": simulation.patron_influence(
                    "nguyen", "sect_leadership"
                ),
                "completed_party_events": len(
                    [
                        event
                        for event in simulation.world_feed()
                        if event["kind"] == "party_task_completed"
                    ]
                ),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

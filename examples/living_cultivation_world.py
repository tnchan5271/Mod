import json

from thien_dao import Character
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    simulation.characters["truong_sinh"] = Character(
        id="truong_sinh",
        name="Lý Trường Sinh",
        role="tan_tu",
        affiliation="tan_tu",
        cultivation=180,
        crafting=95,
        administration=70,
        power={"cultivation": 180, "crafting": 95, "relationships": 80},
        loyalty={"sect": 0, "master": 0, "clan": 0, "tan_tu": 90},
    )
    simulation.characters["linh"] = Character(
        id="linh",
        name="Linh Nhi",
        role="tan_tu",
        affiliation="tan_tu",
        power={"cultivation": 60, "relationships": 50},
        loyalty={"sect": 0, "master": 0, "clan": 0, "tan_tu": 80},
    )
    simulation.register_tan_tu("truong_sinh", "tan_tu_group")
    simulation.add_social_role("truong_sinh", "dan_su")
    contract = simulation.offer_personal_contract(
        "ly",
        "truong_sinh",
        "khanh_khanh",
        30,
        {"stipend": 1200, "access": "library"},
    )
    simulation.renegotiate_personal_contract(
        contract.id,
        "ly",
        {"stipend": 1200, "access": "library", "war_outside": False},
    )
    simulation.respond_personal_contract(
        contract.id,
        "truong_sinh",
        "accept",
    )
    favor = simulation.record_favor("truong_sinh", "ly", "on_rescue", 1)
    simulation.respond_favor(favor.id, "ly", "accept")
    simulation.record_world_event(
        "market", "Linh thảo Đông Vực tăng giá", public=True
    )
    simulation.run_years(30)
    legacy = simulation.leave_legacy(
        "truong_sinh", "doctrine", "linh", {"school": "healing"}
    )
    simulation.characters["truong_sinh"].alive = False
    simulation.claim_legacy(legacy.id, "linh")
    character = simulation.characters["truong_sinh"]
    print(
        json.dumps(
            {
                "year": simulation.year,
                "affiliation": character.affiliation,
                "social_roles": [
                    {"kind": role.kind, "active": role.active}
                    for role in character.social_roles
                ],
                "contract_status": contract.status,
                "favor_status": favor.status,
                "visible_world_events": len(simulation.world_feed("truong_sinh")),
                "world_pulse_events": len(
                    [
                        event
                        for event in simulation.world_feed()
                        if event["kind"] == "world_pulse"
                    ]
                ),
                "legacy_status": legacy.status,
                "legacy_heir": legacy.claimed_by,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

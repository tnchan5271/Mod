import json

from thien_dao import Character
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    for character_id, name, herbs in (
        ("nguyen", "Nguyên", 12),
        ("linh", "Linh", 0),
    ):
        simulation.characters[character_id] = Character(
            id=character_id,
            name=name,
            role="tan_tu",
            affiliation="tan_tu",
            inventory={"herb": herbs},
            loyalty={"sect": 0, "master": 0, "clan": 0, "tan_tu": 90},
        )
    route = simulation.create_trade_route(
        "Mountain Road",
        "character",
        "nguyen",
        "character",
        "linh",
        transport_years=2,
    )
    shipment = simulation.dispatch_shipment(route.id, "nguyen", {"herb": 6})
    sender_after_dispatch = dict(simulation.characters["nguyen"].inventory)
    simulation.run_years(2)
    print(
        json.dumps(
            {
                "route": route.name,
                "shipment_status": shipment.status,
                "shipment_progress": shipment.progress,
                "sender_after_dispatch": sender_after_dispatch,
                "sender_inventory": simulation.characters["nguyen"].inventory,
                "recipient_inventory": simulation.characters["linh"].inventory,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

import json

from thien_dao import Character
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    ly = simulation.characters["ly"]
    ly.bloodline = {"thien_phu": 100}
    child = Character(
        id="ly_child",
        name="Ly Thanh Ha",
        role="disciple",
        affiliation="clan",
        clan_id="clan_ly",
        age=35,
    )
    grandchild = Character(
        id="ly_grandchild",
        name="Ly Tieu Ha",
        role="disciple",
        affiliation="clan",
        clan_id="clan_ly",
        age=10,
    )
    simulation.characters[child.id] = child
    simulation.characters[grandchild.id] = grandchild
    simulation.record_parent_child("clan_ly", "ly", child.id)
    simulation.record_parent_child("clan_ly", child.id, grandchild.id)
    simulation.designate_clan_heir("clan_ly", child.id)
    succession = simulation.succeed_clan("clan_ly")
    clan = simulation.clans["clan_ly"]
    clan.treasury = 300
    clan.inventory = {"herb": 12}
    simulation.set_family_law("clan_ly", "inheritance", "equal")
    estate = simulation.distribute_clan_estate("clan_ly")
    print(
        json.dumps(
            {
                "tree": simulation.family_tree("clan_ly"),
                "bloodline_scores": {
                    character_id: simulation.bloodline_score(character_id)
                    for character_id in ("ly", child.id, grandchild.id)
                },
                "succession": succession,
                "estate": estate,
                "remaining_clan_assets": {
                    "treasury": clan.treasury,
                    "inventory": clan.inventory,
                },
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

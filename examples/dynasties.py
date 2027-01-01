import json

from thien_dao import Character
from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    simulation.transact_clan(
        "clan_ly", 250, "Gia sản Thanh Hà Lý thị", actor_id="ly"
    )
    marriage = simulation.marry_clans(
        "clan_ly", "ly", "clan_tran", "tran"
    )
    simulation.respond_marriage(marriage.id, "ly", "accept")
    simulation.respond_marriage(marriage.id, "tran", "accept")
    heir = Character(
        id="ly_heir",
        name="Ly Thanh Hà",
        role="disciple",
        affiliation="clan",
        clan_id="clan_ly",
        loyalty={"sect": 50, "master": 50, "clan": 90, "tan_tu": 0},
        legitimacy={"huyet_thong": 100},
    )
    simulation.characters[heir.id] = heir
    simulation.designate_clan_heir("clan_ly", heir.id)
    succession = simulation.succeed_clan("clan_ly")
    lifecycle = simulation.update_clans()
    print(
        json.dumps(
            {
                "clan_leader": simulation.clans["clan_ly"].leader_id,
                "clan_treasury": simulation.clans["clan_ly"].treasury,
                "marriage": marriage.id,
                "succession": succession,
                "lifecycle": lifecycle["clan_ly"],
                "ledger": simulation.clans["clan_ly"].ledger,
                "recent_history": simulation.sect.history[-4:],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

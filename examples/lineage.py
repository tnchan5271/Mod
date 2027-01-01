import json

from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    simulation.register_disciple("ly", "disciple_000")
    simulation.register_disciple("ly", "disciple_003")
    ly = simulation.characters["ly"]
    ly.grievance = 40
    ly.ambition = 0
    simulation.update_politics()
    disciple = simulation.characters["disciple_000"]
    disciple.legitimacy = {
        "di_chieu": 50,
        "huyet_thong": 50,
        "su_thua": 50,
        "canh_gioi": 50,
        "cong_lao": 50,
        "truong_lao": 50,
        "tin_vat": 50,
        "chu_ha": 50,
    }
    print(
        json.dumps(
            {
                "lineage_members": simulation.lineage_members("ly"),
                "lineage_influence": simulation.lineage_influence(
                    "ly", "sect_leadership"
                ),
                "ly_faction": ly.faction_id,
                "disciple_legitimacy": simulation.legitimacy_score("disciple_000"),
                "last_events": simulation.sect.history[-4:],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

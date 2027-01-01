import json

from vertical_slice import build_simulation


def main() -> None:
    simulation = build_simulation()
    heir = simulation.characters["ly"]
    heir.legitimacy = {
        "di_chieu": 80,
        "huyet_thong": 80,
        "su_thua": 80,
        "canh_gioi": 80,
        "cong_lao": 80,
        "truong_lao": 80,
        "tin_vat": 80,
        "chu_ha": 80,
    }
    simulation.assign_inheritance(
        {"chinh_quyen": "ly", "dao_thong": "tran", "tai_san": "vuong"}
    )
    result = simulation.succeed("ly")
    print(
        json.dumps(
            {
                "master": simulation.sect.master_id,
                "inheritance": simulation.sect.inheritance,
                "succession": result,
                "history_events": len(simulation.sect.history),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

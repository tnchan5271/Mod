import json

from thien_dao import Branch, Character, Clan, Contract, Memory, Sect, Simulation


def build_simulation() -> Simulation:
    sect = Sect(
        id="thien_dao",
        name="Thien Dao Thanh Tong",
        master_id="player",
        treasury=1000,
        policies={"resource_policy": "council", "succession_law": "appointed"},
    )
    simulation = Simulation(sect, seed=7)
    characters = [
        Character(
            id="player",
            name="Thien Dao Chan Quan",
            role="master",
            cultivation=900,
            administration=80,
            combat=700,
            ambition=40,
            power={
                "cultivation": 95,
                "office": 70,
                "wealth": 60,
                "military": 65,
                "relationships": 60,
                "doctrine": 85,
            },
            loyalty={"sect": 100, "master": 100, "clan": 50},
        ),
        Character(
            id="ly",
            name="Ly Thanh Van",
            role="elder",
            cultivation=320,
            administration=95,
            crafting=60,
            ambition=90,
            traits=["tham_quyen", "ho_doan"],
            power={
                "cultivation": 32,
                "office": 80,
                "wealth": 45,
                "military": 10,
                "relationships": 55,
                "doctrine": 40,
            },
            loyalty={"sect": 60, "master": 46, "clan": 95},
            satisfaction=38,
            clan_id="clan_ly",
            branch_id="branch_cloud",
            master_id="player",
            memories=[
                Memory(12, "denied_successor", "Bi loai khoi danh sach ke nhiem", 8),
                Memory(30, "punishment", "Con trai bi xu phat theo mon quy", 5),
            ],
        ),
        Character(
            id="tran",
            name="Tran Vo Cuc",
            role="elder",
            cultivation=500,
            combat=95,
            ambition=65,
            traits=["trung_nghia", "hieu_chien"],
            power={
                "cultivation": 50,
                "office": 55,
                "wealth": 20,
                "military": 90,
                "relationships": 35,
                "doctrine": 30,
            },
            loyalty={"sect": 85, "master": 80, "clan": 70},
            clan_id="clan_tran",
            branch_id="branch_war",
            master_id="player",
        ),
        Character(
            id="vuong",
            name="Vuong Thanh Lien",
            role="elder",
            cultivation=280,
            administration=70,
            crafting=95,
            ambition=55,
            traits=["tham_tai", "trong_tinh"],
            power={
                "cultivation": 28,
                "office": 45,
                "wealth": 75,
                "military": 5,
                "relationships": 40,
                "doctrine": 25,
            },
            loyalty={"sect": 75, "master": 65, "clan": 90},
            clan_id="clan_vuong",
            branch_id="branch_alchemy",
            master_id="player",
        ),
        Character(
            id="zhao",
            name="Zhao Ming",
            role="elder",
            cultivation=400,
            administration=60,
            combat=70,
            ambition=50,
            power={
                "cultivation": 40,
                "office": 50,
                "wealth": 30,
                "military": 60,
                "relationships": 45,
                "doctrine": 35,
            },
            loyalty={"sect": 80, "master": 75, "clan": 60},
            master_id="player",
        ),
        Character(
            id="qian",
            name="Qian Shu",
            role="elder",
            cultivation=250,
            administration=85,
            crafting=70,
            ambition=45,
            power={
                "cultivation": 25,
                "office": 65,
                "wealth": 50,
                "military": 10,
                "relationships": 50,
                "doctrine": 30,
            },
            loyalty={"sect": 78, "master": 70, "clan": 65},
            master_id="player",
        ),
    ]
    for character in characters:
        simulation.characters[character.id] = character
    simulation.branches = {
        "branch_cloud": Branch(
            id="branch_cloud",
            name="Thanh Van Phan Da",
            leader_id="ly",
            inventory={"herb": 80, "pill": 0},
            treasury=200,
        ),
        "branch_war": Branch(
            id="branch_war",
            name="Chien Phan Da",
            leader_id="tran",
            inventory={"herb": 40, "pill": 10},
            treasury=150,
        ),
        "branch_alchemy": Branch(
            id="branch_alchemy",
            name="Luyen Dan Phan Da",
            leader_id="vuong",
            inventory={"herb": 120, "pill": 0},
            treasury=180,
        ),
    }
    simulation.clans = {
        "clan_ly": Clan("clan_ly", "Thanh Ha Ly thi", "ly"),
        "clan_tran": Clan("clan_tran", "Tran gia", "tran"),
        "clan_vuong": Clan("clan_vuong", "Vuong gia", "vuong"),
    }
    simulation.contracts = {
        "branch_cloud": Contract(
            branch_id="branch_cloud",
            tribute_rate=0.35,
            military_obligation=20,
            production_obligation=3,
            autonomy=0.25,
        ),
        "branch_war": Contract(
            branch_id="branch_war",
            tribute_rate=0.15,
            military_obligation=60,
            production_obligation=2,
            autonomy=0.6,
        ),
        "branch_alchemy": Contract(
            branch_id="branch_alchemy",
            tribute_rate=0.2,
            military_obligation=0,
            production_obligation=4,
            autonomy=0.5,
        ),
    }
    for index in range(120):
        character_id = f"disciple_{index:03d}"
        simulation.characters[character_id] = Character(
            id=character_id,
            name=f"De tu {index:03d}",
            role="disciple",
            age=12 + index % 10,
            cultivation=50 + index % 100,
            administration=30,
            crafting=30,
            ambition=20 + index % 40,
            power={"relationships": 2},
            loyalty={"sect": 70, "master": 60, "clan": 50},
            master_id=["ly", "tran", "vuong"][index % 3],
        )
    return simulation


if __name__ == "__main__":
    simulation = build_simulation()
    contract_result = simulation.renegotiate_contract(
        "branch_cloud", {"tribute_rate": 0.3, "autonomy": 0.35}
    )
    simulation.set_policy("tribute_rate_cap", 0.3)
    simulation.set_policy("production_reserve", 2)
    simulation.seclude("player", 50)
    simulation.run_years(50)
    influence = simulation.influence("sect_leadership")
    print(
        json.dumps(
            {
                "year": simulation.year,
                "npc_count": len(simulation.characters),
                "treasury": simulation.sect.treasury,
                "policies": simulation.sect.policies,
                "contract_result": contract_result,
                "master_influence_after_return": influence.get("player"),
                "regent_after_return": simulation.sect.regent_id,
                "history_events": len(simulation.sect.history),
                "ledger_entries": len(simulation.sect.ledger),
                "last_events": simulation.sect.history[-5:],
            },
            ensure_ascii=False,
            indent=2,
        )
    )

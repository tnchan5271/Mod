from __future__ import annotations

from dataclasses import asdict
from typing import TYPE_CHECKING, Any

from ..l1_social.models import Character

if TYPE_CHECKING:
    from ..simulation import Simulation


def _character(simulation: Simulation, character_id: str) -> Character:
    character = simulation.characters.get(character_id)
    if character is None:
        raise KeyError(character_id)
    return character


def _status(simulation: Simulation, character: Character) -> str:
    if not character.alive:
        return "dead"
    if not character.is_active(simulation.year):
        return "secluded"
    return "active"


def personal_view(simulation: Simulation, character_id: str) -> dict[str, Any]:
    character = _character(simulation, character_id)
    party = None
    if character.party_id is not None:
        party = simulation.parties.get(character.party_id)
    return {
        "view": "personal",
        "year": simulation.year,
        "character": {
            "id": character.id,
            "name": character.name,
            "role": character.role,
            "affiliation": character.affiliation,
            "status": _status(simulation, character),
            "age": character.age,
            "cultivation": character.cultivation,
            "power": dict(character.power),
            "inventory": dict(character.inventory),
            "titles": list(character.titles),
            "reputation": {
                scope: dict(values)
                for scope, values in character.reputation.items()
            },
        },
        "social_roles": [
            asdict(role) for role in character.social_roles if role.active
        ],
        "contracts": [
            asdict(contract)
            for contract in simulation.personal_contracts.values()
            if character_id in {contract.client_id, contract.patron_id}
        ],
        "party": asdict(party) if party is not None else None,
        "goals": [asdict(goal) for goal in character.goals],
        "memories": [asdict(memory) for memory in character.memories],
    }


def organization_view(
    simulation: Simulation, organization_type: str, organization_id: str
) -> dict[str, Any]:
    if organization_type == "sect":
        if organization_id != simulation.sect.id:
            raise KeyError(organization_id)
        organization = simulation.sect
        members = sorted(
            character.id
            for character in simulation.characters.values()
            if character.affiliation == "sect"
        )
        related = {
            "branches": {
                branch_id: asdict(branch)
                for branch_id, branch in simulation.branches.items()
            },
            "elder_seats": [
                asdict(seat) for seat in simulation.elder_seats.values()
            ],
        }
    elif organization_type == "clan":
        clan = simulation.clans.get(organization_id)
        if clan is None:
            raise KeyError(organization_id)
        organization = clan
        members = sorted(
            character.id
            for character in simulation.characters.values()
            if character.clan_id == organization_id
        )
        related = {
            "marriages": [
                asdict(marriage)
                for marriage in simulation.marriages.values()
                if organization_id in {marriage.clan_id, marriage.spouse_clan_id}
            ],
            "family_links": [
                asdict(link)
                for link in simulation.family_links.values()
                if link.clan_id == organization_id
            ],
        }
    elif organization_type == "branch":
        branch = simulation.branches.get(organization_id)
        if branch is None:
            raise KeyError(organization_id)
        organization = branch
        members = sorted(
            character.id
            for character in simulation.characters.values()
            if character.branch_id == organization_id
        )
        related = {
            "contract": (
                asdict(simulation.contracts[organization_id])
                if organization_id in simulation.contracts
                else None
            ),
            "territories": [
                asdict(territory)
                for territory in simulation.territories.values()
                if territory.branch_id == organization_id
            ],
        }
    else:
        raise ValueError(f"Unknown organization type: {organization_type}")
    return {
        "view": "organization",
        "year": simulation.year,
        "organization_type": organization_type,
        "organization": asdict(organization),
        "members": members,
        "related": related,
    }


def world_view(
    simulation: Simulation, character_id: str | None = None
) -> dict[str, Any]:
    if character_id is not None:
        _character(simulation, character_id)
    events = simulation.world_feed(character_id)
    if character_id is None:
        events = [event for event in events if event.get("public")]
    return {
        "view": "world",
        "year": simulation.year,
        "sect": {
            "id": simulation.sect.id,
            "name": simulation.sect.name,
            "stage": simulation.sect.stage,
            "vitality": simulation.sect.vitality,
            "stability": simulation.sect.stability,
            "treasury": simulation.sect.treasury,
        },
        "factions": [
            {
                "id": faction.id,
                "name": faction.name,
                "attitude": faction.attitude,
                "allied": faction.allied,
                "military": faction.military,
            }
            for faction in simulation.factions.values()
        ],
        "active_wars": [
            {
                "id": war.id,
                "attacker_id": war.attacker_id,
                "defender_id": war.defender_id,
                "status": war.status,
                "rounds": war.rounds,
                "objective": war.objective,
            }
            for war in simulation.wars.values()
            if war.status == "active"
        ],
        "events": events,
    }

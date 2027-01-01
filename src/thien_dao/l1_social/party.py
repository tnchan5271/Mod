from __future__ import annotations

from typing import Any

from .models import Party, PartyInvitation, PartyTask


class PartyMixin:
    def _party_id_ceiling(self) -> int:
        references = list(self.parties)
        references.extend(
            invitation.party_id for invitation in self.party_invitations.values()
        )
        references.extend(task.party_id for task in self.party_tasks.values())
        references.extend(
            character.party_id
            for character in self.characters.values()
            if character.party_id is not None
        )
        numbers = []
        for reference in references:
            if not isinstance(reference, str) or not reference.startswith("party_"):
                continue
            suffix = reference.rsplit("_", 1)[-1]
            if suffix.isdigit():
                numbers.append(int(suffix))
        return max(numbers, default=-1) + 1

    def create_party(self, leader_id: str, name: str) -> Party:
        leader = self._get_active_character(leader_id)
        if not isinstance(name, str) or not name:
            raise ValueError("Party name cannot be empty")
        if leader.party_id is not None:
            raise ValueError("Leader is already in a party")
        self.party_sequence = max(self.party_sequence, self._party_id_ceiling())
        party_id = f"party_{self.party_sequence}"
        self.party_sequence += 1
        party = Party(
            id=party_id,
            name=name,
            leader_id=leader_id,
            member_ids=[leader_id],
            created_year=self.year,
        )
        self.parties[party.id] = party
        leader.party_id = party.id
        self.record_history(
            "party_created", leader_id, f"{leader.name} created {name}"
        )
        return party

    def invite_to_party(self, party_id: str, character_id: str) -> PartyInvitation:
        party = self.parties.get(party_id)
        if party is None:
            raise KeyError(party_id)
        invitee = self._get_active_character(character_id)
        if invitee.party_id is not None:
            raise ValueError("Character is already in a party")
        if character_id in party.member_ids:
            raise ValueError("Character is already a party member")
        if any(
            invitation.party_id == party_id
            and invitation.invitee_id == character_id
            and invitation.status == "pending"
            for invitation in self.party_invitations.values()
        ):
            raise ValueError("Invitation is already pending")
        invitation = PartyInvitation(
            id=f"party_invitation_{len(self.party_invitations)}",
            party_id=party_id,
            invitee_id=character_id,
            year=self.year,
        )
        self.party_invitations[invitation.id] = invitation
        self.record_history(
            "party_invitation_sent",
            party.leader_id,
            f"{party.name} invited {invitee.name}",
        )
        return invitation

    def respond_party_invitation(
        self, invitation_id: str, character_id: str, decision: str
    ) -> dict[str, Any]:
        invitation = self.party_invitations.get(invitation_id)
        if invitation is None:
            raise KeyError(invitation_id)
        if character_id != invitation.invitee_id:
            raise ValueError("Only the invitee can respond")
        if invitation.status != "pending":
            raise ValueError("Invitation is not pending")
        if decision not in {"accept", "decline"}:
            raise ValueError("Decision must be accept or decline")
        invitee = self._get_active_character(character_id)
        party = self.parties.get(invitation.party_id)
        if party is None:
            raise KeyError(invitation.party_id)
        if decision == "accept":
            if invitee.party_id is not None:
                raise ValueError("Character is already in a party")
            party.member_ids.append(character_id)
            invitee.party_id = party.id
            invitation.status = "accepted"
        else:
            invitation.status = "declined"
        self.record_history(
            f"party_invitation_{invitation.status}",
            character_id,
            f"{invitee.name} {decision} party invitation",
        )
        return {"status": invitation.status, "party_id": party.id}

    def leave_party(self, party_id: str, character_id: str) -> dict[str, Any]:
        party = self.parties.get(party_id)
        if party is None:
            raise KeyError(party_id)
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        if character.party_id != party_id:
            raise ValueError("Character is not a member of this party")
        party.member_ids = [
            member_id for member_id in party.member_ids if member_id != character_id
        ]
        character.party_id = None
        for task in self.party_tasks.values():
            if task.party_id != party_id:
                continue
            task.accepted_by = [
                member_id
                for member_id in task.accepted_by
                if member_id != character_id
            ]
            task.declined_by = [
                member_id
                for member_id in task.declined_by
                if member_id != character_id
            ]
        if party.leader_id == character_id:
            if party.member_ids:
                party.leader_id = sorted(party.member_ids)[0]
                self.record_history(
                    "party_leader_changed",
                    party.leader_id,
                    f"{party.name} changed leader to {party.leader_id}",
                )
            else:
                for invitation in self.party_invitations.values():
                    if (
                        invitation.party_id == party_id
                        and invitation.status == "pending"
                    ):
                        invitation.status = "cancelled"
                for task in self.party_tasks.values():
                    if task.party_id == party_id and task.status in {"open", "active"}:
                        task.status = "cancelled"
                self.parties.pop(party_id)
                self.record_history(
                    "party_disbanded", character_id, f"{party.name} was disbanded"
                )
                return {
                    "party_id": party_id,
                    "disbanded": True,
                    "leader_id": None,
                }
        self.record_history(
            "party_left", character_id, f"{character.name} left {party.name}"
        )
        return {
            "party_id": party_id,
            "disbanded": False,
            "leader_id": party.leader_id,
        }

    def party_members(self, party_id: str) -> list[str]:
        if party_id not in self.parties:
            raise KeyError(party_id)
        return sorted(
            character.id
            for character in self.characters.values()
            if character.party_id == party_id and character.alive
        )

    def create_party_task(
        self, party_id: str, kind: str, target: str, required: int = 100
    ) -> PartyTask:
        party = self.parties.get(party_id)
        if party is None:
            raise KeyError(party_id)
        if not isinstance(kind, str) or not kind:
            raise ValueError("Party task kind cannot be empty")
        if not isinstance(target, str) or not target:
            raise ValueError("Party task target cannot be empty")
        if not isinstance(required, int) or isinstance(required, bool) or required <= 0:
            raise ValueError("Party task required progress must be positive")
        task = PartyTask(
            id=f"party_task_{len(self.party_tasks)}",
            party_id=party_id,
            kind=kind,
            target=target,
            required=required,
        )
        self.party_tasks[task.id] = task
        self.record_history(
            "party_task_created",
            party.leader_id,
            f"{party.name} created {kind} task",
        )
        return task

    def respond_party_task(
        self, task_id: str, character_id: str, decision: str
    ) -> dict[str, Any]:
        task = self.party_tasks.get(task_id)
        if task is None:
            raise KeyError(task_id)
        party = self.parties.get(task.party_id)
        if party is None:
            raise KeyError(task.party_id)
        character = self._get_active_character(character_id)
        if character.party_id != task.party_id:
            raise ValueError("Only party members can respond to this task")
        if task.status not in {"open", "active"}:
            raise ValueError("Party task is not pending")
        if decision not in {"accept", "decline"}:
            raise ValueError("Decision must be accept or decline")
        if decision == "accept":
            if character_id not in task.accepted_by:
                task.accepted_by.append(character_id)
            task.declined_by = [
                member_id
                for member_id in task.declined_by
                if member_id != character_id
            ]
            if task.status == "open":
                task.status = "active"
        else:
            if character_id not in task.declined_by:
                task.declined_by.append(character_id)
            task.accepted_by = [
                member_id
                for member_id in task.accepted_by
                if member_id != character_id
            ]
            if not task.accepted_by and all(
                member_id in task.declined_by for member_id in party.member_ids
            ):
                task.status = "declined"
        self.record_history(
            "party_task_accepted" if decision == "accept" else "party_task_declined",
            character_id,
            f"{character.name} {decision} {task.kind} task",
        )
        return {
            "status": task.status,
            "accepted_by": list(task.accepted_by),
            "declined_by": list(task.declined_by),
        }

    def update_party_tasks(self) -> None:
        for task in list(self.party_tasks.values()):
            if task.status not in {"open", "active"}:
                continue
            party = self.parties.get(task.party_id)
            if party is None:
                task.status = "cancelled"
                continue
            if task.status == "active" and not task.accepted_by:
                task.status = "open"
            if task.status != "active":
                continue
            members = [
                self.characters[member_id]
                for member_id in task.accepted_by
                if member_id in self.characters
                and self.characters[member_id].party_id == task.party_id
                and self.characters[member_id].is_active(self.year)
            ]
            if not members:
                task.status = "open"
                continue
            gain = sum(
                max(
                    1,
                    member.combat // 20
                    + member.crafting // 20
                    + member.administration // 20,
                )
                for member in members
            )
            task.progress = min(task.required, task.progress + gain)
            if task.progress >= task.required:
                task.status = "completed"
                self.record_history(
                    "party_task_completed",
                    party.leader_id,
                    f"{party.name} completed {task.kind}",
                )
                self.record_world_event(
                    "party_task_completed",
                    f"{party.name} completed {task.kind}",
                    actor_ids=list(task.accepted_by),
                    public=False,
                )

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from ..kernel.constants import HISTORY_LIMIT, WORLD_EVENT_LIMIT
from .models import WorldEvent


class ChronicleMixin:
    def record_history(self, kind: str, actor_id: str, summary: str) -> None:
        self.sect.history.append(
            {
                "year": self.year,
                "kind": kind,
                "actor_id": actor_id,
                "summary": summary,
            }
        )
        if len(self.sect.history) > HISTORY_LIMIT:
            del self.sect.history[:-HISTORY_LIMIT]

    def _world_event_id_ceiling(self) -> int:
        numbers = []
        for reference in self.world_events:
            if not isinstance(reference, str) or not reference.startswith("world_event_"):
                continue
            suffix = reference.rsplit("_", 1)[-1]
            if suffix.isdigit():
                numbers.append(int(suffix))
        return max(numbers, default=-1) + 1

    def record_world_event(
        self,
        kind: str,
        summary: str,
        actor_ids: list[str] | None = None,
        public: bool = True,
    ) -> WorldEvent:
        if not isinstance(kind, str) or not kind:
            raise ValueError("World event kind cannot be empty")
        if not isinstance(summary, str) or not summary:
            raise ValueError("World event summary cannot be empty")
        self.world_event_sequence = max(
            self.world_event_sequence, self._world_event_id_ceiling()
        )
        event = WorldEvent(
            id=f"world_event_{self.world_event_sequence}",
            year=self.year,
            kind=kind,
            summary=summary,
            actor_ids=list(actor_ids or []),
            public=public,
        )
        self.world_event_sequence += 1
        self.world_events[event.id] = event
        while len(self.world_events) > WORLD_EVENT_LIMIT:
            del self.world_events[next(iter(self.world_events))]
        return event

    def world_feed(self, character_id: str | None = None) -> list[dict[str, Any]]:
        if character_id is None:
            return [asdict(event) for event in self.world_events.values()]
        character = self.characters.get(character_id)
        if character is None:
            raise KeyError(character_id)
        organizations = self._character_scopes(character)
        organizations.discard("world")
        visible = []
        for event in self.world_events.values():
            if (
                event.public
                or character_id in event.actor_ids
                or any(actor in organizations for actor in event.actor_ids)
            ):
                visible.append(asdict(event))
        return visible

    def update_world_events(self) -> None:
        if self.year % 10 != 0:
            return
        active_wars = sum(
            1 for war in self.wars.values() if war.status == "active"
        )
        self.record_world_event(
            "world_pulse",
            f"Năm {self.year}: {self.sect.name} ở giai đoạn {self.sect.stage}; "
            f"{active_wars} chiến tranh đang diễn ra.",
            actor_ids=[self.sect.master_id],
            public=True,
        )

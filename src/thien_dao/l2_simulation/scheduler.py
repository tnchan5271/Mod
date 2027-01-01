from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..kernel.constants import TIME_SKIP_THRESHOLD, WORLD_EVENT_LIMIT
from ..kernel.math import clamp as _clamp

if TYPE_CHECKING:
    from ..simulation import Simulation


class SchedulerMixin:
    def update_lifecycle(self) -> dict[str, Any]:
        active = [
            character
            for character in self.characters.values()
            if character.is_active(self.year)
            and character.affiliation != "tan_tu"
        ]
        average_grievance = (
            sum(character.grievance for character in active) / len(active)
            if active
            else 100
        )
        territories = list(self.territories.values())
        average_fertility = (
            sum(territory.fertility for territory in territories) / len(territories)
            if territories
            else 70
        )
        active_wars = sum(
            1 for war in self.wars.values() if war.status == "active"
        )
        if (
            self.sect.treasury >= 500
            and average_fertility >= 50
            and average_grievance < 50
        ):
            vitality_delta = 2
        elif (
            self.sect.treasury < 100
            or average_fertility < 30
            or average_grievance >= 70
        ):
            vitality_delta = -3
        else:
            vitality_delta = 1 if average_grievance < 60 else 0
        if average_grievance >= 70 or active_wars > 0:
            stability_delta = -5
        elif average_grievance < 40 and active_wars == 0:
            stability_delta = 2
        else:
            stability_delta = 0
        self.sect.vitality = _clamp(self.sect.vitality + vitality_delta)
        self.sect.stability = _clamp(self.sect.stability + stability_delta)
        previous_stage = self.sect.stage
        if self.sect.vitality <= 0 or self.sect.stability <= 0:
            new_stage = "collapsed"
        elif self.sect.vitality < 30 or self.sect.stability < 30:
            new_stage = "declining"
        elif self.sect.vitality >= 80 and self.sect.stability >= 80:
            new_stage = "prosperous"
        elif (
            previous_stage in {"collapsed", "declining", "revived"}
            and self.sect.vitality >= 50
            and self.sect.stability >= 50
        ):
            new_stage = "revived"
        elif self.sect.vitality >= 50 and self.sect.stability >= 50:
            new_stage = "rising"
        else:
            new_stage = previous_stage
        if new_stage != previous_stage:
            self.sect.stage = new_stage
            self.record_history(
                "lifecycle_changed",
                self.sect.master_id,
                f"{previous_stage} -> {new_stage}",
            )
            self.record_world_event(
                "lifecycle_changed",
                f"{self.sect.name}: {previous_stage} -> {new_stage}",
                actor_ids=[self.sect.master_id],
                public=True,
            )
        return {
            "stage": self.sect.stage,
            "vitality": self.sect.vitality,
            "stability": self.sect.stability,
            "average_grievance": round(average_grievance, 1),
            "average_fertility": round(average_fertility, 1),
            "active_wars": active_wars,
        }

    def advance_year(self) -> None:
        self.year += 1
        for character in list(self.characters.values()):
            if not character.alive:
                continue
            character.age += 1
            if (
                character.secluded_until is not None
                and self.year >= character.secluded_until
            ):
                self.exit_seclusion(character.id)
        self.update_social_roles()
        self.update_elder_seats()
        self.update_territories()
        self.produce()
        self.update_production()
        self.update_shipments()
        self.update_war_logistics()
        self.update_armies()
        self.update_vassals()
        self.collect_tribute()
        self.update_goals()
        self.update_orders()
        self.update_party_tasks()
        self.update_politics()
        self.update_lifecycle()
        self.update_clans()
        self.update_reputation()
        self.update_world_events()

    def _has_no_annual_activity(self) -> bool:
        collections = (
            self.characters,
            self.branches,
            self.clans,
            self.territories,
            self.wars,
            self.orders,
            self.production_batches,
            self.shipments,
            self.armies,
            self.vassal_contracts,
            self.party_tasks,
            self.elder_seats,
            self.personal_contracts,
        )
        return not any(collections) and not any(
            change.status == "pending"
            for change in self.reputation_changes.values()
        )

    def _quiet_stable(self) -> bool:
        return (
            self._has_no_annual_activity()
            and self.sect.vitality == 0
            and self.sect.stability == 0
            and self.sect.stage == "collapsed"
        )

    def _fast_forward_stable_years(self, years: int) -> None:
        start_year = self.year
        end_year = start_year + years
        first_pulse = start_year + (10 - start_year % 10) % 10
        if first_pulse <= start_year:
            first_pulse += 10
        if first_pulse > end_year:
            self.year = end_year
            return
        pulse_count = (end_year - first_pulse) // 10 + 1
        if pulse_count > WORLD_EVENT_LIMIT:
            skipped = pulse_count - WORLD_EVENT_LIMIT
            next_id = max(
                self.world_event_sequence, self._world_event_id_ceiling()
            )
            self.world_event_sequence = next_id + skipped
            first_pulse += skipped * 10
            pulse_count = WORLD_EVENT_LIMIT
        try:
            for index in range(pulse_count):
                self.year = first_pulse + index * 10
                self.update_world_events()
        finally:
            self.year = end_year

    def run_years(self, years: int) -> Simulation:
        if (
            not isinstance(years, int)
            or isinstance(years, bool)
            or years < 0
        ):
            raise ValueError("Years must be a non-negative integer")
        if years >= TIME_SKIP_THRESHOLD and self._has_no_annual_activity():
            remaining = years
            while remaining > 0 and not self._quiet_stable():
                self.advance_year()
                remaining -= 1
            if remaining > 0:
                self._fast_forward_stable_years(remaining)
            return self
        for _ in range(years):
            self.advance_year()
        return self

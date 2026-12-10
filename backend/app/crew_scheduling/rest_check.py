"""The single shared rest check (NFRRel-02, NFRReus-09; brief section 7).

Simplified from 14 CFR 117.25(e) for pilots and 14 CFR 121.467 for flight attendants.
"""

from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import Row
from sqlalchemy.orm import Session

from app.crew_scheduling import repository

MINIMUM_REST = timedelta(hours=10)


@dataclass(frozen=True)
class RestCheckResult:
    passed: bool
    reason: str


def _format(duration: timedelta) -> str:
    hours, minutes = divmod(int(duration.total_seconds()) // 60, 60)
    return f"{hours}h {minutes}m" if minutes else f"{hours}h"


def check_rest(session: Session, crew_id: str, new_segment: Row) -> RestCheckResult:
    """Check the crew member's rest before and after the new segment.

    Every path that saves an assignment must call this first. Each segment is its
    own duty, from departure to arrival. Only active assignments count.
    """
    duties = repository.get_active_duties(session, crew_id)

    for duty in duties:
        if duty.segment_id == new_segment.segment_id:
            return RestCheckResult(False, f"Already assigned to {duty.flight_number}")
        if (
            duty.departure_time < new_segment.arrival_time
            and duty.arrival_time > new_segment.departure_time
        ):
            return RestCheckResult(False, f"Overlaps with existing duty ({duty.flight_number})")

    earlier = [duty for duty in duties if duty.arrival_time <= new_segment.departure_time]
    later = [duty for duty in duties if duty.departure_time >= new_segment.arrival_time]

    if not earlier:
        return RestCheckResult(
            False, "No recorded duty before this flight, so rest cannot be verified"
        )

    minimum = _format(MINIMUM_REST)
    previous = max(earlier, key=lambda duty: duty.arrival_time)
    rest_before = new_segment.departure_time - previous.arrival_time
    if rest_before < MINIMUM_REST:
        return RestCheckResult(
            False,
            f"Only {_format(rest_before)} rest since previous duty"
            f" ({previous.flight_number}); minimum is {minimum}",
        )

    if later:
        following = min(later, key=lambda duty: duty.departure_time)
        rest_after = following.departure_time - new_segment.arrival_time
        if rest_after < MINIMUM_REST:
            return RestCheckResult(
                False,
                f"Only {_format(rest_after)} rest before next duty"
                f" ({following.flight_number}); minimum is {minimum}",
            )

    return RestCheckResult(
        True, f"{_format(rest_before)} rest since previous duty ({previous.flight_number})"
    )

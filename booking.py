from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta

ACTIVE = "confirmed"
CANCELLED = "cancelled"
MAX_DAYS_AHEAD = 28
SLOT_MINUTES = 15
MAX_TEXT_LENGTH = 200

_TAG_PATTERN = re.compile(r"<[^>]*>")
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_WHITESPACE = re.compile(r"\s+")


@dataclass(frozen=True)
class Instrument:
    instrument_id: str
    name: str
    category: str
    location: str
    max_booking_hours: float
    active: bool = True


@dataclass
class Booking:
    booking_id: str
    instrument_id: str
    user: str
    start: datetime
    end: datetime
    purpose: str
    status: str = ACTIVE

    @property
    def duration_hours(self) -> float:
        return (self.end - self.start).total_seconds() / 3600

    @property
    def is_active(self) -> bool:
        return self.status == ACTIVE

    def overlaps(self, other: Booking) -> bool:
        if self.instrument_id != other.instrument_id:
            return False
        return self.start < other.end and other.start < self.end

    def to_dict(self) -> dict[str, str]:
        data = asdict(self)
        data["start"] = self.start.isoformat()
        data["end"] = self.end.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, str]) -> Booking:
        return cls(
            booking_id=data["booking_id"],
            instrument_id=data["instrument_id"],
            user=data["user"],
            start=datetime.fromisoformat(data["start"]),
            end=datetime.fromisoformat(data["end"]),
            purpose=data["purpose"],
            status=data.get("status", ACTIVE),
        )


def _on_slot_boundary(moment: datetime) -> bool:
    return moment.minute % SLOT_MINUTES == 0 and moment.second == 0


def validate_booking(booking: Booking, instrument: Instrument, now: datetime) -> list[str]:
    errors: list[str] = []

    if not booking.user.strip():
        errors.append("Please enter your name.")
    if not booking.purpose.strip():
        errors.append("Please describe the purpose of the booking.")
    if not instrument.active:
        errors.append(f"{instrument.name} is not available for booking.")
    if booking.end <= booking.start:
        errors.append("End time must be after start time.")
    if booking.start < now:
        errors.append("Bookings cannot start in the past.")
    if booking.start > now + timedelta(days=MAX_DAYS_AHEAD):
        errors.append(f"Bookings can be made at most {MAX_DAYS_AHEAD} days ahead.")
    if booking.duration_hours > instrument.max_booking_hours:
        errors.append(
            f"{instrument.name} can be booked for at most {instrument.max_booking_hours:g} hours."
        )
    if not (_on_slot_boundary(booking.start) and _on_slot_boundary(booking.end)):
        errors.append(f"Times must be on {SLOT_MINUTES}-minute boundaries.")

    return errors


def find_clashes(new: Booking, existing: Iterable[Booking]) -> list[Booking]:
    return [
        other
        for other in existing
        if other.is_active and other.booking_id != new.booking_id and new.overlaps(other)
    ]


def clean_text(value: str, max_length: int = MAX_TEXT_LENGTH) -> str:
    value = _TAG_PATTERN.sub("", value)
    value = _CONTROL_CHARS.sub("", value)
    value = _WHITESPACE.sub(" ", value).strip()
    return value[:max_length]

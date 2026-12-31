from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime

ACTIVE = "confirmed"
CANCELLED = "cancelled"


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

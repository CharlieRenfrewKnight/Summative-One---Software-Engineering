from __future__ import annotations

import csv
import re
import uuid
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Protocol

ACTIVE = "confirmed"
CANCELLED = "cancelled"
MAX_DAYS_AHEAD = 28
SLOT_MINUTES = 15
MAX_TEXT_LENGTH = 200
BOOKING_FIELDS = ["booking_id", "instrument_id", "user", "start", "end", "purpose", "status"]
DAY_START = time(8, 0)
DAY_END = time(18, 0)

_TAG_PATTERN = re.compile(r"<[^>]*>")
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
_WHITESPACE = re.compile(r"\s+")

Interval = tuple[datetime, datetime]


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


class BookingRepository(Protocol):
    def all(self) -> list[Booking]: ...
    def get(self, booking_id: str) -> Booking | None: ...
    def add(self, booking: Booking) -> None: ...
    def update(self, booking: Booking) -> None: ...


class InMemoryBookingRepository:
    def __init__(self) -> None:
        self._bookings: dict[str, Booking] = {}

    def all(self) -> list[Booking]:
        return list(self._bookings.values())

    def get(self, booking_id: str) -> Booking | None:
        return self._bookings.get(booking_id)

    def add(self, booking: Booking) -> None:
        self._bookings[booking.booking_id] = booking

    def update(self, booking: Booking) -> None:
        self._bookings[booking.booking_id] = booking


class CsvBookingRepository:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)

    def all(self) -> list[Booking]:
        if not self.path.exists():
            return []
        with self.path.open(newline="", encoding="utf-8") as handle:
            return [Booking.from_dict(row) for row in csv.DictReader(handle)]

    def get(self, booking_id: str) -> Booking | None:
        return next((b for b in self.all() if b.booking_id == booking_id), None)

    def add(self, booking: Booking) -> None:
        self._write([*self.all(), booking])

    def update(self, booking: Booking) -> None:
        self._write([booking if b.booking_id == booking.booking_id else b for b in self.all()])

    def _write(self, bookings: list[Booking]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        with temp.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=BOOKING_FIELDS)
            writer.writeheader()
            writer.writerows(b.to_dict() for b in bookings)
        temp.replace(self.path)


def load_instruments(path: Path | str) -> dict[str, Instrument]:
    with Path(path).open(newline="", encoding="utf-8") as handle:
        return {
            row["instrument_id"]: Instrument(
                instrument_id=row["instrument_id"],
                name=row["name"],
                category=row["category"],
                location=row["location"],
                max_booking_hours=float(row["max_booking_hours"]),
                active=row.get("active", "true").strip().lower() == "true",
            )
            for row in csv.DictReader(handle)
        }


class BookingError(Exception):
    def __init__(self, errors: list[str] | str) -> None:
        self.errors = [errors] if isinstance(errors, str) else errors
        super().__init__(" ".join(self.errors))


class BookingService:
    def __init__(
        self,
        repo: BookingRepository,
        instruments: dict[str, Instrument],
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self.repo = repo
        self.instruments = instruments
        self.clock = clock

    def create_booking(
        self, user: str, instrument_id: str, start: datetime, end: datetime, purpose: str
    ) -> Booking:
        instrument = self.instruments.get(instrument_id)
        if instrument is None:
            raise BookingError(f"Unknown instrument: {instrument_id}")

        booking = Booking(
            booking_id=uuid.uuid4().hex[:8],
            instrument_id=instrument_id,
            user=clean_text(user, max_length=60),
            start=start,
            end=end,
            purpose=clean_text(purpose),
        )

        errors = validate_booking(booking, instrument, self.clock())
        if errors:
            raise BookingError(errors)

        clashes = find_clashes(booking, self.repo.all())
        if clashes:
            raise BookingError(
                [
                    f"{instrument.name} is already booked by {c.user} "
                    f"from {c.start:%H:%M} to {c.end:%H:%M} on {c.start:%d %b}."
                    for c in clashes
                ]
            )

        self.repo.add(booking)
        return booking

    def cancel_booking(self, booking_id: str, user: str) -> Booking:
        booking = self.repo.get(booking_id)
        if booking is None:
            raise BookingError("Booking not found.")
        if booking.user != clean_text(user, max_length=60):
            raise BookingError("You can only cancel your own bookings.")
        booking.status = CANCELLED
        self.repo.update(booking)
        return booking

    def active_bookings(self) -> list[Booking]:
        return sorted((b for b in self.repo.all() if b.is_active), key=lambda b: b.start)

    def user_bookings(self, user: str) -> list[Booking]:
        now = self.clock()
        name = clean_text(user, max_length=60)
        return [b for b in self.active_bookings() if b.user == name and b.end > now]


def _busy_intervals(instrument_id: str, bookings: Iterable[Booking]) -> list[Interval]:
    return sorted(
        (b.start, b.end) for b in bookings if b.is_active and b.instrument_id == instrument_id
    )


def free_slots(
    instrument_id: str,
    day: date,
    bookings: Iterable[Booking],
    day_start: time = DAY_START,
    day_end: time = DAY_END,
) -> list[Interval]:
    window_start = datetime.combine(day, day_start)
    window_end = datetime.combine(day, day_end)
    gaps: list[Interval] = []
    cursor = window_start

    for start, end in _busy_intervals(instrument_id, bookings):
        if end <= window_start or start >= window_end:
            continue
        if start > cursor:
            gaps.append((cursor, min(start, window_end)))
        cursor = max(cursor, end)

    if cursor < window_end:
        gaps.append((cursor, window_end))
    return gaps


def next_available(
    instrument_id: str,
    bookings: Iterable[Booking],
    duration: timedelta,
    from_time: datetime,
    search_days: int = 14,
) -> datetime | None:
    bookings = list(bookings)
    for offset in range(search_days):
        day = from_time.date() + timedelta(days=offset)
        for gap_start, gap_end in free_slots(instrument_id, day, bookings):
            start = max(gap_start, from_time)
            if gap_end - start >= duration:
                return start
    return None

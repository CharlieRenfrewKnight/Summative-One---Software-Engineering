from datetime import datetime

import pytest

from booking import Booking, BookingService, InMemoryBookingRepository, Instrument

FIXED_NOW = datetime(2027, 1, 11, 9, 0)


@pytest.fixture
def now():
    return FIXED_NOW


@pytest.fixture
def hamilton():
    return Instrument(
        instrument_id="HAM-01",
        name="Hamilton STAR 1",
        category="Liquid handler",
        location="Lab 2.14",
        max_booking_hours=8,
    )


@pytest.fixture
def centrifuge():
    return Instrument(
        instrument_id="CEN-01",
        name="Plate centrifuge",
        category="Centrifuge",
        location="Lab 2.14",
        max_booking_hours=2,
    )


@pytest.fixture
def retired_instrument():
    return Instrument(
        instrument_id="OLD-01",
        name="Retired reader",
        category="Plate reader",
        location="Store",
        max_booking_hours=4,
        active=False,
    )


@pytest.fixture
def make_booking():
    def _make(
        start,
        end,
        instrument_id="HAM-01",
        user="alice",
        purpose="Protein purification run",
        booking_id="B1",
        status="confirmed",
    ):
        return Booking(
            booking_id=booking_id,
            instrument_id=instrument_id,
            user=user,
            start=start,
            end=end,
            purpose=purpose,
            status=status,
        )

    return _make


@pytest.fixture
def service(hamilton, centrifuge, retired_instrument):
    repo = InMemoryBookingRepository()
    instruments = {i.instrument_id: i for i in (hamilton, centrifuge, retired_instrument)}
    return BookingService(repo, instruments, clock=lambda: FIXED_NOW)

from datetime import datetime, timedelta

import pytest

from booking import validate_booking


def test_valid_booking_has_no_errors(make_booking, hamilton, now):
    booking = make_booking(datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 11))
    assert validate_booking(booking, hamilton, now) == []


def test_end_before_start_is_rejected(make_booking, hamilton, now):
    booking = make_booking(datetime(2027, 1, 12, 11), datetime(2027, 1, 12, 9))
    assert "End time must be after start time." in validate_booking(booking, hamilton, now)


def test_booking_in_the_past_is_rejected(make_booking, hamilton, now):
    booking = make_booking(datetime(2027, 1, 10, 9), datetime(2027, 1, 10, 10))
    assert "Bookings cannot start in the past." in validate_booking(booking, hamilton, now)


def test_booking_longer_than_instrument_limit_is_rejected(make_booking, centrifuge, now):
    booking = make_booking(
        datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 12), instrument_id="CEN-01"
    )
    errors = validate_booking(booking, centrifuge, now)
    assert "Plate centrifuge can be booked for at most 2 hours." in errors


def test_booking_more_than_28_days_ahead_is_rejected(make_booking, hamilton, now):
    start = now + timedelta(days=29)
    booking = make_booking(start, start + timedelta(hours=1))
    assert "Bookings can be made at most 28 days ahead." in validate_booking(booking, hamilton, now)


@pytest.mark.parametrize("minute", [5, 20, 50])
def test_times_must_align_to_15_minute_slots(make_booking, hamilton, now, minute):
    booking = make_booking(datetime(2027, 1, 12, 9, minute), datetime(2027, 1, 12, 11))
    assert "Times must be on 15-minute boundaries." in validate_booking(booking, hamilton, now)


def test_inactive_instrument_cannot_be_booked(make_booking, retired_instrument, now):
    booking = make_booking(
        datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), instrument_id="OLD-01"
    )
    assert "Retired reader is not available for booking." in validate_booking(
        booking, retired_instrument, now
    )


def test_blank_user_is_rejected(make_booking, hamilton, now):
    booking = make_booking(datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), user="  ")
    assert "Please enter your name." in validate_booking(booking, hamilton, now)


def test_blank_purpose_is_rejected(make_booking, hamilton, now):
    booking = make_booking(datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), purpose="")
    assert "Please describe the purpose of the booking." in validate_booking(booking, hamilton, now)


def test_several_errors_are_reported_together(make_booking, hamilton, now):
    booking = make_booking(datetime(2027, 1, 10, 11), datetime(2027, 1, 10, 9), user="", purpose="")
    assert len(validate_booking(booking, hamilton, now)) >= 4

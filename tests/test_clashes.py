from datetime import datetime

from booking import find_clashes


def test_no_clashes_when_no_existing_bookings(make_booking):
    new = make_booking(datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10))
    assert find_clashes(new, []) == []


def test_overlapping_booking_is_reported_as_clash(make_booking):
    existing = make_booking(datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 11), booking_id="B0")
    new = make_booking(datetime(2027, 1, 12, 10), datetime(2027, 1, 12, 12))
    assert find_clashes(new, [existing]) == [existing]


def test_cancelled_bookings_are_ignored_for_clashes(make_booking):
    existing = make_booking(
        datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 11), booking_id="B0", status="cancelled"
    )
    new = make_booking(datetime(2027, 1, 12, 10), datetime(2027, 1, 12, 12))
    assert find_clashes(new, [existing]) == []


def test_a_booking_does_not_clash_with_itself(make_booking):
    booking = make_booking(datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 11))
    assert find_clashes(booking, [booking]) == []

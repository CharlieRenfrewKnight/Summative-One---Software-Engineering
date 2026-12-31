from datetime import datetime


def test_duration_hours_is_calculated_from_start_and_end(make_booking):
    booking = make_booking(
        datetime(2027, 1, 12, 9, 0),
        datetime(2027, 1, 12, 11, 30),
    )
    assert booking.duration_hours == 2.5


def test_bookings_on_same_instrument_with_shared_time_overlap(make_booking):
    booking1 = make_booking(
        datetime(2027, 1, 12, 9),
        datetime(2027, 1, 12, 11),
    )
    booking2 = make_booking(
        datetime(2027, 1, 12, 10),
        datetime(2027, 1, 12, 12),
        booking_id="B2",
    )
    assert booking1.overlaps(booking2)
    assert booking2.overlaps(booking1)


def test_back_to_back_bookings_do_not_overlap(make_booking):
    booking1 = make_booking(
        datetime(2027, 1, 12, 9),
        datetime(2027, 1, 12, 11),
    )
    booking2 = make_booking(
        datetime(2027, 1, 12, 11),
        datetime(2027, 1, 12, 13),
        booking_id="B2",
    )
    assert not booking1.overlaps(booking2)


def test_bookings_on_different_instruments_never_overlap(make_booking):
    booking1 = make_booking(
        datetime(2027, 1, 12, 9),
        datetime(2027, 1, 12, 11),
    )
    booking2 = make_booking(
        datetime(2027, 1, 12, 9),
        datetime(2027, 1, 12, 11),
        instrument_id="CEN-01",
        booking_id="B2",
    )
    assert not booking1.overlaps(booking2)


def test_booking_contained_inside_another_overlaps(make_booking):
    big_booking = make_booking(
        datetime(2027, 1, 12, 9),
        datetime(2027, 1, 12, 17),
    )
    small_booking = make_booking(
        datetime(2027, 1, 12, 12),
        datetime(2027, 1, 12, 13),
        booking_id="B2",
    )
    assert big_booking.overlaps(small_booking)


def test_booking_round_trips_through_dict(make_booking):
    booking = make_booking(datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 11))
    assert type(booking).from_dict(booking.to_dict()) == booking


def test_cancelled_booking_is_not_active(make_booking):
    booking = make_booking(
        datetime(2027, 1, 12, 9),
        datetime(2027, 1, 12, 11),
        status="cancelled",
    )
    assert not booking.is_active

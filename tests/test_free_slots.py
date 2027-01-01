from datetime import date, datetime, timedelta

from booking import free_slots, next_available


def test_free_slots_for_empty_day_is_whole_working_day():
    slots = free_slots("HAM-01", date(2027, 1, 12), [])
    assert slots == [(datetime(2027, 1, 12, 8), datetime(2027, 1, 12, 18))]


def test_free_slots_splits_around_bookings(make_booking):
    bookings = [
        make_booking(datetime(2027, 1, 12, 10), datetime(2027, 1, 12, 12), booking_id="B1"),
        make_booking(datetime(2027, 1, 12, 14), datetime(2027, 1, 12, 15), booking_id="B2"),
    ]
    assert free_slots("HAM-01", date(2027, 1, 12), bookings) == [
        (datetime(2027, 1, 12, 8), datetime(2027, 1, 12, 10)),
        (datetime(2027, 1, 12, 12), datetime(2027, 1, 12, 14)),
        (datetime(2027, 1, 12, 15), datetime(2027, 1, 12, 18)),
    ]


def test_free_slots_ignores_other_instruments_and_cancelled(make_booking):
    bookings = [
        make_booking(datetime(2027, 1, 12, 10), datetime(2027, 1, 12, 12), instrument_id="CEN-01"),
        make_booking(
            datetime(2027, 1, 12, 13),
            datetime(2027, 1, 12, 14),
            booking_id="B2",
            status="cancelled",
        ),
    ]
    assert free_slots("HAM-01", date(2027, 1, 12), bookings) == [
        (datetime(2027, 1, 12, 8), datetime(2027, 1, 12, 18))
    ]


def test_fully_booked_day_has_no_free_slots(make_booking):
    bookings = [make_booking(datetime(2027, 1, 12, 7), datetime(2027, 1, 12, 19))]
    assert free_slots("HAM-01", date(2027, 1, 12), bookings) == []


def test_next_available_finds_first_gap_long_enough(make_booking):
    bookings = [
        make_booking(datetime(2027, 1, 12, 8), datetime(2027, 1, 12, 9), booking_id="B1"),
        make_booking(datetime(2027, 1, 12, 9, 30), datetime(2027, 1, 12, 12), booking_id="B2"),
    ]
    result = next_available("HAM-01", bookings, timedelta(hours=2), datetime(2027, 1, 12, 8))
    assert result == datetime(2027, 1, 12, 12)


def test_next_available_moves_to_next_day_when_today_is_full(make_booking):
    bookings = [make_booking(datetime(2027, 1, 12, 8), datetime(2027, 1, 12, 18))]
    result = next_available("HAM-01", bookings, timedelta(hours=1), datetime(2027, 1, 12, 8))
    assert result == datetime(2027, 1, 13, 8)


def test_next_available_returns_none_if_nothing_within_search_window(make_booking):
    bookings = [
        make_booking(
            datetime(2027, 1, 12, 8) + timedelta(days=d),
            datetime(2027, 1, 12, 18) + timedelta(days=d),
            booking_id=f"B{d}",
        )
        for d in range(3)
    ]
    result = next_available(
        "HAM-01", bookings, timedelta(hours=1), datetime(2027, 1, 12, 8), search_days=3
    )
    assert result is None

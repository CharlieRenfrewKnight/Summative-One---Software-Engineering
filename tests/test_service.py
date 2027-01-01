from datetime import datetime

import pytest

from booking import BookingError


def test_creating_a_valid_booking_stores_it(service):
    booking = service.create_booking(
        "alice", "HAM-01", datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 11), "Purification"
    )
    assert service.repo.get(booking.booking_id) == booking


def test_created_bookings_get_unique_ids(service):
    booking1 = service.create_booking(
        "alice", "HAM-01", datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), "Run A"
    )
    booking2 = service.create_booking(
        "bob", "HAM-01", datetime(2027, 1, 12, 10), datetime(2027, 1, 12, 11), "Run B"
    )
    assert booking1.booking_id != booking2.booking_id


def test_clashing_booking_is_refused_with_details(service):
    service.create_booking(
        "alice", "HAM-01", datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 11), "Run A"
    )
    with pytest.raises(BookingError) as exc:
        service.create_booking(
            "bob", "HAM-01", datetime(2027, 1, 12, 10), datetime(2027, 1, 12, 12), "Run B"
        )
    assert "already booked by alice" in str(exc.value)


def test_invalid_booking_raises_all_validation_errors(service):
    with pytest.raises(BookingError) as exc:
        service.create_booking(
            "", "HAM-01", datetime(2027, 1, 12, 11), datetime(2027, 1, 12, 9), ""
        )
    assert len(exc.value.errors) >= 3


def test_unknown_instrument_is_refused(service):
    with pytest.raises(BookingError, match="Unknown instrument"):
        service.create_booking(
            "alice", "NOPE", datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), "Run"
        )


def test_user_input_is_cleaned_before_saving(service):
    booking = service.create_booking(
        "  alice  ",
        "HAM-01",
        datetime(2027, 1, 12, 9),
        datetime(2027, 1, 12, 10),
        "<b>Run</b>   one",
    )
    assert booking.user == "alice"
    assert booking.purpose == "Run one"


def test_owner_can_cancel_their_booking(service):
    booking = service.create_booking(
        "alice", "HAM-01", datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), "Run"
    )
    service.cancel_booking(booking.booking_id, "alice")
    assert service.repo.get(booking.booking_id).status == "cancelled"


def test_other_users_cannot_cancel_a_booking(service):
    booking = service.create_booking(
        "alice", "HAM-01", datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), "Run"
    )
    with pytest.raises(BookingError, match="only cancel your own"):
        service.cancel_booking(booking.booking_id, "bob")


def test_cancelled_slot_can_be_rebooked(service):
    booking = service.create_booking(
        "alice", "HAM-01", datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), "Run"
    )
    service.cancel_booking(booking.booking_id, "alice")
    rebooked = service.create_booking(
        "bob", "HAM-01", datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), "Run"
    )
    assert rebooked.is_active


def test_cancelling_unknown_booking_raises(service):
    with pytest.raises(BookingError, match="not found"):
        service.cancel_booking("missing", "alice")


def test_user_bookings_lists_only_that_users_upcoming_active_bookings(service):
    service.create_booking(
        "alice", "HAM-01", datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), "A1"
    )
    cancelled = service.create_booking(
        "alice", "HAM-01", datetime(2027, 1, 12, 11), datetime(2027, 1, 12, 12), "A2"
    )
    service.cancel_booking(cancelled.booking_id, "alice")
    service.create_booking(
        "bob", "HAM-01", datetime(2027, 1, 12, 13), datetime(2027, 1, 12, 14), "B1"
    )
    result = service.user_bookings("alice")
    assert [b.purpose for b in result] == ["A1"]


def test_user_bookings_are_sorted_by_start_time(service):
    service.create_booking(
        "alice", "HAM-01", datetime(2027, 1, 13, 9), datetime(2027, 1, 13, 10), "Later"
    )
    service.create_booking(
        "alice", "HAM-01", datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), "Sooner"
    )
    assert [b.purpose for b in service.user_bookings("alice")] == ["Sooner", "Later"]

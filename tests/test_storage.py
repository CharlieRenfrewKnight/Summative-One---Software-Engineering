from datetime import datetime

from booking import CsvBookingRepository, load_instruments


def test_new_csv_repository_is_empty(tmp_path):
    repo = CsvBookingRepository(tmp_path / "bookings.csv")
    assert repo.all() == []


def test_saved_bookings_persist_across_instances(tmp_path, make_booking):
    path = tmp_path / "bookings.csv"
    booking = make_booking(datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10))
    CsvBookingRepository(path).add(booking)
    assert CsvBookingRepository(path).all() == [booking]


def test_update_replaces_existing_booking(tmp_path, make_booking):
    repo = CsvBookingRepository(tmp_path / "bookings.csv")
    booking = make_booking(datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10))
    repo.add(booking)
    booking.status = "cancelled"
    repo.update(booking)
    assert repo.get(booking.booking_id).status == "cancelled"
    assert len(repo.all()) == 1


def test_get_missing_booking_returns_none(tmp_path):
    assert CsvBookingRepository(tmp_path / "bookings.csv").get("nope") is None


def test_purpose_with_commas_and_quotes_survives_round_trip(tmp_path, make_booking):
    path = tmp_path / "bookings.csv"
    booking = make_booking(
        datetime(2027, 1, 12, 9), datetime(2027, 1, 12, 10), purpose='Run "A", plates 1, 2'
    )
    CsvBookingRepository(path).add(booking)
    assert CsvBookingRepository(path).get("B1").purpose == 'Run "A", plates 1, 2'


def test_load_instruments_reads_csv(tmp_path):
    path = tmp_path / "instruments.csv"
    path.write_text(
        "instrument_id,name,category,location,max_booking_hours,active\n"
        "HAM-01,Hamilton STAR 1,Liquid handler,Lab 2.14,8,true\n"
        "OLD-01,Old reader,Plate reader,Store,4,false\n"
    )
    instruments = load_instruments(path)
    assert instruments["HAM-01"].max_booking_hours == 8
    assert instruments["OLD-01"].active is False

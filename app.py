from __future__ import annotations

from datetime import date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import altair as alt
import pandas as pd
import streamlit as st

from booking import (
    DAY_END,
    DAY_START,
    MAX_DAYS_AHEAD,
    BookingError,
    BookingService,
    CsvBookingRepository,
    free_slots,
    load_instruments,
    next_available,
)

DATA_DIR = Path(__file__).parent / "data"
UK = ZoneInfo("Europe/London")


def uk_now() -> datetime:
    return datetime.now(UK).replace(tzinfo=None, second=0, microsecond=0)


def time_options() -> list[time]:
    start = datetime.combine(date.today(), DAY_START)
    end = datetime.combine(date.today(), DAY_END)
    options = []
    while start < end:
        options.append(start.time())
        start += timedelta(minutes=15)
    return options


def seed_demo_data(service: BookingService) -> None:
    today = uk_now().date()
    examples = [
        ("Priya", "HAM-01", 1, time(9), 4, "Protein purification method"),
        ("Tom", "HAM-01", 1, time(14), 2, "Method validation"),
        ("Priya", "CEN-01", 1, time(13), 1, "Spin down plates after purification"),
        ("Sam", "HAM-02", 2, time(8), 6, "Overnight culture harvest"),
        ("Tom", "RDR-01", 2, time(10), 2, "Endpoint absorbance read"),
        ("Sam", "ECH-01", 3, time(11), 3, "Assay plate preparation"),
    ]
    for user, instrument_id, days_ahead, start_time, hours, purpose in examples:
        start = datetime.combine(today + timedelta(days=days_ahead), start_time)
        try:
            service.create_booking(
                user, instrument_id, start, start + timedelta(hours=hours), purpose
            )
        except BookingError:
            continue


@st.cache_resource
def instruments_catalogue():
    return load_instruments(DATA_DIR / "instruments.csv")


def get_service() -> BookingService:
    bookings_file = DATA_DIR / "bookings.csv"
    is_new = not bookings_file.exists()
    service = BookingService(
        CsvBookingRepository(bookings_file), instruments_catalogue(), clock=uk_now
    )
    if is_new:
        seed_demo_data(service)
    return service


def render_book_tab(service: BookingService, user: str) -> None:
    st.subheader("Book an instrument")
    active = [i for i in service.instruments.values() if i.active]
    today = uk_now().date()

    with st.form("booking_form", clear_on_submit=False):
        col1, col2 = st.columns(2)
        instrument = col1.selectbox(
            "Instrument",
            active,
            format_func=lambda i: f"{i.name} ({i.category}, max {i.max_booking_hours:g} h)",
        )
        day = col2.date_input(
            "Date",
            value=today + timedelta(days=1),
            min_value=today,
            max_value=today + timedelta(days=MAX_DAYS_AHEAD),
            format="DD/MM/YYYY",
        )
        col3, col4 = st.columns(2)
        start_time = col3.selectbox(
            "Start time", time_options(), index=4, format_func=lambda t: t.strftime("%H:%M")
        )
        duration = col4.selectbox(
            "Duration",
            [timedelta(minutes=m) for m in range(15, 8 * 60 + 1, 15)],
            index=3,
            format_func=lambda d: f"{d.seconds // 3600} h {d.seconds % 3600 // 60:02d} min",
        )
        purpose = st.text_input(
            "Purpose", max_chars=200, placeholder="e.g. Protein purification run, 4 plates"
        )
        submitted = st.form_submit_button("Book instrument", type="primary")

    if submitted:
        if not user:
            st.warning("Enter your name in the sidebar before booking.")
            return
        start = datetime.combine(day, start_time)
        try:
            booking = service.create_booking(
                user, instrument.instrument_id, start, start + duration, purpose
            )
        except BookingError as error:
            for message in error.errors:
                st.error(message)
            suggestion = next_available(
                instrument.instrument_id, service.active_bookings(), duration, max(start, uk_now())
            )
            if suggestion:
                st.info(
                    f"Next free {duration.seconds // 60}-minute slot on {instrument.name}: "
                    f"{suggestion:%a %d %b at %H:%M}."
                )
        else:
            st.success(
                f"Booked {instrument.name} on {booking.start:%a %d %b} "
                f"from {booking.start:%H:%M} to {booking.end:%H:%M}."
            )


def render_availability_tab(service: BookingService) -> None:
    st.subheader("Availability")
    day = st.date_input(
        "Show day", value=uk_now().date() + timedelta(days=1), format="DD/MM/YYYY", key="avail"
    )
    day_bookings = [b for b in service.active_bookings() if b.start.date() == day]
    names = {i.instrument_id: i.name for i in service.instruments.values()}

    if day_bookings:
        chart_data = pd.DataFrame(
            [
                {
                    "Instrument": names[b.instrument_id],
                    "Start": b.start,
                    "End": b.end,
                    "Booked by": b.user,
                    "Purpose": b.purpose,
                }
                for b in day_bookings
            ]
        )
        chart = (
            alt.Chart(chart_data)
            .mark_bar(cornerRadius=4)
            .encode(
                x=alt.X(
                    "Start:T",
                    title="Time",
                    axis=alt.Axis(format="%H:%M"),
                    scale=alt.Scale(
                        domain=[
                            datetime.combine(day, DAY_START).isoformat(),
                            datetime.combine(day, DAY_END).isoformat(),
                        ]
                    ),
                ),
                x2="End:T",
                y=alt.Y("Instrument:N", sort=list(names.values()), title=None),
                color=alt.Color("Booked by:N", legend=alt.Legend(orient="bottom")),
                tooltip=["Instrument", "Booked by", "Purpose", "Start:T", "End:T"],
            )
            .properties(height=320)
        )
        st.altair_chart(chart, use_container_width=True)
    else:
        st.info("No bookings on this day. Every instrument is free 08:00 to 18:00.")

    rows = []
    for instrument in service.instruments.values():
        if not instrument.active:
            continue
        gaps = free_slots(instrument.instrument_id, day, day_bookings)
        periods = ", ".join(f"{s:%H:%M}-{e:%H:%M}" for s, e in gaps)
        rows.append({"Instrument": instrument.name, "Free periods": periods or "Fully booked"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)


def main() -> None:
    st.set_page_config(page_title="Instrument Booking Tracker", page_icon="🧪", layout="wide")
    service = get_service()

    with st.sidebar:
        st.title("🧪 Instrument Booking")
        st.caption("Biologics Engineering lab automation")
        user = st.text_input("Your name", key="user", max_chars=60).strip()
        st.divider()
        st.markdown(
            "Book shared instruments, check what is free and cancel bookings you no "
            "longer need. Bookings are 15-minute slots between 08:00 and 18:00, up to "
            f"{MAX_DAYS_AHEAD} days ahead."
        )
        st.caption("Demo data only. Do not enter confidential project details.")

    book, availability = st.tabs(["📅 Book", "🔎 Availability"])
    with book:
        render_book_tab(service, user)
    with availability:
        render_availability_tab(service)


if __name__ == "__main__":
    main()

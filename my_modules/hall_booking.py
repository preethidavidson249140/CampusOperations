import streamlit as st
from datetime import date, time
from database import fetch_all, execute_write


def render_hall_booking(role):
    st.title("Hall Booking")
    rooms = fetch_all("""
        SELECT room_id, code, room_type, floor, capacity, amenities
        FROM classrooms
        WHERE live_status = 'Available'
        ORDER BY code
    """)
    if not rooms:
        st.info("No available halls/classrooms found. Add them in Classroom Information first.")
    else:
        options = {f"{r['code']} — {r['room_type']} | Capacity {r['capacity']}": dict(r) for r in rooms}
        with st.form("hall_booking_request"):
            room_label = st.selectbox("Select Hall / Room", list(options))
            requester = st.text_input("Your Name *")
            purpose = st.text_input("Booking Purpose *")
            booking_date = st.date_input("Booking Date", min_value=date.today())
            c1, c2 = st.columns(2)
            with c1:
                start = st.time_input("Start Time", value=time(9, 0))
            with c2:
                end = st.time_input("End Time", value=time(10, 0))
            submit = st.form_submit_button("Submit Booking Request", type="primary")
        if submit:
            room = options[room_label]
            if not requester.strip() or not purpose.strip():
                st.error("Enter your name and booking purpose.")
            elif end <= start:
                st.error("End time must be after start time.")
            else:
                conflict = fetch_all("""
                    SELECT booking_id FROM hall_bookings
                    WHERE room_id=? AND booking_date=?
                    AND status IN ('Pending','Approved')
                    AND start_time < ? AND end_time > ?
                """, (room["room_id"], booking_date.isoformat(), end.strftime("%H:%M"), start.strftime("%H:%M")))
                if conflict:
                    st.error("This hall already has a booking request during that time.")
                else:
                    execute_write("""
                        INSERT INTO hall_bookings
                        (room_id, requester_name, purpose, booking_date, start_time, end_time)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (room["room_id"], requester.strip(), purpose.strip(), booking_date.isoformat(), start.strftime("%H:%M"), end.strftime("%H:%M")))
                    st.success("Booking request submitted.")
                    st.rerun()

    st.subheader("Booking Requests")
    rows = fetch_all("""
        SELECT b.booking_id, c.code AS hall, b.requester_name, b.purpose,
               b.booking_date, b.start_time, b.end_time, b.status
        FROM hall_bookings b JOIN classrooms c ON c.room_id=b.room_id
        ORDER BY b.booking_id DESC
    """)
    if rows:
        st.dataframe([dict(r) for r in rows], use_container_width=True, hide_index=True)
    else:
        st.info("No booking requests yet.")

    if role in ("Campus Administrator", "Faculty / Staff") and rows:
        pending = [dict(r) for r in rows if r["status"] == "Pending"]
        if pending:
            choices = {f"#{r['booking_id']} {r['hall']} — {r['booking_date']} {r['start_time']}": r["booking_id"] for r in pending}
            chosen = st.selectbox("Pending request", list(choices), key="hall_booking_review")
            a, b = st.columns(2)
            with a:
                if st.button("Approve", key="hall_approve"):
                    execute_write("UPDATE hall_bookings SET status='Approved' WHERE booking_id=? AND status='Pending'", (choices[chosen],))
                    st.success("Booking approved.")
                    st.rerun()
            with b:
                if st.button("Reject", key="hall_reject"):
                    execute_write("UPDATE hall_bookings SET status='Rejected' WHERE booking_id=? AND status='Pending'", (choices[chosen],))
                    st.warning("Booking rejected.")
                    st.rerun()

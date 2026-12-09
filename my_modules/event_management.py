
import streamlit as st
import pandas as pd
import uuid
import io
import qrcode

from datetime import datetime, date, time
from database import fetch_all, execute_write


# ==================================================
# 1. EVENT CREATION
# ==================================================

def create_event_page(role):

    st.subheader("Create New Event")

    if role not in ["Campus Administrator", "Event Coordinator"]:
        st.warning("You are not authorized to create events.")
        return

    with st.form("create_event_form"):

        title = st.text_input("Event Name *")
        description = st.text_area("Event Description")

        category = st.selectbox(
            "Event Category",
            [
                "Technical", "Cultural", "Sports",
                "Workshop", "Seminar", "Fest", "Other"
            ]
        )

        coordinator = st.text_input("Event Coordinator *")

        st.markdown("### Event Schedule")

        start_date = st.date_input(
            "Event Start Date",
            value=date.today(),
            key="event_start_date"
        )

        start_time = st.time_input(
            "Event Start Time",
            value=time(9, 0),
            key="event_start_time"
        )

        end_date = st.date_input(
            "Event End Date",
            value=date.today(),
            key="event_end_date"
        )

        end_time = st.time_input(
            "Event End Time",
            value=time(17, 0),
            key="event_end_time"
        )

        st.markdown("### Registration Deadline")

        registration_deadline = st.date_input(
            "Registration Deadline Date",
            value=date.today(),
            key="registration_deadline_date"
        )

        deadline_time = st.time_input(
            "Registration Deadline Time",
            value=time(23, 59),
            key="registration_deadline_time"
        )

        max_participants = st.number_input(
            "Maximum Participants (0 = Unlimited)",
            min_value=0,
            value=100,
            step=1
        )

        registration_type = st.selectbox(
            "Registration Type",
            ["Individual", "Team", "Both"]
        )

        submitted = st.form_submit_button(
            "Submit Event",
            type="primary"
        )

    if submitted:

        errors = []

        start_datetime = datetime.combine(start_date, start_time)
        end_datetime = datetime.combine(end_date, end_time)

        deadline_datetime = datetime.combine(
            registration_deadline,
            deadline_time
        )

        if not title.strip():
            errors.append("Event name is required.")

        if not coordinator.strip():
            errors.append("Coordinator name is required.")

        if end_datetime <= start_datetime:
            errors.append("Event end must be after event start.")

        if deadline_datetime > start_datetime:
            errors.append(
                "Registration deadline must be on or before event start."
            )

        if deadline_datetime < datetime.now():
            errors.append("Registration deadline cannot be in the past.")

        if errors:
            for error in errors:
                st.error(error)
            return

        max_value = max_participants if max_participants > 0 else None

        try:

            execute_write("""
                INSERT INTO events (
                    title,
                    description,
                    category,
                    created_by,
                    start_datetime,
                    end_datetime,
                    registration_deadline,
                    max_participants,
                    registration_type,
                    status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pending')
            """, (
                title.strip(),
                description.strip(),
                category,
                coordinator.strip(),
                start_datetime.isoformat(timespec="minutes"),
                end_datetime.isoformat(timespec="minutes"),
                deadline_datetime.isoformat(timespec="minutes"),
                max_value,
                registration_type
            ))

            st.success(
                "Event submitted successfully! Waiting for HOD approval."
            )
            st.rerun()

        except Exception as exc:
            st.error(f"Could not create event: {exc}")


# ==================================================
# 2. EVENT APPROVAL - HOD ONLY
# ==================================================

def event_approval_page(role):

    st.subheader("HOD Event Approval Dashboard")

    if role != "HOD":
        st.error("Only HOD can approve or reject events.")
        return

    events = fetch_all("""
        SELECT *
        FROM events
        WHERE status = 'Pending'
        ORDER BY created_at DESC
    """)

    if not events:
        st.success("No pending events. All submitted events have been reviewed.")
        return

    st.info(f"{len(events)} event(s) waiting for HOD approval.")

    for event in events:

        with st.container(border=True):

            st.markdown(f"### {event['title']}")

            st.write("Category:", event["category"])
            st.write("Coordinator:", event["created_by"])
            st.write("Description:", event["description"])
            st.write("Start:", event["start_datetime"])
            st.write("End:", event["end_datetime"])
            st.write("Registration Type:", event["registration_type"])

            note = st.text_area(
                "HOD Approval / Rejection Remarks",
                key=f"hod_approval_note_{event['event_id']}"
            )

            col1, col2 = st.columns(2)

            with col1:

                if st.button(
                    "Approve Event",
                    key=f"hod_approve_{event['event_id']}",
                    type="primary"
                ):

                    execute_write("""
                        UPDATE events
                        SET status = 'Approved',
                            approved_by = 'HOD',
                            approval_note = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE event_id = ?
                        AND status = 'Pending'
                    """, (note.strip(), event["event_id"]))

                    st.success("Event approved by HOD!")
                    st.rerun()

            with col2:

                if st.button(
                    "Reject Event",
                    key=f"hod_reject_{event['event_id']}"
                ):

                    execute_write("""
                        UPDATE events
                        SET status = 'Rejected',
                            approved_by = 'HOD',
                            approval_note = ?,
                            updated_at = CURRENT_TIMESTAMP
                        WHERE event_id = ?
                        AND status = 'Pending'
                    """, (note.strip(), event["event_id"]))

                    st.warning("Event rejected by HOD.")
                    st.rerun()


# ==================================================
# 3. ONLINE REGISTRATION
# ==================================================

def online_registration_page(role):

    st.subheader("Online Event Registration")

    events = fetch_all("""
        SELECT *
        FROM events
        WHERE status = 'Approved'
        ORDER BY start_datetime
    """)

    if not events:
        st.info("No approved events are available for registration.")
        return

    event_options = {
        f"{event['title']} (ID: {event['event_id']})": dict(event)
        for event in events
    }

    selected_label = st.selectbox(
        "Select Event",
        list(event_options.keys()),
        key="online_registration_event_select"
    )

    selected_event = event_options[selected_label]

    st.write("**Registration Type:**", selected_event["registration_type"])
    st.write("**Registration Deadline:**", selected_event["registration_deadline"])

    deadline = datetime.fromisoformat(
        selected_event["registration_deadline"]
    )

    if datetime.now() > deadline:
        st.error("Registration deadline has passed.")
        return

    if selected_event["registration_type"] == "Both":
        allowed_types = ["Individual", "Team"]
    elif selected_event["registration_type"] == "Team":
        allowed_types = ["Team"]
    else:
        allowed_types = ["Individual"]

    with st.form(
        key=f"student_registration_form_{selected_event['event_id']}"
    ):

        student_name = st.text_input("Student Name *")
        email = st.text_input("Email Address *")
        student_id = st.text_input("Student ID *")

        participant_type = st.selectbox(
            "Participant Type",
            allowed_types,
            key=f"participant_type_{selected_event['event_id']}"
        )

        team_name = None
        team_code = None

        if participant_type == "Team":

            st.markdown("### Team Details")

            team_name = st.text_input("Team Name *")
            team_code = st.text_input("Team Code *")

        submitted = st.form_submit_button(
            "Register Now",
            type="primary"
        )

    if submitted:

        errors = []

        if not student_name.strip():
            errors.append("Student name is required.")

        if not email.strip() or "@" not in email:
            errors.append("Enter a valid email address.")

        if not student_id.strip():
            errors.append("Student ID is required.")

        if participant_type == "Team":

            if not team_name or not team_name.strip():
                errors.append("Team name is required.")

            if not team_code or not team_code.strip():
                errors.append("Team code is required.")

        if errors:
            for error in errors:
                st.error(error)
            return

        if datetime.now() > deadline:
            st.error("Registration deadline has passed.")
            return

        if selected_event["max_participants"] is not None:

            count = fetch_all("""
                SELECT COUNT(*) AS total
                FROM event_registrations
                WHERE event_id = ?
                AND registration_status != 'Cancelled'
            """, (selected_event["event_id"],))[0]["total"]

            if count >= selected_event["max_participants"]:
                st.error("Registration limit has been reached.")
                return

        qr_token = str(uuid.uuid4())

        try:

            execute_write("""
                INSERT INTO event_registrations (
                    event_id,
                    participant_name,
                    email,
                    student_id,
                    participant_type,
                    team_name,
                    team_code,
                    registration_status,
                    qr_token
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 'Registered', ?)
            """, (
                selected_event["event_id"],
                student_name.strip(),
                email.strip().lower(),
                student_id.strip(),
                participant_type,
                team_name.strip() if team_name else None,
                team_code.strip() if team_code else None,
                qr_token
            ))

            st.success("Registration completed successfully!")

            st.write("**Student Name:**", student_name)
            st.write("**Event:**", selected_event["title"])
            st.write("**Participant Type:**", participant_type)

            if participant_type == "Team":
                st.write("**Team Name:**", team_name)
                st.write("**Team Code:**", team_code)

            st.info(f"Registration QR Token: {qr_token}")

        except Exception as exc:

            if "UNIQUE constraint failed" in str(exc):
                st.error("This email is already registered for this event.")
            else:
                st.error(f"Registration failed: {exc}")


# ==================================================
# 4. PARTICIPANT MANAGEMENT
# ==================================================

def participant_management_page(role):

    st.subheader("Participant Management")

    if role not in [
        "Campus Administrator",
        "Event Coordinator",
        "HOD"
    ]:
        st.warning("You are not authorized to manage participants.")
        return

    events = fetch_all("""
        SELECT event_id, title
        FROM events
        ORDER BY start_datetime DESC
    """)

    if not events:
        st.info("No events available.")
        return

    event_options = {
        f"{event['title']} (ID: {event['event_id']})": event["event_id"]
        for event in events
    }

    selected_event = st.selectbox(
        "Select Event",
        ["All Events"] + list(event_options.keys()),
        key="participant_event_filter"
    )

    status_filter = st.selectbox(
        "Registration Status",
        ["All", "Registered", "Approved", "Cancelled"],
        key="participant_status_filter"
    )

    search_text = st.text_input(
        "Search by Student Name, ID or Email",
        key="participant_search"
    )

    query = """
        SELECT
            r.registration_id,
            r.participant_name,
            r.email,
            r.student_id,
            r.participant_type,
            r.team_name,
            r.team_code,
            r.registration_status,
            r.registered_at,
            e.title AS event_title
        FROM event_registrations r
        JOIN events e ON r.event_id = e.event_id
        WHERE 1=1
    """

    params = []

    if selected_event != "All Events":
        query += " AND r.event_id = ?"
        params.append(event_options[selected_event])

    if status_filter != "All":
        query += " AND r.registration_status = ?"
        params.append(status_filter)

    if search_text.strip():

        query += """
            AND (
                r.participant_name LIKE ?
                OR r.student_id LIKE ?
                OR r.email LIKE ?
                OR r.team_name LIKE ?
                OR r.team_code LIKE ?
            )
        """

        search_value = f"%{search_text.strip()}%"
        params.extend([search_value] * 5)

    query += " ORDER BY r.registered_at DESC"

    participants = fetch_all(query, tuple(params))

    st.metric("Total Participants", len(participants))

    if not participants:
        st.info("No participants found for the selected filters.")
        return

    participant_data = [
        {
            "Registration ID": p["registration_id"],
            "Event": p["event_title"],
            "Student Name": p["participant_name"],
            "Email": p["email"],
            "Student ID": p["student_id"],
            "Type": p["participant_type"],
            "Team Name": p["team_name"] or "-",
            "Team Code": p["team_code"] or "-",
            "Status": p["registration_status"],
            "Registered At": p["registered_at"]
        }
        for p in participants
    ]

    st.dataframe(
        participant_data,
        use_container_width=True,
        hide_index=True
    )

    csv_data = pd.DataFrame(participant_data).to_csv(index=False)

    st.download_button(
        "Download Participants CSV",
        data=csv_data,
        file_name="event_participants.csv",
        mime="text/csv",
        use_container_width=True
    )


# ==================================================
# 5. EVENT SCHEDULING
# ==================================================

def event_scheduling_page(role):

    st.subheader("Event Scheduling")

    can_manage = role in [
        "Campus Administrator",
        "Event Coordinator",
        "HOD"
    ]

    events = fetch_all("""
        SELECT event_id, title, start_datetime, end_datetime
        FROM events
        WHERE status = 'Approved'
        ORDER BY start_datetime
    """)

    if not events:
        st.info("No approved events available.")
        return

    event_options = {
        f"{event['title']} (ID: {event['event_id']})": dict(event)
        for event in events
    }

    selected_label = st.selectbox(
        "Select Event",
        list(event_options.keys()),
        key="schedule_event_select"
    )

    selected_event = event_options[selected_label]

    st.write("**Event Start:**", selected_event["start_datetime"])
    st.write("**Event End:**", selected_event["end_datetime"])

    if can_manage:

        st.markdown("### Add Event Session")

        event_start = datetime.fromisoformat(selected_event["start_datetime"])
        event_end = datetime.fromisoformat(selected_event["end_datetime"])

        with st.form(key=f"schedule_form_{selected_event['event_id']}"):

            session_title = st.text_input("Session Title *")

            session_date = st.date_input(
                "Session Date",
                value=event_start.date(),
                key=f"session_date_{selected_event['event_id']}"
            )

            session_start = st.time_input(
                "Session Start Time",
                value=event_start.time().replace(second=0, microsecond=0),
                key=f"session_start_{selected_event['event_id']}"
            )

            session_end = st.time_input(
                "Session End Time",
                value=event_end.time().replace(second=0, microsecond=0),
                key=f"session_end_{selected_event['event_id']}"
            )

            description = st.text_area("Session Description")

            submitted = st.form_submit_button("Add Session", type="primary")

        if submitted:

            start_datetime = datetime.combine(session_date, session_start)
            end_datetime = datetime.combine(session_date, session_end)

            errors = []

            if not session_title.strip():
                errors.append("Session title is required.")

            if end_datetime <= start_datetime:
                errors.append("Session end time must be after start time.")

            if start_datetime < event_start or end_datetime > event_end:
                errors.append("Session must be within the event start and end times.")

            if errors:
                for error in errors:
                    st.error(error)

            else:

                try:

                    execute_write("""
                        INSERT INTO event_schedules (
                            event_id,
                            session_title,
                            start_datetime,
                            end_datetime,
                            description
                        )
                        VALUES (?, ?, ?, ?, ?)
                    """, (
                        selected_event["event_id"],
                        session_title.strip(),
                        start_datetime.isoformat(timespec="minutes"),
                        end_datetime.isoformat(timespec="minutes"),
                        description.strip()
                    ))

                    st.success("Event session added successfully!")
                    st.rerun()

                except Exception as exc:
                    st.error(f"Could not add session: {exc}")

    st.divider()
    st.markdown("### Event Schedule")

    schedules = fetch_all("""
        SELECT session_title, start_datetime, end_datetime, description
        FROM event_schedules
        WHERE event_id = ?
        ORDER BY start_datetime
    """, (selected_event["event_id"],))

    if not schedules:
        st.info("No sessions have been scheduled for this event.")
        return

    schedule_data = [
        {
            "Session": session["session_title"],
            "Start": session["start_datetime"],
            "End": session["end_datetime"],
            "Description": session["description"] or "-"
        }
        for session in schedules
    ]

    st.dataframe(schedule_data, use_container_width=True, hide_index=True)


# ==================================================
# 6. VENUE BOOKING
# ==================================================

def venue_booking_page(role):

    st.subheader("Venue Booking")

    can_manage = role in [
        "Campus Administrator",
        "Event Coordinator",
        "HOD"
    ]

    can_approve_booking = role in [
        "Campus Administrator",
        "HOD"
    ]

    events = fetch_all("""
        SELECT event_id, title, start_datetime, end_datetime
        FROM events
        WHERE status = 'Approved'
        ORDER BY start_datetime
    """)

    if not events:
        st.info("No approved events available.")
        return

    event_options = {
        f"{event['title']} (ID: {event['event_id']})": dict(event)
        for event in events
    }

    selected_label = st.selectbox(
        "Select Event",
        list(event_options.keys()),
        key="venue_event_select"
    )

    selected_event = event_options[selected_label]

    event_start = datetime.fromisoformat(selected_event["start_datetime"])
    event_end = datetime.fromisoformat(selected_event["end_datetime"])

    st.write("**Event Start:**", selected_event["start_datetime"])
    st.write("**Event End:**", selected_event["end_datetime"])

    if can_manage:

        st.markdown("### Request Venue Booking")

        rooms = fetch_all("""
            SELECT room_id, code, room_type, floor, capacity,
                   amenities, live_status
            FROM classrooms
            WHERE live_status = 'Available'
            ORDER BY code
        """)

        if not rooms:
            st.warning("No available rooms.")

        else:

            room_options = {
                f"{room['code']} - {room['room_type']} (Capacity: {room['capacity']})":
                dict(room)
                for room in rooms
            }

            with st.form(key=f"venue_booking_form_{selected_event['event_id']}"):

                selected_room_label = st.selectbox(
                    "Select Venue",
                    list(room_options.keys())
                )

                booking_date = st.date_input(
                    "Booking Date",
                    value=event_start.date(),
                    key=f"venue_date_{selected_event['event_id']}"
                )

                booking_start = st.time_input(
                    "Booking Start Time",
                    value=event_start.time().replace(second=0, microsecond=0),
                    key=f"venue_start_{selected_event['event_id']}"
                )

                booking_end = st.time_input(
                    "Booking End Time",
                    value=event_end.time().replace(second=0, microsecond=0),
                    key=f"venue_end_{selected_event['event_id']}"
                )

                submitted = st.form_submit_button(
                    "Submit Venue Booking",
                    type="primary"
                )

            if submitted:

                selected_room = room_options[selected_room_label]

                start_datetime = datetime.combine(booking_date, booking_start)
                end_datetime = datetime.combine(booking_date, booking_end)

                errors = []

                if end_datetime <= start_datetime:
                    errors.append("Booking end time must be after start time.")

                if start_datetime < event_start or end_datetime > event_end:
                    errors.append("Booking must be within the event start and end times.")

                if errors:
                    for error in errors:
                        st.error(error)

                else:

                    conflicts = fetch_all("""
                        SELECT booking_id
                        FROM venue_bookings
                        WHERE room_id = ?
                        AND booking_status IN ('Pending', 'Confirmed')
                        AND start_datetime < ?
                        AND end_datetime > ?
                    """, (
                        selected_room["room_id"],
                        end_datetime.isoformat(timespec="minutes"),
                        start_datetime.isoformat(timespec="minutes")
                    ))

                    if conflicts:
                        st.error(
                            "This venue already has a pending or confirmed booking during this time."
                        )

                    else:

                        try:

                            execute_write("""
                                INSERT INTO venue_bookings (
                                    event_id,
                                    room_id,
                                    start_datetime,
                                    end_datetime,
                                    booking_status
                                )
                                VALUES (?, ?, ?, ?, 'Pending')
                            """, (
                                selected_event["event_id"],
                                selected_room["room_id"],
                                start_datetime.isoformat(timespec="minutes"),
                                end_datetime.isoformat(timespec="minutes")
                            ))

                            st.success("Venue booking request submitted successfully!")
                            st.info("Waiting for Campus Administrator or HOD confirmation.")
                            st.rerun()

                        except Exception as exc:
                            st.error(f"Booking failed: {exc}")

    st.divider()
    st.markdown("### Venue Booking Requests")

    if can_approve_booking:

        bookings = fetch_all("""
            SELECT
                b.booking_id,
                e.title AS event_title,
                c.code AS room_code,
                c.room_type,
                b.start_datetime,
                b.end_datetime,
                b.booking_status
            FROM venue_bookings b
            JOIN events e ON b.event_id = e.event_id
            JOIN classrooms c ON b.room_id = c.room_id
            ORDER BY b.booking_id DESC
        """)

    else:

        bookings = fetch_all("""
            SELECT
                b.booking_id,
                e.title AS event_title,
                c.code AS room_code,
                c.room_type,
                b.start_datetime,
                b.end_datetime,
                b.booking_status
            FROM venue_bookings b
            JOIN events e ON b.event_id = e.event_id
            JOIN classrooms c ON b.room_id = c.room_id
            WHERE b.event_id = ?
            ORDER BY b.booking_id DESC
        """, (selected_event["event_id"],))

    if not bookings:
        st.info("No venue booking requests available.")

    else:

        booking_data = [
            {
                "Booking ID": b["booking_id"],
                "Event": b["event_title"],
                "Venue": b["room_code"],
                "Room Type": b["room_type"],
                "Start": b["start_datetime"],
                "End": b["end_datetime"],
                "Status": b["booking_status"]
            }
            for b in bookings
        ]

        st.dataframe(
            booking_data,
            use_container_width=True,
            hide_index=True
        )

    if can_approve_booking and bookings:

        pending_bookings = [
            b for b in bookings
            if b["booking_status"] == "Pending"
        ]

        if pending_bookings:

            st.markdown("### Manage Booking Requests")

            booking_options = {
                f"Booking {b['booking_id']} - {b['event_title']} - {b['room_code']}":
                b["booking_id"]
                for b in pending_bookings
            }

            selected_booking = st.selectbox(
                "Select Pending Booking",
                list(booking_options.keys()),
                key="manage_venue_booking"
            )

            booking_id = booking_options[selected_booking]

            col1, col2 = st.columns(2)

            with col1:

                if st.button(
                    "Confirm Booking",
                    type="primary",
                    key="confirm_venue_booking"
                ):

                    execute_write("""
                        UPDATE venue_bookings
                        SET booking_status = 'Confirmed'
                        WHERE booking_id = ?
                        AND booking_status = 'Pending'
                    """, (booking_id,))

                    st.success("Venue booking confirmed!")
                    st.rerun()

            with col2:

                if st.button(
                    "Reject Booking",
                    key="reject_venue_booking"
                ):

                    execute_write("""
                        UPDATE venue_bookings
                        SET booking_status = 'Rejected'
                        WHERE booking_id = ?
                        AND booking_status = 'Pending'
                    """, (booking_id,))

                    st.warning("Venue booking rejected.")
                    st.rerun()


# ==================================================
# 7. QR ATTENDANCE
# ==================================================

def qr_attendance_page(role):

    st.subheader("QR-based Attendance")

    events = fetch_all("""
        SELECT event_id, title
        FROM events
        WHERE status = 'Approved'
        ORDER BY start_datetime DESC
    """)

    if not events:
        st.info("No approved events available.")
        return

    opts = {
        f"{r['title']} (#{r['event_id']})": r['event_id']
        for r in events
    }

    label = st.selectbox("Event", list(opts), key="attendance_event")
    event_id = opts[label]

    regs = fetch_all("""
        SELECT registration_id, participant_name, email, qr_token
        FROM event_registrations
        WHERE event_id = ?
        AND registration_status != 'Cancelled'
        ORDER BY participant_name
    """, (event_id,))

    if not regs:
        st.info("No registered participants.")
        return

    st.caption(
        "Show the participant's QR code, scan it with a QR reader, "
        "then enter the decoded token below."
    )

    participant_options = {
        f"{r['participant_name']} — {r['email']}": r
        for r in regs
    }

    selected_participant_label = st.selectbox(
        "Preview participant QR",
        list(participant_options),
        key="attendance_qr_preview"
    )

    selected_participant = participant_options[selected_participant_label]

    qr_image = qrcode.make(selected_participant["qr_token"])
    qr_buffer = io.BytesIO()
    qr_image.save(qr_buffer, format="PNG")

    st.image(
        qr_buffer.getvalue(),
        width=180,
        caption="Registration QR code"
    )

    token = st.text_input("Scanned QR token")

    if st.button("Mark Attendance", type="primary"):

        match = next(
            (r for r in regs if r["qr_token"] == token.strip()),
            None
        )

        if not match:
            st.error("Token not found for this event.")

        else:

            existing = fetch_all("""
                SELECT attendance_id
                FROM event_attendance
                WHERE registration_id = ?
            """, (match["registration_id"],))

            if existing:
                st.warning(
                    "Attendance was already recorded for this participant."
                )

            else:

                execute_write("""
                    INSERT INTO event_attendance (
                        registration_id,
                        attendance_status,
                        checked_in_at
                    )
                    VALUES (?, 'Present', CURRENT_TIMESTAMP)
                """, (match["registration_id"],))

                st.success(
                    f"Attendance marked for {match['participant_name']}."
                )
                st.rerun()

    attendance = fetch_all("""
        SELECT
            r.participant_name,
            r.email,
            a.attendance_status,
            a.checked_in_at
        FROM event_registrations r
        LEFT JOIN event_attendance a
        ON a.registration_id = r.registration_id
        WHERE r.event_id = ?
    """, (event_id,))

    st.dataframe(
        [dict(r) for r in attendance],
        use_container_width=True,
        hide_index=True
    )


# ==================================================
# 8. EVENT NOTIFICATIONS
# ==================================================

def event_notifications_page(role):

    st.subheader("Event Notifications")

    staff_roles = [
        "Campus Administrator",
        "Event Coordinator",
        "HOD"
    ]

    # STUDENT VIEW
    if role not in staff_roles:

        email_lookup = st.text_input(
            "Enter your registered email to view notifications"
        )

        if email_lookup.strip():

            messages = fetch_all("""
                SELECT
                    e.title,
                    n.message,
                    n.notification_type,
                    n.sent_at
                FROM event_notifications n
                JOIN events e ON e.event_id = n.event_id
                WHERE lower(n.recipient_email) = lower(?)
                ORDER BY n.notification_id DESC
            """, (email_lookup.strip(),))

            if messages:

                for item in messages:

                    st.info(
                        f"{item['title']} · {item['notification_type']}\n\n"
                        f"{item['message']}"
                    )

            else:
                st.info("No notifications found for this email.")

        return

    # STAFF AND HOD NOTIFICATION MANAGEMENT

    events = fetch_all("""
        SELECT event_id, title
        FROM events
        ORDER BY start_datetime DESC
    """)

    if not events:
        st.info("No events available.")
        return

    opts = {
        f"{r['title']} (#{r['event_id']})": r['event_id']
        for r in events
    }

    label = st.selectbox(
        "Event",
        list(opts),
        key="notification_event"
    )

    event_id = opts[label]

    with st.form("event_notification_form"):

        message = st.text_area("Notification message *")

        kind = st.selectbox(
            "Type",
            [
                "General",
                "Schedule Change",
                "Reminder",
                "Venue Update"
            ]
        )

        send = st.form_submit_button(
            "Create In-app Notification"
        )

    if send:

        if not message.strip():
            st.error("Enter a message.")

        else:

            recipients = fetch_all("""
                SELECT email
                FROM event_registrations
                WHERE event_id = ?
                AND registration_status != 'Cancelled'
            """, (event_id,))

            for recipient in recipients:

                execute_write("""
                    INSERT INTO event_notifications (
                        event_id,
                        recipient_email,
                        message,
                        notification_type,
                        sent_at,
                        delivery_status
                    )
                    VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP, 'Sent')
                """, (
                    event_id,
                    recipient["email"],
                    message.strip(),
                    kind
                ))

            st.success(
                f"In-app notification recorded for "
                f"{len(recipients)} registered participant(s)."
            )

    notes = fetch_all("""
        SELECT
            recipient_email,
            message,
            notification_type,
            sent_at,
            delivery_status
        FROM event_notifications
        WHERE event_id = ?
        ORDER BY notification_id DESC
    """, (event_id,))

    if notes:

        st.markdown("### Notification History")

        st.dataframe(
            [dict(n) for n in notes],
            use_container_width=True,
            hide_index=True
        )

    st.caption(
        "These are in-app database notifications, not SMS or email delivery."
    )


# ==================================================
# 9. EVENT FEEDBACK
# ==================================================

def event_feedback_page(role):

    st.subheader("Event Feedback")

    events = fetch_all("""
        SELECT event_id, title
        FROM events
        WHERE status IN ('Approved', 'Completed')
        ORDER BY start_datetime DESC
    """)

    if not events:
        st.info("No approved events available.")
        return

    opts = {
        f"{r['title']} (#{r['event_id']})": r['event_id']
        for r in events
    }

    label = st.selectbox(
        "Event",
        list(opts),
        key="feedback_event"
    )

    event_id = opts[label]

    # STUDENT FEEDBACK SUBMISSION

    if role == "Student":

        with st.form("event_feedback_form"):

            email = st.text_input("Registered email address")
            rating = st.slider("Rating", 1, 5, 5)
            comments = st.text_area("Comments")

            submit = st.form_submit_button("Submit Feedback")

        if submit:

            reg = fetch_all("""
                SELECT registration_id
                FROM event_registrations
                WHERE event_id = ?
                AND lower(email) = lower(?)
            """, (event_id, email.strip()))

            if not reg:
                st.error(
                    "No registration found for this email and event."
                )

            else:

                try:

                    execute_write("""
                        INSERT INTO event_feedback (
                            event_id,
                            registration_id,
                            rating,
                            comments
                        )
                        VALUES (?, ?, ?, ?)
                    """, (
                        event_id,
                        reg[0]["registration_id"],
                        rating,
                        comments.strip()
                    ))

                    st.success("Thank you. Feedback submitted.")

                except Exception:
                    st.warning(
                        "Feedback has already been submitted for this registration."
                    )

    # STAFF AND HOD FEEDBACK VIEW

    if role in [
        "Campus Administrator",
        "Event Coordinator",
        "HOD"
    ]:

        feedback = fetch_all("""
            SELECT
                r.participant_name,
                r.email,
                f.rating,
                f.comments,
                f.submitted_at
            FROM event_feedback f
            JOIN event_registrations r
            ON r.registration_id = f.registration_id
            WHERE f.event_id = ?
            ORDER BY f.submitted_at DESC
        """, (event_id,))

        if feedback:

            st.markdown("### Participant Feedback")

            st.dataframe(
                [dict(x) for x in feedback],
                use_container_width=True,
                hide_index=True
            )

            average = sum(
                int(item["rating"]) for item in feedback
            ) / len(feedback)

            st.metric(
                "Average Event Rating",
                f"{average:.1f} / 5"
            )

        else:
            st.info("No feedback submitted for this event yet.")


# ==================================================
# 10. CERTIFICATE GENERATION
# ==================================================

def certificate_generation_page(role):

    st.subheader("Certificate Generation")

    if role not in (
        "Campus Administrator",
        "Event Coordinator",
        "HOD"
    ):
        st.warning(
            "Only event management staff can generate certificates."
        )
        return

    events = fetch_all("""
        SELECT event_id, title, status
        FROM events
        ORDER BY start_datetime DESC
    """)

    if not events:
        st.info("No events available.")
        return

    opts = {
        f"{r['title']} (#{r['event_id']}) — {r['status']}":
        r['event_id']
        for r in events
    }

    label = st.selectbox(
        "Event",
        list(opts),
        key="certificate_event"
    )

    event_id = opts[label]

    present = fetch_all("""
        SELECT
            r.registration_id,
            r.participant_name,
            e.title
        FROM event_registrations r
        JOIN events e ON e.event_id = r.event_id
        JOIN event_attendance a
        ON a.registration_id = r.registration_id
        WHERE r.event_id = ?
        AND a.attendance_status = 'Present'
        ORDER BY r.participant_name
    """, (event_id,))

    if not present:
        st.info(
            "No participants marked Present. Record attendance first."
        )
        return

    st.write(f"Eligible participants: {len(present)}")

    for participant in present:

        code_row = fetch_all("""
            SELECT certificate_code
            FROM event_certificates
            WHERE registration_id = ?
        """, (participant["registration_id"],))

        if code_row:

            code = code_row[0]["certificate_code"]

        else:

            code = "CAMPUS-" + uuid.uuid4().hex[:10].upper()

            execute_write("""
                INSERT INTO event_certificates (
                    registration_id,
                    certificate_code
                )
                VALUES (?, ?)
            """, (
                participant["registration_id"],
                code
            ))

        html = f"""<!doctype html>
<html>
<head>
<meta charset='utf-8'>
<title>Certificate</title>
<style>
body {{
    font-family: Georgia, serif;
    text-align: center;
    border: 12px double #345;
    padding: 55px;
    margin: 30px;
}}
h1 {{
    font-size: 38px;
    color: #234;
}}
.name {{
    font-size: 30px;
    font-weight: bold;
    margin: 35px;
}}
</style>
</head>
<body>
<h1>Certificate of Participation</h1>
<p>This certificate is proudly presented to</p>
<div class='name'>{participant['participant_name']}</div>
<p>for participating in <b>{participant['title']}</b>.</p>
<p>Certificate ID: {code}</p>
<p>Campus Operations Management System</p>
</body>
</html>"""

        st.download_button(
            f"Download — {participant['participant_name']}",
            html,
            file_name=(
                f"certificate_{participant['registration_id']}.html"
            ),
            mime="text/html",
            key=f"certificate_download_{participant['registration_id']}"
        )


# ==================================================
# 11. MAIN EVENT MANAGEMENT NAVIGATION
# ==================================================

def render_event_management(role):

    st.title("College Event Management")

    # CAMPUS ADMINISTRATOR

    if role == "Campus Administrator":

        tabs = st.tabs([
            "Create Event",
            "Participant Management",
            "Event Scheduling",
            "Venue Booking",
            "QR Attendance",
            "Notifications",
            "Feedback",
            "Certificates"
        ])

        with tabs[0]:
            create_event_page(role)

        with tabs[1]:
            participant_management_page(role)

        with tabs[2]:
            event_scheduling_page(role)

        with tabs[3]:
            venue_booking_page(role)

        with tabs[4]:
            qr_attendance_page(role)

        with tabs[5]:
            event_notifications_page(role)

        with tabs[6]:
            event_feedback_page(role)

        with tabs[7]:
            certificate_generation_page(role)

    # HOD - FULL EVENT MANAGEMENT

    elif role == "HOD":

        tabs = st.tabs([
            "Event Approval",
            "Online Registration",
            "Participant Management",
            "Event Scheduling",
            "Venue Booking",
            "QR Attendance",
            "Notifications",
            "Feedback",
            "Certificates"
        ])

        with tabs[0]:
            event_approval_page(role)

        with tabs[1]:
            online_registration_page(role)

        with tabs[2]:
            participant_management_page(role)

        with tabs[3]:
            event_scheduling_page(role)

        with tabs[4]:
            venue_booking_page(role)

        with tabs[5]:
            qr_attendance_page(role)

        with tabs[6]:
            event_notifications_page(role)

        with tabs[7]:
            event_feedback_page(role)

        with tabs[8]:
            certificate_generation_page(role)

    # EVENT COORDINATOR

    elif role == "Event Coordinator":

        tabs = st.tabs([
            "Create Event",
            "Online Registration",
            "Participant Management",
            "Event Scheduling",
            "Venue Booking",
            "QR Attendance",
            "Notifications",
            "Feedback",
            "Certificates"
        ])

        with tabs[0]:
            create_event_page(role)

        with tabs[1]:
            online_registration_page(role)

        with tabs[2]:
            participant_management_page(role)

        with tabs[3]:
            event_scheduling_page(role)

        with tabs[4]:
            venue_booking_page(role)

        with tabs[5]:
            qr_attendance_page(role)

        with tabs[6]:
            event_notifications_page(role)

        with tabs[7]:
            event_feedback_page(role)

        with tabs[8]:
            certificate_generation_page(role)

    # STUDENT

    elif role == "Student":

        tabs = st.tabs([
            "Online Registration",
            "Event Schedule",
            "Notifications",
            "Feedback"
        ])

        with tabs[0]:
            online_registration_page(role)

        with tabs[1]:
            event_scheduling_page(role)

        with tabs[2]:
            event_notifications_page(role)

        with tabs[3]:
            event_feedback_page(role)

    else:

        st.warning(
            "You are not authorized to access College Event Management."
        )

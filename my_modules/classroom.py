
import sqlite3
import streamlit as st
import csv
import io
from database import fetch_all, execute_write

STATUSES = ["Available", "Occupied", "Unavailable"]

AMENITY_OPTIONS = [
    "Smart board",
    "Projector",
    "Wi-Fi",
    "Air conditioning",
    "Whiteboard",
    "Computer systems"
]


def _can_manage(role):
    return role == "Campus Administrator"


def _get_rooms(search="", room_type="All", status="All", floor="All"):
    sql = """
        SELECT room_id, code, room_type, floor, capacity, amenities, live_status
        FROM classrooms
        WHERE (
            code LIKE ? OR floor LIKE ? OR amenities LIKE ?
            OR room_type LIKE ?
        )
    """
    term = f"%{search.strip()}%"
    params = [term, term, term, term]

    if room_type != "All":
        sql += " AND room_type = ?"
        params.append(room_type)

    if status != "All":
        sql += " AND live_status = ?"
        params.append(status)

    if floor != "All":
        sql += " AND floor = ?"
        params.append(floor)

    sql += " ORDER BY code COLLATE NOCASE"
    return fetch_all(sql, params)


def _validate(code, room_type, floor, capacity):
    errors = []

    if not code.strip():
        errors.append("Room code is required.")

    if not room_type.strip():
        errors.append("Room type is required.")

    if not floor.strip():
        errors.append("Floor is required.")

    try:
        if int(capacity) <= 0:
            errors.append("Seating capacity must be greater than zero.")
    except (TypeError, ValueError):
        errors.append("Seating capacity must be a whole number.")

    return errors


def _save_room(room_id, code, room_type, floor, capacity, amenities, status):
    amenities_text = ", ".join(amenities)

    if room_id is None:
        execute_write("""
            INSERT INTO classrooms
                (code, room_type, floor, capacity, amenities, live_status)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            code.strip(),
            room_type.strip(),
            floor.strip(),
            int(capacity),
            amenities_text,
            status
        ))
    else:
        execute_write("""
            UPDATE classrooms
            SET code = ?, room_type = ?, floor = ?, capacity = ?,
                amenities = ?, live_status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE room_id = ?
        """, (
            code.strip(),
            room_type.strip(),
            floor.strip(),
            int(capacity),
            amenities_text,
            status,
            int(room_id)
        ))


def _delete_room(room_id):
    execute_write(
        "DELETE FROM classrooms WHERE room_id = ?",
        (int(room_id),)
    )


def _room_form(existing=None, form_key="classroom_editor_new"):
    existing = dict(existing) if existing is not None else None

    title = "Edit room information" if existing else "Add a room"

    with st.form(form_key, clear_on_submit=True):
        st.subheader(title)

        code = st.text_input(
            "Room code *",
            value=existing["code"] if existing else "",
            placeholder="Example: AUD-101"
        )

        room_type = st.text_input(
            "Room type *",
            value=existing["room_type"] if existing else "",
            placeholder="Example: Auditorium, Seminar Hall, Library"
        )

        floor = st.text_input(
            "Floor *",
            value=existing["floor"] if existing else "",
            placeholder="Example: Ground Floor"
        )

        capacity = st.number_input(
            "Seating capacity *",
            min_value=1,
            max_value=5000,
            step=1,
            value=int(existing["capacity"]) if existing else 30
        )

        selected_existing = [
            item.strip()
            for item in existing["amenities"].split(",")
            if item.strip()
        ] if existing else []

        amenities = st.multiselect(
            "Amenities",
            AMENITY_OPTIONS,
            default=[
                a for a in selected_existing
                if a in AMENITY_OPTIONS
            ]
        )

        status = st.selectbox(
            "Live availability",
            STATUSES,
            index=STATUSES.index(existing["live_status"])
            if existing and existing["live_status"] in STATUSES else 0
        )

        submitted = st.form_submit_button(
            "Save room",
            type="primary"
        )

    if submitted:
        errors = _validate(code, room_type, floor, capacity)

        if errors:
            for error in errors:
                st.error(error)
        else:
            try:
                _save_room(
                    existing["room_id"] if existing else None,
                    code,
                    room_type,
                    floor,
                    capacity,
                    amenities,
                    status
                )

                st.success("Room information saved successfully.")
                st.rerun()

            except sqlite3.IntegrityError:
                st.error(
                    "That room code already exists. Please use a unique room code."
                )

            except (sqlite3.Error, ValueError) as exc:
                st.error(f"Could not save room: {exc}")


def render_classroom(role):
    st.title("Classroom Information")

    st.write(
        "Search the campus room directory and view room facilities "
        "and availability."
    )

    summary = fetch_all("""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN live_status = 'Available' THEN 1 ELSE 0 END) AS available,
            SUM(CASE WHEN live_status = 'Occupied' THEN 1 ELSE 0 END) AS occupied,
            SUM(CASE WHEN live_status = 'Unavailable' THEN 1 ELSE 0 END) AS unavailable
        FROM classrooms
    """)[0]

    st.subheader("Room Dashboard")

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        st.metric("Total Rooms", summary["total"] or 0)

    with c2:
        st.metric("Available", summary["available"] or 0)

    with c3:
        st.metric("Occupied", summary["occupied"] or 0)

    with c4:
        st.metric("Unavailable", summary["unavailable"] or 0)

    st.divider()

    st.subheader("Room Availability Overview")

    chart_data = {
        "Status": ["Available", "Occupied", "Unavailable"],
        "Rooms": [
            summary["available"] or 0,
            summary["occupied"] or 0,
            summary["unavailable"] or 0
        ]
    }

    st.bar_chart(
        chart_data,
        x="Status",
        y="Rooms",
        color="#16A34A"
    )

    can_manage = _can_manage(role)

    if can_manage:
        with st.expander("Add a room", expanded=False):
            _room_form()

    all_floors = fetch_all(
        "SELECT DISTINCT floor FROM classrooms ORDER BY floor COLLATE NOCASE"
    )

    floor_options = ["All"] + [
        row["floor"] for row in all_floors
    ]

    all_room_types = fetch_all("""
        SELECT DISTINCT room_type
        FROM classrooms
        WHERE room_type IS NOT NULL AND TRIM(room_type) != ''
        ORDER BY room_type COLLATE NOCASE
    """)

    room_type_options = ["All"] + [
        row["room_type"] for row in all_room_types
    ]

    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])

    with c1:
        search = st.text_input(
            "Search",
            placeholder="Search room code, type, floor or amenity"
        )

    with c2:
        room_type = st.selectbox(
            "Room type",
            room_type_options
        )

    with c3:
        status = st.selectbox(
            "Availability",
            ["All"] + STATUSES
        )

    with c4:
        floor = st.selectbox(
            "Floor",
            floor_options
        )

    rooms = _get_rooms(search, room_type, status, floor)

    st.caption(f"{len(rooms)} matching room(s)")

    if not rooms:
        st.info(
            "No rooms found. An authorized Campus Administrator can add the first room."
        )
        return

    st.subheader("Room Report")

    report_data = io.StringIO()

    fieldnames = [
        "room_id",
        "code",
        "room_type",
        "floor",
        "capacity",
        "amenities",
        "live_status"
    ]

    writer = csv.DictWriter(
        report_data,
        fieldnames=fieldnames
    )

    writer.writeheader()

    for room in rooms:
        writer.writerow(dict(room))

    st.download_button(
        label="Download Room Report (CSV)",
        data=report_data.getvalue().encode("utf-8-sig"),
        file_name="room_report.csv",
        mime="text/csv"
    )

    for room in rooms:
        with st.container(border=True):
            left, right = st.columns([4, 1])

            with left:
                st.subheader(
                    f"{room['code']} — {room['room_type']}"
                )

                st.write(
                    f"**Floor:** {room['floor']} | "
                    f"**Capacity:** {room['capacity']}"
                )

                st.write(
                    f"**Amenities:** {room['amenities'] or 'Not specified'}"
                )

            with right:
                color = {
                    "Available": "green",
                    "Occupied": "orange",
                    "Unavailable": "red"
                }.get(room["live_status"], "gray")

                st.markdown(
                    f":{color}[**{room['live_status']}**]"
                )

            if can_manage:
                col_edit, col_delete = st.columns(2)

                with col_edit:
                    with st.popover("Edit"):
                        _room_form(
                            room,
                            form_key=f"classroom_editor_edit_{room['room_id']}"
                        )

                with col_delete:
                    with st.popover("Delete"):
                        st.warning(
                            f"Are you sure you want to delete {room['code']}?"
                        )

                        st.caption(
                            "This action cannot be undone."
                        )

                        if st.button(
                            "Confirm Delete",
                            key=f"delete_room_{room['room_id']}",
                            type="primary"
                        ):
                            try:
                                _delete_room(room["room_id"])

                                st.success(
                                    f"{room['code']} deleted successfully!"
                                )

                                st.rerun()

                            except sqlite3.IntegrityError:
                                st.error(
                                    "Cannot delete this room because related records exist."
                                )

                            except sqlite3.Error as exc:
                                st.error(f"Delete failed: {exc}")

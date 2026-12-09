
import streamlit as st
import qrcode
import uuid
import threading
import zxingcpp
import av

from datetime import datetime
from streamlit_webrtc import webrtc_streamer, VideoProcessorBase
from database import get_connection


# ==================================================
# DATABASE SETUP
# ==================================================

def current_time():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def setup_gate_pass_tables():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS gate_passes (
                pass_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                student_name TEXT NOT NULL,
                reason TEXT,
                destination TEXT,
                request_time TEXT,
                expected_return TEXT,
                status TEXT DEFAULT 'Pending Staff',
                approved_by TEXT,
                approved_at TEXT,
                qr_token TEXT,
                exit_time TEXT,
                return_time TEXT,
                exit_lat REAL,
                exit_lon REAL,
                return_lat REAL,
                return_lon REAL,
                staff_status TEXT DEFAULT 'Pending',
                staff_approved_by TEXT,
                staff_approved_at TEXT,
                hod_status TEXT DEFAULT 'Pending',
                hod_approved_by TEXT,
                hod_approved_at TEXT,
                security_accepted_at TEXT,
                location_sharing INTEGER DEFAULT 0,
                last_lat REAL,
                last_lon REAL,
                last_location_at TEXT,
                tracking_status TEXT DEFAULT 'Not Started'
            )
        """)

        existing = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(gate_passes)"
            ).fetchall()
        }

        columns = {
            "approved_by": "TEXT",
            "approved_at": "TEXT",
            "qr_token": "TEXT",
            "exit_time": "TEXT",
            "return_time": "TEXT",
            "exit_lat": "REAL",
            "exit_lon": "REAL",
            "return_lat": "REAL",
            "return_lon": "REAL",
            "staff_status": "TEXT DEFAULT 'Pending'",
            "staff_approved_by": "TEXT",
            "staff_approved_at": "TEXT",
            "hod_status": "TEXT DEFAULT 'Pending'",
            "hod_approved_by": "TEXT",
            "hod_approved_at": "TEXT",
            "security_accepted_at": "TEXT",
            "location_sharing": "INTEGER DEFAULT 0",
            "last_lat": "REAL",
            "last_lon": "REAL",
            "last_location_at": "TEXT",
            "tracking_status": "TEXT DEFAULT 'Not Started'"
        }

        for name, definition in columns.items():
            if name not in existing:
                conn.execute(
                    f"ALTER TABLE gate_passes ADD COLUMN {name} {definition}"
                )

        conn.execute("""
            CREATE TABLE IF NOT EXISTS gate_pass_locations (
                location_id INTEGER PRIMARY KEY AUTOINCREMENT,
                pass_id INTEGER NOT NULL,
                latitude REAL,
                longitude REAL,
                accuracy REAL,
                recorded_at TEXT,
                FOREIGN KEY(pass_id) REFERENCES gate_passes(pass_id)
            )
        """)


# ==================================================
# DATABASE HELPERS
# ==================================================

def get_students():

    with get_connection() as conn:
        return conn.execute("""
            SELECT student_id, student_name
            FROM latecomer_students
            ORDER BY student_name
        """).fetchall()


def get_passes():

    with get_connection() as conn:
        return conn.execute("""
            SELECT *
            FROM gate_passes
            ORDER BY pass_id DESC
        """).fetchall()


def get_pass(pass_id):

    with get_connection() as conn:
        return conn.execute("""
            SELECT *
            FROM gate_passes
            WHERE pass_id = ?
        """, (pass_id,)).fetchone()


def get_pass_by_token(token):

    with get_connection() as conn:
        return conn.execute("""
            SELECT *
            FROM gate_passes
            WHERE qr_token = ?
        """, (token,)).fetchone()


# ==================================================
# QR GENERATION
# ==================================================

def make_qr(token):

    qr = qrcode.QRCode(
        version=1,
        box_size=8,
        border=4
    )

    qr.add_data(token)
    qr.make(fit=True)

    pil_image = qr.make_image(
        fill_color="black",
        back_color="white"
    ).get_image().convert("RGB")

    return pil_image


def show_qr_details(row):

    token = row["qr_token"]

    if not token:
        st.warning("QR token has not been generated yet.")
        return

    st.markdown("#### Your Approved QR Code")

    qr_image = make_qr(token)

    st.image(qr_image, width=250)

    st.markdown("**QR Token:**")
    st.code(token, language="text")

    st.caption(
        "Show this QR code to Security at the campus gate. "
        "Keep the token private."
    )


# ==================================================
# PASS DETAILS
# ==================================================

def show_pass_details(row):

    st.write("**Pass ID:**", row["pass_id"])
    st.write("**Student:**", row["student_name"])
    st.write("**Roll Number:**", row["student_id"])
    st.write("**Reason:**", row["reason"])
    st.write("**Destination:**", row["destination"])
    st.write("**Expected Return:**", row["expected_return"])
    st.write("**Status:**", row["status"])
    st.write("**Staff Approval:**", row["staff_status"])
    st.write("**HOD Approval:**", row["hod_status"])


# ==================================================
# STUDENT LOCATION SHARING
# ==================================================

def render_student_location(row):

    pass_id = row["pass_id"]

    st.markdown("### Location Sharing")

    st.info(
        "Location sharing is optional and available only "
        "while your pass is Outside."
    )

    with get_connection() as conn:
        current = conn.execute("""
            SELECT location_sharing
            FROM gate_passes
            WHERE pass_id = ?
        """, (pass_id,)).fetchone()

    sharing = bool(current["location_sharing"]) if current else False

    if not sharing:

        if st.button(
            "Enable Location Sharing",
            key=f"enable_location_{pass_id}"
        ):

            with get_connection() as conn:
                conn.execute("""
                    UPDATE gate_passes
                    SET location_sharing = 1,
                        tracking_status = 'Active'
                    WHERE pass_id = ?
                      AND status = 'Outside'
                """, (pass_id,))

            st.rerun()

        return

    st.success("Location sharing is enabled.")

    if st.button(
        "Pause Location Sharing",
        key=f"pause_location_{pass_id}"
    ):

        with get_connection() as conn:
            conn.execute("""
                UPDATE gate_passes
                SET location_sharing = 0,
                    tracking_status = 'Paused',
                    last_lat = NULL,
                    last_lon = NULL,
                    last_location_at = NULL
                WHERE pass_id = ?
            """, (pass_id,))

            conn.execute("""
                DELETE FROM gate_pass_locations
                WHERE pass_id = ?
            """, (pass_id,))

        st.rerun()

    try:

        import streamlit_geolocation

        location = streamlit_geolocation.streamlit_geolocation()

        if location and location.get("latitude") is not None:

            lat = float(location["latitude"])
            lon = float(location["longitude"])
            accuracy = location.get("accuracy")
            now = current_time()

            with get_connection() as conn:

                conn.execute("""
                    UPDATE gate_passes
                    SET last_lat = ?,
                        last_lon = ?,
                        last_location_at = ?
                    WHERE pass_id = ?
                      AND status = 'Outside'
                      AND location_sharing = 1
                """, (lat, lon, now, pass_id))

                conn.execute("""
                    INSERT INTO gate_pass_locations
                    (pass_id, latitude, longitude, accuracy, recorded_at)
                    SELECT ?, ?, ?, ?, ?
                    WHERE EXISTS (
                        SELECT 1
                        FROM gate_passes
                        WHERE pass_id = ?
                          AND status = 'Outside'
                          AND location_sharing = 1
                    )
                """, (
                    pass_id,
                    lat,
                    lon,
                    accuracy,
                    now,
                    pass_id
                ))

            st.success("Location update received.")
            st.write("Latitude:", lat)
            st.write("Longitude:", lon)

        else:
            st.warning(
                "Allow location permission in your browser "
                "to share your location."
            )

    except Exception as e:
        st.error(f"Location error: {e}")


# ==================================================
# STUDENT PANEL
# ==================================================

def render_student_panel():

    st.subheader("Student Gate Pass")

    students = get_students()

    if not students:
        st.warning(
            "No students found. Ask the Campus Administrator "
            "to register students first."
        )
        return

    student_options = {
        f"{row['student_name']} ({row['student_id']})": row
        for row in students
    }

    selected = st.selectbox(
        "Select student record",
        list(student_options.keys())
    )

    student = student_options[selected]

    st.markdown("### Request a Gate Pass")

    with st.form("gate_pass_request_form"):

        reason = st.text_input("Reason for leaving campus")
        destination = st.text_input("Destination")

        expected_return = st.text_input(
            "Expected return date and time",
            placeholder="Example: 08-12-2026 05:30 PM"
        )

        submitted = st.form_submit_button("Submit Pass Request")

        if submitted:

            if (
                not reason.strip()
                or not destination.strip()
                or not expected_return.strip()
            ):
                st.error("Please complete all fields.")

            else:

                with get_connection() as conn:
                    conn.execute("""
                        INSERT INTO gate_passes (
                            student_id,
                            student_name,
                            reason,
                            destination,
                            request_time,
                            expected_return,
                            status,
                            staff_status,
                            hod_status
                        )
                        VALUES (?, ?, ?, ?, ?, ?,
                                'Pending Staff', 'Pending', 'Pending')
                    """, (
                        student["student_id"],
                        student["student_name"],
                        reason.strip(),
                        destination.strip(),
                        current_time(),
                        expected_return.strip()
                    ))

                st.success("Gate pass request submitted.")
                st.rerun()

    st.divider()
    st.markdown("### My Gate Pass History")

    my_passes = [
        row for row in get_passes()
        if row["student_id"] == student["student_id"]
    ]

    if not my_passes:
        st.info("No gate pass requests found.")
        return

    for row in my_passes:

        with st.expander(
            f"Pass #{row['pass_id']} — {row['status']}",
            expanded=True
        ):

            show_pass_details(row)

            if row["status"] in ["HOD Approved", "Outside"]:

                show_qr_details(row)

                if row["status"] == "Outside":
                    render_student_location(row)

            elif row["status"] == "Returned":
                st.success("Your return has been verified.")

            elif row["status"] == "Rejected":
                st.error("Your request was rejected.")

            elif row["status"] == "Pending Staff":
                st.info("Waiting for Faculty / Staff approval.")

            elif row["status"] == "Pending HOD":
                st.info("Staff approved. Waiting for HOD approval.")


# ==================================================
# STAFF APPROVAL PANEL
# ==================================================

def render_staff_panel():

    st.subheader("Faculty / Staff — First Approval")

    pending = [
        row for row in get_passes()
        if row["staff_status"] == "Pending"
        and row["status"] == "Pending Staff"
    ]

    if not pending:
        st.info("No pending Staff approvals.")
        return

    for row in pending:

        with st.expander(
            f"Pass #{row['pass_id']} — {row['student_name']}"
        ):

            show_pass_details(row)

            staff_name = st.text_input(
                "Staff name",
                key=f"staff_name_{row['pass_id']}"
            )

            col1, col2 = st.columns(2)

            with col1:

                if st.button(
                    "Approve",
                    key=f"staff_approve_{row['pass_id']}"
                ):

                    if not staff_name.strip():
                        st.error("Enter Staff name.")

                    else:

                        with get_connection() as conn:
                            conn.execute("""
                                UPDATE gate_passes
                                SET staff_status = 'Approved',
                                    staff_approved_by = ?,
                                    staff_approved_at = ?,
                                    status = 'Pending HOD'
                                WHERE pass_id = ?
                                  AND staff_status = 'Pending'
                                  AND status = 'Pending Staff'
                            """, (
                                staff_name.strip(),
                                current_time(),
                                row["pass_id"]
                            ))

                        st.success("Forwarded to HOD.")
                        st.rerun()

            with col2:

                if st.button(
                    "Reject",
                    key=f"staff_reject_{row['pass_id']}"
                ):

                    with get_connection() as conn:
                        conn.execute("""
                            UPDATE gate_passes
                            SET staff_status = 'Rejected',
                                status = 'Rejected'
                            WHERE pass_id = ?
                              AND staff_status = 'Pending'
                              AND status = 'Pending Staff'
                        """, (row["pass_id"],))

                    st.warning("Request rejected.")
                    st.rerun()


# ==================================================
# HOD APPROVAL PANEL
# ==================================================

def render_hod_panel():

    st.subheader("HOD — Final Approval")

    pending = [
        row for row in get_passes()
        if row["staff_status"] == "Approved"
        and row["hod_status"] == "Pending"
        and row["status"] == "Pending HOD"
    ]

    if not pending:
        st.info("No requests awaiting HOD approval.")
        return

    for row in pending:

        with st.expander(
            f"Pass #{row['pass_id']} — {row['student_name']}"
        ):

            show_pass_details(row)

            hod_name = st.text_input(
                "HOD name",
                key=f"hod_name_{row['pass_id']}"
            )

            col1, col2 = st.columns(2)

            with col1:

                if st.button(
                    "Final Approve",
                    key=f"hod_approve_{row['pass_id']}"
                ):

                    if not hod_name.strip():
                        st.error("Enter HOD name.")

                    else:

                        token = str(uuid.uuid4())

                        with get_connection() as conn:
                            conn.execute("""
                                UPDATE gate_passes
                                SET hod_status = 'Approved',
                                    hod_approved_by = ?,
                                    hod_approved_at = ?,
                                    status = 'HOD Approved',
                                    qr_token = ?,
                                    tracking_status = 'Not Started'
                                WHERE pass_id = ?
                                  AND staff_status = 'Approved'
                                  AND hod_status = 'Pending'
                                  AND status = 'Pending HOD'
                            """, (
                                hod_name.strip(),
                                current_time(),
                                token,
                                row["pass_id"]
                            ))

                        st.success(
                            "Final approval completed. QR generated."
                        )
                        st.rerun()

            with col2:

                if st.button(
                    "Reject",
                    key=f"hod_reject_{row['pass_id']}"
                ):

                    with get_connection() as conn:
                        conn.execute("""
                            UPDATE gate_passes
                            SET hod_status = 'Rejected',
                                status = 'Rejected'
                            WHERE pass_id = ?
                              AND staff_status = 'Approved'
                              AND hod_status = 'Pending'
                              AND status = 'Pending HOD'
                        """, (row["pass_id"],))

                    st.warning("Request rejected.")
                    st.rerun()


# ==================================================
# SECURITY CAMERA SCANNER
# ==================================================

_scanned_token = ""
_scan_lock = threading.Lock()


class GatePassQRProcessor(VideoProcessorBase):

    def recv(self, frame):

        global _scanned_token

        image = frame.to_ndarray(format="bgr24")

        try:

            results = zxingcpp.read_barcodes(image)

            for result in results:

                if result.text:

                    with _scan_lock:
                        _scanned_token = result.text

                    break

        except Exception:
            pass

        return av.VideoFrame.from_ndarray(
            image,
            format="bgr24"
        )


# ==================================================
# SECURITY LIVE LOCATION DISPLAY
# ==================================================

def render_security_locations():

    st.divider()
    st.subheader("📍 Student Live Location Monitoring")

    st.caption(
        "Only students who are outside campus and have "
        "voluntarily enabled location sharing appear here."
    )

    with get_connection() as conn:

        locations = conn.execute("""
            SELECT
                pass_id,
                student_id,
                student_name,
                destination,
                expected_return,
                last_lat,
                last_lon,
                last_location_at,
                tracking_status
            FROM gate_passes
            WHERE status = 'Outside'
              AND location_sharing = 1
            ORDER BY last_location_at DESC
        """).fetchall()

    if not locations:

        st.info(
            "No students are currently sharing their location."
        )
        return

    map_data = []

    for item in locations:

        with st.expander(
            f"{item['student_name']} — Pass #{item['pass_id']}",
            expanded=True
        ):

            st.write("**Student ID:**", item["student_id"])
            st.write("**Destination:**", item["destination"])
            st.write("**Expected Return:**", item["expected_return"])
            st.write("**Tracking Status:**", item["tracking_status"])

            if (
                item["last_lat"] is None
                or item["last_lon"] is None
            ):

                st.warning(
                    "Sharing is enabled, but the student has not "
                    "submitted a GPS location yet."
                )

                continue

            latitude = float(item["last_lat"])
            longitude = float(item["last_lon"])

            st.write("**Last Updated:**", item["last_location_at"])
            st.write("**Latitude:**", latitude)
            st.write("**Longitude:**", longitude)

            maps_url = (
                f"https://www.google.com/maps?q={latitude},{longitude}"
            )

            st.markdown(
                f"[📍 Open Student Location in Google Maps]({maps_url})"
            )

            map_data.append({
                "latitude": latitude,
                "longitude": longitude
            })

    if map_data:

        st.subheader("Student Location Map")
        st.map(map_data)


# ==================================================
# SECURITY PANEL
# ==================================================

def render_security_panel():

    global _scanned_token

    st.subheader("Security — Gate Pass Verification")

    st.write(
        "Scan the approved QR code or enter its token manually."
    )

    webrtc_streamer(
        key="gate_pass_qr_scanner",
        video_processor_factory=GatePassQRProcessor,
        media_stream_constraints={
            "video": True,
            "audio": False
        },
        async_processing=True
    )

    with _scan_lock:
        camera_token = _scanned_token

    if camera_token:
        st.success("QR code detected.")
        st.code(camera_token)

    manual_token = st.text_input(
        "QR token",
        value=camera_token,
        key="gate_manual_token"
    )

    if st.button("Verify Gate Pass"):

        token = manual_token.strip()

        if not token:

            st.error("Scan or enter a token first.")

        else:

            row = get_pass_by_token(token)

            if not row:

                st.error("Invalid QR token.")

            elif row["status"] not in ["HOD Approved", "Outside"]:

                st.error("This pass is not approved for exit.")

            else:

                st.session_state["verified_gate_pass_id"] = row["pass_id"]
                st.success("Valid approved gate pass.")
                st.rerun()

    # Always show location monitoring,
    # even when no QR pass has been verified.

    pass_id = st.session_state.get("verified_gate_pass_id")

    if not pass_id:

        render_security_locations()
        return

    row = get_pass(pass_id)

    if not row:

        st.session_state.pop("verified_gate_pass_id", None)
        render_security_locations()
        return

    st.divider()
    st.markdown("### Verified Pass")

    show_pass_details(row)

    if row["status"] == "HOD Approved":

        if st.button(
            "Accept Exit — Student Leaving Campus",
            key=f"accept_exit_{pass_id}"
        ):

            with get_connection() as conn:

                conn.execute("""
                    UPDATE gate_passes
                    SET status = 'Outside',
                        security_accepted_at = ?,
                        exit_time = ?
                    WHERE pass_id = ?
                      AND status = 'HOD Approved'
                """, (
                    current_time(),
                    current_time(),
                    pass_id
                ))

            st.success("Student exit recorded.")
            st.rerun()

    elif row["status"] == "Outside":

        st.info(
            "Student is currently marked as outside campus."
        )

        if st.button(
            "Verify Return — Student Back on Campus",
            key=f"verify_return_{pass_id}"
        ):

            with get_connection() as conn:

                conn.execute("""
                    UPDATE gate_passes
                    SET status = 'Returned',
                        return_time = ?,
                        location_sharing = 0,
                        tracking_status = 'Stopped',
                        last_lat = NULL,
                        last_lon = NULL,
                        last_location_at = NULL
                    WHERE pass_id = ?
                      AND status = 'Outside'
                """, (
                    current_time(),
                    pass_id
                ))

                conn.execute("""
                    DELETE FROM gate_pass_locations
                    WHERE pass_id = ?
                """, (pass_id,))

            st.success(
                "Return verified. Location sharing stopped."
            )

            st.session_state.pop(
                "verified_gate_pass_id",
                None
            )

            st.rerun()

    elif row["status"] == "Returned":

        st.success("This student has already returned.")

    # Show location monitoring after pass details too.

    render_security_locations()


# ==================================================
# MAIN ROLE DISPATCH
# ==================================================

def render_gate_pass(role):

    setup_gate_pass_tables()

    st.title("GPS Gate Pass Management")

    if role == "Student":

        render_student_panel()

    elif role == "Faculty / Staff":

        render_staff_panel()

    elif role == "HOD":

        render_hod_panel()

    elif role == "Security Personnel":

        render_security_panel()

    else:

        st.warning(
            "This role does not have Gate Pass access."
        )

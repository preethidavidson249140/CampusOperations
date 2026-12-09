
import streamlit as st
import cv2
import zxingcpp
import av
import threading

from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from database import get_connection
from streamlit_webrtc import webrtc_streamer, VideoProcessorBase


# ==================================================
# SETTINGS
# ==================================================

LATE_LIMIT = 5


# ==================================================
# CAMERA BARCODE PROCESSOR
# ==================================================

class BarcodeProcessor(VideoProcessorBase):

    def __init__(self):
        self.last_code = ""
        self.lock = threading.Lock()

    def recv(self, frame):
        image = frame.to_ndarray(format="bgr24")

        try:
            barcodes = zxingcpp.read_barcodes(image)

            if barcodes:
                detected_code = barcodes[0].text

                with self.lock:
                    self.last_code = detected_code

                cv2.putText(
                    image,
                    "BARCODE DETECTED",
                    (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 255, 0),
                    2
                )

        except Exception:
            pass

        return av.VideoFrame.from_ndarray(
            image,
            format="bgr24"
        )

    def get_code(self):
        with self.lock:
            return self.last_code


# ==================================================
# DATABASE SETUP
# ==================================================

def setup_latecomer_tables():

    with get_connection() as conn:

        conn.execute("""
            CREATE TABLE IF NOT EXISTS latecomer_records (
                record_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                arrival_time TEXT NOT NULL,
                id_status TEXT DEFAULT 'With Student',
                id_returned_at TEXT,
                hod_status TEXT DEFAULT 'Pending'
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS latecomer_alerts (
                alert_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id TEXT NOT NULL,
                late_count INTEGER NOT NULL,
                status TEXT DEFAULT 'Pending',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(student_id, late_count)
            )
        """)


# ==================================================
# FETCH STUDENT
# ==================================================

def get_student(student_id):

    with get_connection() as conn:

        return conn.execute("""
            SELECT *
            FROM latecomer_students
            WHERE student_id = ?
        """, (student_id.strip(),)).fetchone()


# ==================================================
# RECORD LATE ENTRY
# ==================================================

def confirm_late_entry(student):

    student_id = student["student_id"]

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO latecomer_records
            (student_id, arrival_time)
            VALUES (?, ?)
        """, (student_id, now))

        count = conn.execute("""
            SELECT COUNT(*)
            FROM latecomer_records
            WHERE student_id = ?
        """, (student_id,)).fetchone()[0]

        # Automatically create HOD alert at 5 late entries
        if count >= LATE_LIMIT:

            conn.execute("""
                INSERT OR IGNORE INTO latecomer_alerts
                (student_id, late_count)
                VALUES (?, ?)
            """, (student_id, LATE_LIMIT))

    st.success(
        f"Late entry recorded successfully. Total: {count}"
    )

    if count == LATE_LIMIT:
        st.warning(
            "5th late entry recorded! HOD alert created."
        )

    elif count > LATE_LIMIT:
        st.warning(
            "This student has already reached the late-entry limit."
        )

    st.session_state.pop(
        "verified_late_student",
        None
    )


# ==================================================
# DISPLAY STUDENT DETAILS
# ==================================================

def show_student_details(student):

    st.divider()
    st.subheader("Verified Student Details")

    photo_path = (
        student["photo_path"]
        if "photo_path" in student.keys()
        else None
    )

    col1, col2 = st.columns([1, 3])

    with col1:

        if photo_path and Path(photo_path).is_file():
            st.image(photo_path, width=130)
        else:
            st.info("No photo available")

    with col2:

        st.write(f"**Name:** {student['student_name']}")
        st.write(f"**Roll Number:** {student['student_id']}")
        st.write(f"**Department:** {student['department']}")

        st.write(
            f"**Semester:** {student['semester'] or 'Not provided'}"
        )

        if "batch" in student.keys():

            st.write(
                f"**Batch:** {student['batch'] or 'Not provided'}"
            )

    with get_connection() as conn:

        count = conn.execute("""
            SELECT COUNT(*)
            FROM latecomer_records
            WHERE student_id = ?
        """, (student["student_id"],)).fetchone()[0]

    st.metric("Previous Late Entries", count)

    if count == LATE_LIMIT - 1:

        st.warning(
            "This is the student's 5th late entry if confirmed. "
            "An HOD alert will be created."
        )

    elif count >= LATE_LIMIT:

        st.warning(
            "This student has reached the late-entry limit."
        )

    if st.button(
        "Confirm Late Entry",
        type="primary",
        key=f"confirm_{student['student_id']}"
    ):

        confirm_late_entry(student)
        st.rerun()


# ==================================================
# HOD ALERTS
# ==================================================

def render_hod_alerts(role):

    st.subheader("HOD Late-Entry Alerts")

    if role not in [
        "HOD",
        "Campus Administrator",
        "Super Admin"
    ]:

        st.info(
            "Only HOD and administrators can view these alerts."
        )
        return

    with get_connection() as conn:

        alerts = conn.execute("""
            SELECT
                a.alert_id,
                a.student_id,
                s.student_name,
                s.department,
                a.late_count,
                a.status,
                a.created_at
            FROM latecomer_alerts a
            JOIN latecomer_students s
                ON s.student_id = a.student_id
            WHERE a.status = 'Pending'
            ORDER BY a.created_at DESC
        """).fetchall()

    if not alerts:

        st.success("No pending HOD alerts.")
        return

    for alert in alerts:

        with st.container(border=True):

            st.warning(
                f"Late-entry alert: {alert['student_name']}"
            )

            st.write(f"**Student ID:** {alert['student_id']}")
            st.write(f"**Department:** {alert['department']}")
            st.write(f"**Late entries:** {alert['late_count']}")
            st.write(f"**Created:** {alert['created_at']}")

            if st.button(
                "Acknowledge Alert",
                key=f"acknowledge_alert_{alert['alert_id']}"
            ):

                with get_connection() as conn:

                    conn.execute("""
                        UPDATE latecomer_alerts
                        SET status = 'Acknowledged'
                        WHERE alert_id = ?
                    """, (alert["alert_id"],))

                st.success("HOD alert acknowledged.")
                st.rerun()


# ==================================================
# PARENT SMS
# ==================================================

def render_parent_sms(role):

    st.subheader("Parent SMS")

    if role != "HOD":

        st.info(
            "Only the HOD can prepare and open parent SMS messages."
        )
        return

    st.caption(
        "Review the student's late-entry details before opening "
        "the parent's SMS application."
    )

    with get_connection() as conn:

        students = conn.execute("""
            SELECT
                s.student_id,
                s.student_name,
                s.parent_phone,
                s.department,
                COUNT(r.record_id) AS late_count
            FROM latecomer_students s
            JOIN latecomer_records r
                ON r.student_id = s.student_id
            GROUP BY
                s.student_id,
                s.student_name,
                s.parent_phone,
                s.department
            HAVING COUNT(r.record_id) >= ?
            ORDER BY s.student_name
        """, (LATE_LIMIT,)).fetchall()

    if not students:

        st.info(
            "No students have reached 5 late entries yet."
        )
        return

    choices = {
        f"{s['student_name']} ({s['student_id']})":
        s["student_id"]
        for s in students
    }

    selected = st.selectbox(
        "Select Student",
        list(choices.keys()),
        key="latecomer_parent_sms_student_select"
    )

    student = next(
        s for s in students
        if s["student_id"] == choices[selected]
    )

    st.divider()

    st.subheader("Student Information")

    st.write(f"**Name:** {student['student_name']}")
    st.write(f"**Roll Number:** {student['student_id']}")
    st.write(f"**Department:** {student['department']}")
    st.write(f"**Late Entries:** {student['late_count']}")

    phone = student["parent_phone"]

    if not phone:

        st.error(
            "Parent phone number is missing. "
            "Update the parent's phone number in Student Management."
        )
        return

    st.write(f"**Parent Phone:** {phone}")

    default_message = (
        f"Dear Parent, your ward {student['student_name']} "
        f"(Roll No: {student['student_id']}) has recorded "
        f"{student['late_count']} late arrivals to college. "
        "Kindly ensure punctual attendance. "
        "- College Administration"
    )

    message = st.text_area(
        "Parent SMS Message",
        value=default_message,
        height=150,
        key=f"parent_sms_message_{student['student_id']}"
    )

    st.caption(
        "The HOD can edit the message before opening the SMS application."
    )

    clean_phone = "".join(
        c for c in phone
        if c.isdigit() or c == "+"
    )

    if not clean_phone:

        st.error("The parent's phone number is invalid.")
        return

    if not message.strip():

        st.warning("Please enter an SMS message.")
        return

    sms_link = (
        f"sms:{clean_phone}?body="
        f"{quote(message, safe='')}"
    )

    st.divider()

    st.link_button(
        "📩 SEND SMS",
        sms_link,
        type="primary"
    )

    st.info(
        "The SMS application will open with the parent's number "
        "and message filled in. The HOD must press Send in the "
        "messaging application to actually send the SMS."
    )


# ==================================================
# MAIN PAGE
# ==================================================

def render_latecomer(role):

    setup_latecomer_tables()

    st.title("⏰ Latecomer Management")

    st.caption(
        "Laptop Camera • Phone Camera • Manual Roll Number • "
        "HOD Alerts • Parent SMS"
    )

    tab1, tab2, tab3, tab4 = st.tabs([
        "Security Scanner",
        "ID Card Management",
        "HOD Alerts",
        "Parent SMS"
    ])

    # ==============================================
    # TAB 1: SECURITY SCANNER
    # ==============================================

    with tab1:

        if role not in [
            "Security Personnel",
            "Campus Administrator",
            "Super Admin"
        ]:

            st.info(
                "This section is available to Security Personnel "
                "and administrators."
            )

        else:

            st.subheader("Option 1: Camera Barcode Scanner")

            st.write(
                "Use your laptop camera or phone camera to scan "
                "the student's barcode."
            )

            st.caption(
                "Allow camera permission in your browser. "
                "Keep the barcode clearly visible."
            )

            camera = webrtc_streamer(
                key="campus_latecomer_camera",
                video_processor_factory=BarcodeProcessor,
                media_stream_constraints={
                    "video": {
                        "facingMode": {
                            "ideal": "environment"
                        },
                        "width": {"ideal": 1280},
                        "height": {"ideal": 720}
                    },
                    "audio": False
                },
                async_processing=True
            )

            if st.button(
                "Use Detected Barcode",
                key="use_detected_barcode"
            ):

                processor = camera.video_processor

                if processor:

                    detected = processor.get_code()

                    if detected:

                        st.session_state[
                            "verified_late_student"
                        ] = detected.strip()

                        st.success(
                            f"Barcode detected: {detected}"
                        )

                    else:

                        st.warning(
                            "No barcode detected. Keep the barcode "
                            "visible and try again."
                        )

                else:

                    st.warning("Start the camera first.")

            st.divider()

            st.subheader("Option 2: Manual Roll Number")

            with st.form("manual_roll_lookup"):

                manual_roll = st.text_input(
                    "Enter Student Roll Number"
                )

                manual_submit = st.form_submit_button(
                    "Find Student"
                )

            if manual_submit:

                if manual_roll.strip():

                    st.session_state[
                        "verified_late_student"
                    ] = manual_roll.strip()

                else:

                    st.warning("Enter a roll number.")

            verified_id = st.session_state.get(
                "verified_late_student"
            )

            if verified_id:

                student = get_student(verified_id)

                if student:

                    show_student_details(student)

                else:

                    st.error(
                        "Student not found. Check the barcode "
                        "or roll number and register the student "
                        "in Student Management."
                    )

                    st.session_state.pop(
                        "verified_late_student",
                        None
                    )

    # ==============================================
    # TAB 2: ID CARD MANAGEMENT
    # ==============================================

    with tab2:

        st.subheader("ID Card Hold / Return")

        with get_connection() as conn:

            held_records = conn.execute("""
                SELECT
                    r.record_id,
                    r.student_id,
                    s.student_name,
                    r.arrival_time
                FROM latecomer_records r
                JOIN latecomer_students s
                    ON s.student_id = r.student_id
                WHERE r.id_status = 'Held'
                ORDER BY r.record_id DESC
            """).fetchall()

        if held_records:

            for record in held_records:

                st.write(
                    f"**{record['student_name']}** — "
                    f"{record['student_id']} — "
                    f"{record['arrival_time']}"
                )

                if st.button(
                    "Return ID Card",
                    key=f"return_{record['record_id']}"
                ):

                    with get_connection() as conn:

                        conn.execute("""
                            UPDATE latecomer_records
                            SET id_status = 'Returned',
                                id_returned_at = ?
                            WHERE record_id = ?
                        """, (
                            datetime.now().strftime(
                                "%Y-%m-%d %H:%M:%S"
                            ),
                            record["record_id"]
                        ))

                    st.success("ID card return recorded.")
                    st.rerun()

        else:

            st.info("No ID cards are currently held.")

        st.divider()

        st.subheader("Hold an ID Card")

        with get_connection() as conn:

            students = conn.execute("""
                SELECT student_id, student_name
                FROM latecomer_students
                ORDER BY student_name
            """).fetchall()

        if students:

            choices = {
                f"{s['student_name']} ({s['student_id']})":
                s["student_id"]
                for s in students
            }

            selected = st.selectbox(
                "Select Student",
                list(choices.keys()),
                key="latecomer_id_card_student_select"
            )

            if st.button(
                "Hold ID Card",
                key="latecomer_hold_id_card_button"
            ):

                selected_id = choices[selected]

                with get_connection() as conn:

                    latest = conn.execute("""
                        SELECT record_id, id_status
                        FROM latecomer_records
                        WHERE student_id = ?
                        ORDER BY record_id DESC
                        LIMIT 1
                    """, (selected_id,)).fetchone()

                    if latest and latest["id_status"] == "Held":

                        st.warning(
                            "This student's ID card is already held."
                        )

                    elif latest:

                        conn.execute("""
                            UPDATE latecomer_records
                            SET id_status = 'Held'
                            WHERE record_id = ?
                        """, (latest["record_id"],))

                        st.success("ID card marked as held.")

                    else:

                        st.warning(
                            "No late-entry record exists for this student."
                        )

                st.rerun()

        else:

            st.info(
                "No students registered. Add students in Student Management."
            )

    # ==============================================
    # TAB 3: HOD ALERTS
    # ==============================================

    with tab3:

        render_hod_alerts(role)

    # ==============================================
    # TAB 4: PARENT SMS
    # ==============================================

    with tab4:

        render_parent_sms(role)

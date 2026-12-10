
from pathlib import Path
import sqlite3

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "campus.db"


def get_connection():
    """Return a configured connection to the shared campus database."""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize_database():
    """
    Create required campus tables if absent.
    Never drops or clears existing records.
    """

    with get_connection() as conn:

        conn.execute("PRAGMA journal_mode = WAL")

        conn.execute("""
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # =================================================
        # STUDENT MANAGEMENT
        # =================================================

        conn.execute("""
            CREATE TABLE IF NOT EXISTS latecomer_students (
                student_id TEXT PRIMARY KEY,
                student_name TEXT NOT NULL,
                department TEXT NOT NULL,
                semester TEXT,
                parent_phone TEXT,
                student_phone TEXT,
                photo_path TEXT,
                batch TEXT
            )
        """)

        student_columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(latecomer_students)"
            ).fetchall()
        }

        student_migrations = {
            "student_name": "TEXT",
            "department": "TEXT",
            "semester": "TEXT",
            "parent_phone": "TEXT",
            "student_phone": "TEXT",
            "photo_path": "TEXT",
            "batch": "TEXT"
        }

        for column, definition in student_migrations.items():
            if column not in student_columns:
                conn.execute(
                    f"ALTER TABLE latecomer_students "
                    f"ADD COLUMN {column} {definition}"
                )

        # =================================================
        # CLASSROOMS
        # =================================================

        conn.execute("""
            CREATE TABLE IF NOT EXISTS classrooms (
                room_id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT NOT NULL COLLATE NOCASE UNIQUE,
                floor TEXT NOT NULL,
                capacity INTEGER NOT NULL CHECK (capacity > 0),
                amenities TEXT NOT NULL DEFAULT '',
                live_status TEXT NOT NULL DEFAULT 'Available'
                    CHECK (live_status IN (
                        'Available', 'Occupied', 'Unavailable'
                    )),
                room_type TEXT NOT NULL DEFAULT 'Classroom'
                    CHECK (room_type IN ('Classroom', 'Laboratory')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            INSERT OR IGNORE INTO schema_migrations (version)
            VALUES (1)
        """)

        # =================================================
        # EVENTS
        # =================================================

        conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL,
                created_by TEXT NOT NULL,
                start_datetime TEXT NOT NULL,
                end_datetime TEXT NOT NULL,
                registration_deadline TEXT,
                max_participants INTEGER CHECK (
                    max_participants IS NULL OR max_participants > 0
                ),
                registration_type TEXT NOT NULL DEFAULT 'Individual'
                    CHECK (registration_type IN (
                        'Individual', 'Team', 'Both'
                    )),
                status TEXT NOT NULL DEFAULT 'Pending'
                    CHECK (status IN (
                        'Pending', 'Approved', 'Rejected',
                        'Cancelled', 'Completed'
                    )),
                approved_by TEXT,
                approval_note TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK (end_datetime > start_datetime)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS event_schedules (
                schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                session_title TEXT NOT NULL,
                start_datetime TEXT NOT NULL,
                end_datetime TEXT NOT NULL,
                description TEXT DEFAULT '',
                FOREIGN KEY (event_id) REFERENCES events(event_id)
                    ON DELETE CASCADE,
                CHECK (end_datetime > start_datetime)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS venue_bookings (
                booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                room_id INTEGER NOT NULL,
                start_datetime TEXT NOT NULL,
                end_datetime TEXT NOT NULL,
                booking_status TEXT NOT NULL DEFAULT 'Pending'
                    CHECK (booking_status IN (
                        'Pending', 'Confirmed', 'Rejected', 'Cancelled'
                    )),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (event_id) REFERENCES events(event_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (room_id) REFERENCES classrooms(room_id)
                    ON DELETE RESTRICT,
                CHECK (end_datetime > start_datetime)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS event_registrations (
                registration_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                participant_name TEXT NOT NULL,
                email TEXT NOT NULL,
                student_id TEXT NOT NULL,
                participant_type TEXT NOT NULL DEFAULT 'Individual'
                    CHECK (participant_type IN ('Individual', 'Team')),
                team_name TEXT,
                team_code TEXT,
                registration_status TEXT NOT NULL DEFAULT 'Registered'
                    CHECK (registration_status IN (
                        'Registered', 'Approved', 'Cancelled'
                    )),
                qr_token TEXT NOT NULL UNIQUE,
                registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (event_id) REFERENCES events(event_id)
                    ON DELETE CASCADE,
                UNIQUE (event_id, email)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS event_attendance (
                attendance_id INTEGER PRIMARY KEY AUTOINCREMENT,
                registration_id INTEGER NOT NULL UNIQUE,
                attendance_status TEXT NOT NULL DEFAULT 'Present'
                    CHECK (attendance_status IN ('Present', 'Absent')),
                checked_in_at TEXT,
                FOREIGN KEY (registration_id)
                    REFERENCES event_registrations(registration_id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS event_notifications (
                notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                recipient_email TEXT NOT NULL,
                message TEXT NOT NULL,
                notification_type TEXT NOT NULL DEFAULT 'General',
                sent_at TEXT,
                delivery_status TEXT NOT NULL DEFAULT 'Pending'
                    CHECK (delivery_status IN (
                        'Pending', 'Sent', 'Failed'
                    )),
                FOREIGN KEY (event_id) REFERENCES events(event_id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS event_feedback (
                feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id INTEGER NOT NULL,
                registration_id INTEGER NOT NULL,
                rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
                comments TEXT DEFAULT '',
                submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (event_id) REFERENCES events(event_id)
                    ON DELETE CASCADE,
                FOREIGN KEY (registration_id)
                    REFERENCES event_registrations(registration_id)
                    ON DELETE CASCADE,
                UNIQUE (event_id, registration_id)
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS event_certificates (
                certificate_id INTEGER PRIMARY KEY AUTOINCREMENT,
                registration_id INTEGER NOT NULL UNIQUE,
                certificate_code TEXT NOT NULL UNIQUE,
                file_path TEXT,
                generated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (registration_id)
                    REFERENCES event_registrations(registration_id)
                    ON DELETE CASCADE
            )
        """)

        conn.execute("""
            INSERT OR IGNORE INTO schema_migrations (version)
            VALUES (2)
        """)

        # =================================================
        # HALL BOOKING
        # =================================================

        conn.execute("""
            CREATE TABLE IF NOT EXISTS hall_bookings (
                booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
                room_id INTEGER NOT NULL,
                requester_name TEXT NOT NULL,
                purpose TEXT NOT NULL,
                booking_date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending'
                    CHECK (status IN (
                        'Pending', 'Approved', 'Rejected', 'Cancelled'
                    )),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (room_id) REFERENCES classrooms(room_id)
                    ON DELETE RESTRICT,
                CHECK (end_time > start_time)
            )
        """)

        # =================================================
        # COMPLAINTS
        # =================================================

        conn.execute("""
            CREATE TABLE IF NOT EXISTS complaints (
                complaint_id INTEGER PRIMARY KEY AUTOINCREMENT,
                submitted_by TEXT NOT NULL,
                department TEXT NOT NULL DEFAULT '',
                category TEXT NOT NULL,
                location TEXT NOT NULL,
                description TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'Normal'
                    CHECK (priority IN (
                        'Low', 'Normal', 'High', 'Urgent'
                    )),
                status TEXT NOT NULL DEFAULT 'Open'
                    CHECK (status IN (
                        'Open', 'In Progress', 'Resolved', 'Rejected'
                    )),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)


def fetch_all(query, params=()):
    with get_connection() as conn:
        return conn.execute(query, params).fetchall()


def execute_write(query, params=()):
    """Execute one write statement atomically."""
    with get_connection() as conn:
        cursor = conn.execute(query, params)
        return cursor.lastrowid, cursor.rowcount

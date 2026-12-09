
import streamlit as st
import sqlite3
from pathlib import Path
from database import get_connection


BASE_DIR = Path(__file__).resolve().parent.parent
PHOTO_DIR = BASE_DIR / "student_photos"
PHOTO_DIR.mkdir(exist_ok=True)


def setup_student_table():
    """Create the student table only if it does not already exist."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS latecomer_students (
                student_id TEXT PRIMARY KEY,
                student_name TEXT NOT NULL,
                department TEXT NOT NULL,
                semester TEXT,
                parent_phone TEXT,
                photo_path TEXT,
                batch TEXT
            )
        """)


def save_student_photo(uploaded_file, student_id):
    if uploaded_file is None:
        return None

    safe_id = "".join(
        ch for ch in student_id
        if ch.isalnum() or ch in ("-", "_")
    )

    extension = Path(uploaded_file.name).suffix.lower()

    if extension not in [".jpg", ".jpeg", ".png"]:
        st.error("Please upload a JPG or PNG photo.")
        return None

    photo_path = PHOTO_DIR / f"{safe_id}{extension}"

    with open(photo_path, "wb") as file:
        file.write(uploaded_file.getbuffer())

    return str(photo_path)


def get_all_students():
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT student_id, student_name, department,
                   semester, parent_phone, photo_path, batch
            FROM latecomer_students
            ORDER BY student_name
        """).fetchall()

    return [dict(row) for row in rows]


def student_has_history(student_id):
    """Prevent deletion when another table contains this student's history."""
    with get_connection() as conn:
        tables = conn.execute("""
            SELECT name FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

        for table_row in tables:
            table_name = table_row["name"]

            if table_name == "latecomer_students":
                continue

            # Table names come from SQLite metadata and are quoted safely.
            safe_table = table_name.replace('"', '""')

            columns = conn.execute(
                f'PRAGMA table_info("{safe_table}")'
            ).fetchall()

            if any(column["name"] == "student_id" for column in columns):
                count = conn.execute(
                    f'SELECT COUNT(*) FROM "{safe_table}" '
                    'WHERE student_id = ?',
                    (student_id,)
                ).fetchone()[0]

                if count > 0:
                    return True, table_name

    return False, None


def render_student_management(role):
    setup_student_table()

    if role not in ["Campus Administrator", "Super Admin"]:
        st.error("Access denied. Only Campus Administrator and Super Admin can manage students.")
        return

    st.title("🎓 Student Management")
    st.caption("Register, view, update and manage student information.")

    students = get_all_students()

    total = len(students)

    col1, col2 = st.columns(2)

    with col1:
        st.metric("Total Registered Students", total)

    with col2:
        departments = len(set(
            s["department"] for s in students if s["department"]
        ))
        st.metric("Departments", departments)

    st.divider()

    tab1, tab2, tab3 = st.tabs([
        "➕ Register Student",
        "✏️ Edit Student",
        "📋 Student Directory"
    ])

    # REGISTER STUDENT
    with tab1:
        st.subheader("Register New Student")

        with st.form("register_student_form"):
            student_id = st.text_input(
                "Roll Number / Student ID"
            ).strip().upper()

            student_name = st.text_input("Student Name").strip()

            department = st.text_input("Department").strip()

            semester = st.selectbox(
                "Semester",
                ["1", "2", "3", "4", "5", "6", "7", "8"]
            )

            batch = st.text_input(
                "Batch",
                placeholder="Example: 2025-2028"
            ).strip()

            parent_phone = st.text_input(
                "Parent Phone Number"
            ).strip()

            photo = st.file_uploader(
                "Student Photo (JPG or PNG)",
                type=["jpg", "jpeg", "png"],
                key="new_student_photo"
            )

            submitted = st.form_submit_button(
                "Register Student",
                use_container_width=True
            )

        if submitted:
            if not student_id or not student_name or not department:
                st.error("Roll Number, Student Name and Department are required.")

            elif parent_phone and not parent_phone.replace("+", "").isdigit():
                st.error("Enter a valid parent phone number.")

            else:
                try:
                    photo_path = save_student_photo(photo, student_id)

                    with get_connection() as conn:
                        conn.execute("""
                            INSERT INTO latecomer_students (
                                student_id,
                                student_name,
                                department,
                                semester,
                                parent_phone,
                                photo_path,
                                batch
                            )
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                        """, (
                            student_id,
                            student_name,
                            department,
                            semester,
                            parent_phone,
                            photo_path,
                            batch
                        ))

                    st.success("Student registered successfully!")
                    st.rerun()

                except sqlite3.IntegrityError:
                    st.error("This Roll Number is already registered.")

                except Exception as error:
                    st.error(f"Registration failed: {error}")

    # EDIT STUDENT
    with tab2:
        st.subheader("Update Student Details")

        if not students:
            st.info("No students registered yet.")

        else:
            student_options = {
                f'{s["student_id"]} - {s["student_name"]}': s["student_id"]
                for s in students
            }

            selected_label = st.selectbox(
                "Select Student",
                list(student_options.keys()),
                key="edit_student_select"
            )

            selected_id = student_options[selected_label]

            selected = next(
                s for s in students
                if s["student_id"] == selected_id
            )

            with st.form("edit_student_form"):
                new_name = st.text_input(
                    "Student Name",
                    value=selected["student_name"] or ""
                )

                new_department = st.text_input(
                    "Department",
                    value=selected["department"] or ""
                )

                semester_options = [
                    "1", "2", "3", "4", "5", "6", "7", "8"
                ]

                current_semester = str(
                    selected["semester"] or "1"
                )

                semester_index = (
                    semester_options.index(current_semester)
                    if current_semester in semester_options else 0
                )

                new_semester = st.selectbox(
                    "Semester",
                    semester_options,
                    index=semester_index
                )

                new_batch = st.text_input(
                    "Batch",
                    value=selected["batch"] or ""
                )

                new_phone = st.text_input(
                    "Parent Phone",
                    value=selected["parent_phone"] or ""
                )

                new_photo = st.file_uploader(
                    "Replace Student Photo (optional)",
                    type=["jpg", "jpeg", "png"],
                    key="edit_student_photo"
                )

                update = st.form_submit_button(
                    "Save Changes",
                    use_container_width=True
                )

            if update:
                if not new_name.strip() or not new_department.strip():
                    st.error("Name and Department cannot be empty.")

                elif new_phone and not new_phone.replace("+", "").isdigit():
                    st.error("Enter a valid parent phone number.")

                else:
                    photo_path = selected["photo_path"]

                    if new_photo is not None:
                        photo_path = save_student_photo(
                            new_photo,
                            selected_id
                        )

                    with get_connection() as conn:
                        conn.execute("""
                            UPDATE latecomer_students
                            SET student_name = ?,
                                department = ?,
                                semester = ?,
                                parent_phone = ?,
                                photo_path = ?,
                                batch = ?
                            WHERE student_id = ?
                        """, (
                            new_name.strip(),
                            new_department.strip(),
                            new_semester,
                            new_phone.strip(),
                            photo_path,
                            new_batch.strip(),
                            selected_id
                        ))

                    st.success("Student details updated successfully!")
                    st.rerun()

    # STUDENT DIRECTORY
    with tab3:
        st.subheader("Registered Students")

        search = st.text_input(
            "Search by Roll Number, Name or Department"
        ).strip().lower()

        filtered = [
            s for s in students
            if search in str(s["student_id"]).lower()
            or search in str(s["student_name"]).lower()
            or search in str(s["department"]).lower()
        ]

        if not filtered:
            st.info("No matching students found.")

        else:
            st.dataframe(
                [
                    {
                        "Roll Number": s["student_id"],
                        "Name": s["student_name"],
                        "Department": s["department"],
                        "Semester": s["semester"],
                        "Batch": s["batch"],
                        "Parent Phone": s["parent_phone"]
                    }
                    for s in filtered
                ],
                use_container_width=True,
                hide_index=True
            )

        st.divider()
        st.subheader("Delete Student")

        if students:
            delete_options = {
                f'{s["student_id"]} - {s["student_name"]}': s["student_id"]
                for s in students
            }

            delete_label = st.selectbox(
                "Select Student to Delete",
                list(delete_options.keys()),
                key="delete_student_select"
            )

            confirm_delete = st.checkbox(
                "I confirm that I want to delete this student."
            )

            if st.button("Delete Student", type="secondary"):
                if not confirm_delete:
                    st.warning("Please confirm before deleting.")

                else:
                    delete_id = delete_options[delete_label]
                    has_history, history_table = student_has_history(delete_id)

                    if has_history:
                        st.error(
                            f"Cannot delete this student because records "
                            f"exist in {history_table}. Preserve the student's "
                            "history instead."
                        )
                    else:
                        with get_connection() as conn:
                            conn.execute("""
                                DELETE FROM latecomer_students
                                WHERE student_id = ?
                            """, (delete_id,))

                        st.success("Student deleted successfully.")
                        st.rerun()

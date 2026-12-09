
import streamlit as st
from database import fetch_all, execute_write


def render_complaints(role):
    st.title("Complaint Management")

    # ==========================================
    # COMPLAINT SUBMISSION - ALL CAMPUS USERS
    # ==========================================
    st.subheader("Submit a Complaint")

    with st.form("new_complaint_form"):
        name = st.text_input("Your Name *")
        department = st.text_input("Department / Class")

        category = st.selectbox(
            "Complaint Category",
            [
                "Infrastructure",
                "Electrical",
                "Water",
                "Cleanliness",
                "IT / Wi-Fi",
                "Safety",
                "Other"
            ]
        )

        location = st.text_input("Location *")

        priority = st.selectbox(
            "Priority",
            ["Low", "Normal", "High", "Urgent"]
        )

        description = st.text_area("Describe the issue *")

        submit = st.form_submit_button(
            "Submit Complaint",
            type="primary"
        )

    if submit:
        if not name.strip() or not location.strip() or not description.strip():
            st.error("Name, location and description are required.")

        else:
            execute_write("""
                INSERT INTO complaints (
                    submitted_by,
                    department,
                    category,
                    location,
                    description,
                    priority
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                name.strip(),
                department.strip(),
                category,
                location.strip(),
                description.strip(),
                priority
            ))

            st.success(
                "Complaint submitted successfully! "
                "Maintenance Staff can now verify it."
            )
            st.rerun()

    st.divider()

    # ==========================================
    # FETCH ALL COMPLAINTS
    # ==========================================
    st.subheader("Complaint Records")

    rows = fetch_all("""
        SELECT *
        FROM complaints
        ORDER BY
            CASE status
                WHEN 'Open' THEN 1
                WHEN 'In Progress' THEN 2
                WHEN 'Resolved' THEN 3
                ELSE 4
            END,
            complaint_id DESC
    """)

    if not rows:
        st.info("No complaints submitted yet.")
        return

    # ==========================================
    # COMPLAINT SUMMARY
    # ==========================================
    total = len(rows)

    open_count = sum(
        1 for r in rows if r["status"] == "Open"
    )

    progress_count = sum(
        1 for r in rows if r["status"] == "In Progress"
    )

    resolved_count = sum(
        1 for r in rows if r["status"] == "Resolved"
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Total", total)
    col2.metric("Open", open_count)
    col3.metric("In Progress", progress_count)
    col4.metric("Resolved", resolved_count)

    st.divider()

    # ==========================================
    # MAINTENANCE STAFF DASHBOARD
    # ==========================================
    if role == "Maintenance Staff":

        st.subheader("Maintenance Staff Dashboard")

        st.info(
            "All complaints submitted by students, faculty, "
            "HODs and administrators appear here. "
            "No separate assignment is required."
        )

        for row in rows:

            complaint_id = row["complaint_id"]
            status = row["status"]

            if status == "Resolved":
                icon = "✅"
            elif status == "In Progress":
                icon = "🔧"
            else:
                icon = "🟠"

            title = (
                f"{icon} Complaint #{complaint_id} — "
                f"{row['category']} — {row['location']} "
                f"({status})"
            )

            with st.expander(title):

                col1, col2 = st.columns(2)

                with col1:
                    st.write("**Submitted by:**", row["submitted_by"])
                    st.write("**Department / Class:**", row["department"])
                    st.write("**Category:**", row["category"])

                with col2:
                    st.write("**Location:**", row["location"])
                    st.write("**Priority:**", row["priority"])
                    st.write("**Current Status:**", status)

                st.write("**Complaint Description:**")
                st.write(row["description"])

                st.write("**Submitted On:**", row["created_at"])

                st.divider()

                st.write("### Verify and Resolve Complaint")

                current_status = (
                    status if status in [
                        "Open",
                        "In Progress",
                        "Resolved",
                        "Rejected"
                    ] else "Open"
                )

                status_options = [
                    "Open",
                    "In Progress",
                    "Resolved",
                    "Rejected"
                ]

                with st.form(
                    f"maintenance_complaint_{complaint_id}"
                ):

                    new_status = st.selectbox(
                        "Update Complaint Status",
                        status_options,
                        index=status_options.index(current_status),
                        key=f"maintenance_status_{complaint_id}"
                    )

                    remarks = st.text_area(
                        "Verification / Resolution Remarks",
                        value=row["resolution_remarks"] or "",
                        placeholder=(
                            "Describe what was checked, "
                            "what action was taken, and the result."
                        ),
                        key=f"maintenance_remarks_{complaint_id}"
                    )

                    update = st.form_submit_button(
                        "Save Complaint Update",
                        type="primary"
                    )

                if update:

                    if new_status == "Resolved" and not remarks.strip():
                        st.error(
                            "Please enter resolution remarks "
                            "before marking the complaint Resolved."
                        )

                    else:
                        execute_write("""
                            UPDATE complaints
                            SET status = ?,
                                resolution_remarks = ?,
                                updated_at = CURRENT_TIMESTAMP
                            WHERE complaint_id = ?
                        """, (
                            new_status,
                            remarks.strip(),
                            complaint_id
                        ))

                        st.success(
                            f"Complaint #{complaint_id} updated successfully."
                        )
                        st.rerun()

    # ==========================================
    # OTHER ROLES - VIEW COMPLAINT RECORDS
    # ==========================================
    else:

        st.subheader("All Complaint Records")

        for row in rows:

            status = row["status"]

            with st.expander(
                f"Complaint #{row['complaint_id']} — "
                f"{row['category']} — {status}"
            ):

                st.write("**Submitted by:**", row["submitted_by"])
                st.write("**Department / Class:**", row["department"])
                st.write("**Category:**", row["category"])
                st.write("**Location:**", row["location"])
                st.write("**Priority:**", row["priority"])

                st.write("**Description:**")
                st.write(row["description"])

                st.write("**Status:**", status)

                if row["resolution_remarks"]:
                    st.write("**Maintenance Remarks:**")
                    st.write(row["resolution_remarks"])
                else:
                    st.info("Maintenance verification is pending.")

                st.write("**Last Updated:**", row["updated_at"])

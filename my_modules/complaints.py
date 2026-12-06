import streamlit as st
from database import fetch_all, execute_write


def render_complaints(role):
    st.title("Complaint Management")
    with st.form("new_complaint_form"):
        name = st.text_input("Your Name *")
        department = st.text_input("Department / Class")
        category = st.selectbox("Complaint Category", ["Infrastructure", "Electrical", "Water", "Cleanliness", "IT / Wi-Fi", "Safety", "Other"])
        location = st.text_input("Location *")
        priority = st.selectbox("Priority", ["Low", "Normal", "High", "Urgent"])
        description = st.text_area("Describe the issue *")
        submit = st.form_submit_button("Submit Complaint", type="primary")
    if submit:
        if not name.strip() or not location.strip() or not description.strip():
            st.error("Name, location and description are required.")
        else:
            execute_write("""
                INSERT INTO complaints (submitted_by, department, category, location, description, priority)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (name.strip(), department.strip(), category, location.strip(), description.strip(), priority))
            st.success("Complaint submitted successfully.")
            st.rerun()

    st.subheader("Complaint Records")
    if role in ("Campus Administrator", "Faculty / Staff"):
        rows = fetch_all("SELECT * FROM complaints ORDER BY complaint_id DESC")
    else:
        rows = fetch_all("SELECT * FROM complaints ORDER BY complaint_id DESC")
    if rows:
        st.dataframe([dict(r) for r in rows], use_container_width=True, hide_index=True)
    else:
        st.info("No complaints submitted yet.")

    if role in ("Campus Administrator", "Faculty / Staff") and rows:
        ids = {f"#{r['complaint_id']} — {r['category']} — {r['location']} ({r['status']})": r["complaint_id"] for r in rows}
        selected = st.selectbox("Select complaint to update", list(ids), key="complaint_status_select")
        new_status = st.selectbox("New Status", ["Open", "In Progress", "Resolved", "Rejected"], key="complaint_new_status")
        if st.button("Update Complaint Status"):
            execute_write("UPDATE complaints SET status=?, updated_at=CURRENT_TIMESTAMP WHERE complaint_id=?", (new_status, ids[selected]))
            st.success("Complaint status updated.")
            st.rerun()

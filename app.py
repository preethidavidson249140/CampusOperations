
import streamlit as st

from database import initialize_database

from my_modules.student_management import render_student_management
from my_modules.classroom import render_classroom
from my_modules.hall_booking import render_hall_booking
from my_modules.complaints import render_complaints
from my_modules.event_management import render_event_management
from my_modules.latecomer import render_latecomer
from my_modules.gate_pass import render_gate_pass


# ==================================================
# 1. PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Campus Operations Management System",
    page_icon="🏫",
    layout="wide",
    initial_sidebar_state="expanded"
)


# ==================================================
# 2. DATABASE INITIALIZATION
# ==================================================

initialize_database()


# ==================================================
# 3. MAIN HEADER
# ==================================================

st.title("🏫 Campus Operations Management System")

st.caption(
    "One Campus. One Platform. Everything Connected."
)

st.divider()


# ==================================================
# 4. ROLE-BASED MODULE ACCESS
# ==================================================

role_pages = {

    "Student": [
        "Classroom Information",
        "Complaint Management",
        "College Event Management",
        "GPS Gate Pass"
    ],

    "Faculty / Staff": [
        "Student Management",
        "Classroom Information",
        "Hall Booking",
        "Complaint Management",
        "College Event Management",
        "Latecomer Management",
        "GPS Gate Pass"
    ],

    "HOD": [
        "Student Management",
        "Classroom Information",
        "Hall Booking",
        "Complaint Management",
        "College Event Management",
        "Latecomer Management",
        "GPS Gate Pass"
    ],

    "Event Coordinator": [
        "Classroom Information",
        "Hall Booking",
        "College Event Management"
    ],

    "Campus Administrator": [
        "Student Management",
        "Classroom Information",
        "Hall Booking",
        "Complaint Management",
        "College Event Management",
        "Latecomer Management",
        "GPS Gate Pass"
    ],

    "Super Admin": [
        "Student Management",
        "Classroom Information",
        "Hall Booking",
        "Complaint Management",
        "College Event Management",
        "Latecomer Management",
        "GPS Gate Pass"
    ],

    "Security Personnel": [
        "Latecomer Management",
        "GPS Gate Pass"
    ],

    "Maintenance Staff": [
        "Classroom Information",
        "Complaint Management"
    ]
}


# ==================================================
# 5. SIDEBAR NAVIGATION
# ==================================================

with st.sidebar:

    st.header("🏫 Campus Navigation")

    st.warning(
        "Development Mode: Role selection is for testing only. "
        "It is not secure authentication."
    )

    role = st.selectbox(
        "Select Test Role",
        list(role_pages.keys()),
        key="selected_role"
    )

    st.caption(f"Current Role: {role}")

    st.divider()

    st.subheader("Available Modules")

    available_pages = role_pages.get(role, [])

    page = st.radio(
        "Select a Module",
        available_pages,
        key=f"module_{role}"
    )

    st.divider()

    st.caption("Campus Operations Management System")
    st.caption("Integrated Campus Platform")


# ==================================================
# 6. MODULE ROUTING
# ==================================================

if page == "Student Management":

    render_student_management(role)


elif page == "Classroom Information":

    render_classroom(role)


elif page == "Hall Booking":

    render_hall_booking(role)


elif page == "Complaint Management":

    render_complaints(role)


elif page == "College Event Management":

    render_event_management(role)


elif page == "Latecomer Management":

    render_latecomer(role)


elif page == "GPS Gate Pass":

    render_gate_pass(role)


# ==================================================
# 7. FOOTER
# ==================================================

st.divider()

st.caption(
    "Campus Operations Management System | "
    "Integrated Campus Management Platform"
)

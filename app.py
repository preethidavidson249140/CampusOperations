import streamlit as st
from database import initialize_database
from my_modules.classroom import render_classroom
from my_modules.hall_booking import render_hall_booking
from my_modules.complaints import render_complaints
from my_modules.event_management import render_event_management

st.set_page_config(page_title="Campus Operations", page_icon="🏫", layout="wide")
initialize_database()
st.title("Campus Operations Management System")
st.caption("Integrated development build")

with st.sidebar:
    st.header("Development access")
    st.warning("Local testing only. This role selector is not secure authentication.")
    role = st.selectbox("Test role", ["Student", "Faculty / Staff", "Event Coordinator", "Campus Administrator"])
    st.caption(f"Current role: {role}")

page = st.sidebar.radio("Navigation", [
    "Classroom Information",
    "Hall Booking",
    "Complaint Management",
    "College Event Management"
])
if page == "Classroom Information":
    render_classroom(role)
elif page == "Hall Booking":
    render_hall_booking(role)
elif page == "Complaint Management":
    render_complaints(role)
elif page == "College Event Management":
    render_event_management(role)

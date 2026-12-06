CampusOperations — Phase 1: Classroom Information

Windows setup:
1. Open this folder in VS Code.
2. Open Terminal > New Terminal.
3. Run: py -m venv .venv
4. Run: .venv\Scripts\activate
5. Run: python -m pip install -r requirements.txt
6. Run: python -m streamlit run app.py

Database:
- campus.db is created automatically on first launch.
- The initializer uses CREATE TABLE IF NOT EXISTS.
- It does not drop or clear existing tables or records.
- Keep a backup before connecting this starter to a shared team database.

Important role-security note:
The sidebar role selector is for local development testing only.
It is not authentication. Before deployment, remove that selector and
set st.session_state["user_role"] only after verifying the user's identity
and role through your team's trusted login system.

Phase 1 includes only Classroom Information.
Hall Booking and Complaint Management are reserved files and are not
registered in navigation until implemented and tested.

CAMPUS OPERATIONS INTEGRATION PATCH

Included:
- Classroom Information (existing module, retained)
- Hall Booking (new)
- Complaint Management (new)
- Event Management with QR-token attendance, in-app notifications,
  participant feedback and downloadable HTML participation certificates.

IMPORTANT BACKUP:
1. Close Streamlit (press Ctrl+C in its PowerShell window).
2. Make a backup copy of your existing CampusOperations folder.
3. Extract this ZIP.
4. Copy the extracted app.py, database.py, requirements.txt and my_modules
   folder into your existing CampusOperations project folder.
5. Choose Replace files when Windows asks.
6. DO NOT replace, delete, or overwrite campus.db.
7. Open PowerShell in the CampusOperations folder and run:
   python -m pip install -r requirements.txt
   python -m py_compile app.py database.py my_modules\classroom.py my_modules\hall_booking.py my_modules\complaints.py my_modules\event_management.py
   python -m streamlit run app.py

The database changes are additive: they create the hall_bookings and complaints
tables if absent. Existing event tables and records are retained.

Feature notes:
- QR attendance: shows the participant's QR image. Use a QR reader to decode it,
  then enter the token in the attendance page. Duplicate attendance is blocked.
- Notifications: stored in-app notifications. They are not SMS/email delivery.
  Students can look them up using their registered email.
- Feedback: one rating/comment submission per event registration.
- Certificates: generated as downloadable HTML certificates for participants
  marked Present. Open the downloaded HTML file in a browser and print/save as PDF.
- Role selection is development-only and is not secure authentication.
- Use dummy student data while testing. Do not expose this development app publicly.

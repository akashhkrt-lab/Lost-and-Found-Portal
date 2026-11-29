LOST AND FOUND - INTEGRATED PROJECT
===================================

This folder combines the frontend files from LostAndFound.zip with the
Flask/SQLite backend supplied in LostAndFound1.zip.

PROJECT STRUCTURE
-----------------
app.py
config.py
database.py
models.py
routes.py
requirements.txt
database/lost_found.db
templates/     (your HTML pages)
static/css/    (your existing stylesheet)
static/js/     (your existing JavaScript)
uploads/       (uploaded item photos are stored here)

RUN ON WINDOWS
--------------
1. Extract this folder.
2. Open Command Prompt in this folder (the folder containing app.py).
3. Install dependencies:

       py -m pip install -r requirements.txt

4. Run:

       py app.py

5. Open:

       http://127.0.0.1:5000/

INTEGRATION NOTES
-----------------
- Existing page routes are retained: /, /lost, /found, /search, /matches.
- /login and /register now have Flask routes and SQLite user storage.
- Passwords are stored as Werkzeug password hashes, not plain text.
- Lost and Found forms now submit multipart form data to the backend.
- Item photos are saved in uploads/ and served from /uploads/<filename>.
- Search matches item_name only and supports category, status and location filters.
- Search results are returned newest first.
- The contact popup endpoint is /api/items/<id>/contact.
- The users table and extra contact columns are created/migrated automatically
  when the app starts. The supplied items table and existing rows are preserved.

IMPORTANT
---------
1. This is a local college-project development setup. The default Flask
   secret key in app.py is only a development placeholder. Before sharing or
   deploying the application, set a strong random SECRET_KEY environment value.
2. Contact details are returned by the contact API after the View Contact
   button is clicked, but the endpoint is not protected by login/authorization.
   Do not use real sensitive personal data in a public deployment.
3. The Matches page still contains the sample cards from your frontend.
   Member 3's actual matching algorithm/output has not been supplied or
   connected yet.
4. Registration/login are added to make the current forms work. Report records
   are not yet linked to a particular logged-in user.
5. The Python files passed a syntax compilation check in the preparation
   environment. Runtime testing could not be completed there because Flask
   was not installed; install requirements.txt on your Windows laptop before
   testing.

Do not delete the database folder or the uploads folder after running the app.

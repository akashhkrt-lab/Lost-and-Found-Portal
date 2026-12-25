ADMIN USER MODERATION UPDATE

New Admin Dashboard feature:
- Admin can suspend a user with a reason.
- Suspended users cannot log in.
- If a user is already logged in, the next protected request signs them out.
- Active listings belonging to the suspended user are hidden from active item results.
- Admin can restore a suspended account.
- The configured administrator account cannot suspend itself.

Database:
The app automatically adds these columns to users when initialize_database() runs:
- is_suspended BOOLEAN NOT NULL DEFAULT FALSE
- suspension_reason TEXT

Important behavior:
Suspension is reversible. Existing reports are marked resolved/hidden, not permanently
deleted. Restoring the account does not republish old reports. The user can submit new
reports after restoration.

To use:
1. Keep your existing .env file with DATABASE_URL, SECRET_KEY, and ADMIN_USERNAME.
2. Run: py app.py
3. Sign in with the account whose username matches ADMIN_USERNAME.
4. Open: http://127.0.0.1:5000/admin
5. Use the User Moderation section to suspend or restore an account.

Back up your database before deploying. Test locally first.

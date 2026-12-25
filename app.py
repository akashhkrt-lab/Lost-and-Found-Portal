
import os
import re
from datetime import timedelta
from dotenv import load_dotenv
load_dotenv()

import psycopg2

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

from routes import main
from database import initialize_database, get_db_connection
from models import get_all_items
from matching import find_matches
from config import UPLOAD_FOLDER, MAX_CONTENT_LENGTH, get_image_url


app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "development-only-change-this-secret-key"
)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

if os.environ.get("RENDER"):
    app.config["SESSION_COOKIE_SECURE"] = True

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

initialize_database()
app.register_blueprint(main)


# -------------------------
# Login protection
# -------------------------

@app.before_request
def require_login_for_portal():

    public_endpoints = {"home", "login", "register", "static"}

    if request.endpoint in public_endpoints:
        return None

    if not session.get("user_id"):
        flash("Please log in or register to access the portal.", "error")
        return redirect(url_for("login"))

    # Re-check account status on every protected request so a suspended
    # user is signed out even if they were already logged in.
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT is_suspended FROM users WHERE id = %s",
                (session.get("user_id"),)
            )
            account_status = cursor.fetchone()
    finally:
        conn.close()

    if not account_status or account_status["is_suspended"]:
        session.clear()
        flash("This account has been suspended by the administrator. Please contact the portal administrator.", "error")
        return redirect(url_for("login"))


# -------------------------
# Frontend page routes
# -------------------------

@app.route("/")
def home():

    if not session.get("user_id"):
        return render_template("welcome.html")

    recent_items = get_all_items()[:3]

    return render_template("index.html", recent_items=recent_items)


@app.route("/lost")
@app.route("/report-lost", methods=["GET"])
def lost():
    return render_template("lost.html")
 

@app.route("/found")
@app.route("/report-found", methods=["GET"])
def found():
    return render_template("found.html")


@app.route("/search")
def search():

    query = request.args.get("q", "")

    return render_template("search.html", query=query)


@app.route("/matches")
def matches():

    possible_matches = find_matches(get_all_items())

    for match in possible_matches:
        lost_image = match["lost_item"].get("image")
        found_image = match["found_item"].get("image")

        match["lost_item"]["image_url"] = get_image_url(lost_image)
        match["found_item"]["image_url"] = get_image_url(found_image)

    return render_template(
        "matches.html",
        possible_matches=possible_matches
    )


# -------------------------
# Registration
# -------------------------


@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "GET":
        return render_template("register.html")

    fullname = request.form.get("fullname", "").strip()
    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    # Validate all required fields
    if not all([fullname, username, email, password, confirm_password]):
        flash("Please complete all fields.", "error")
        return redirect(url_for("register"))

    if len(username) < 3:
        flash("Username must contain at least 3 characters.", "error")
        return redirect(url_for("register"))

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        flash("Enter a valid email address.", "error")
        return redirect(url_for("register"))

    if len(password) < 8:
        flash("Password must contain at least 8 characters.", "error")
        return redirect(url_for("register"))

    if password != confirm_password:
        flash("Passwords do not match.", "error")
        return redirect(url_for("register"))

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            # Check whether username or email is already registered
            cursor.execute("""
                SELECT id
                FROM users
                WHERE LOWER(username) = LOWER(%s)
                   OR LOWER(email) = LOWER(%s)
            """, (username, email))

            duplicate = cursor.fetchone()

            if duplicate:
                flash("That username or email is already registered.", "error")
                return redirect(url_for("register"))

            # Create the account immediately; no email OTP is required
            cursor.execute("""
                INSERT INTO users (fullname, username, email, password)
                VALUES (%s, %s, %s, %s)
                RETURNING id, username, fullname
            """, (
                fullname,
                username,
                email,
                generate_password_hash(password)
            ))

            user = cursor.fetchone()

        conn.commit()

    except psycopg2.IntegrityError:
        conn.rollback()
        flash("That username or email is already registered.", "error")
        return redirect(url_for("register"))

    except Exception:
        conn.rollback()
        app.logger.exception("Unable to create user account")
        flash("Registration failed. Please try again.", "error")
        return redirect(url_for("register"))

    finally:
        conn.close()

    # Log the new user in immediately after successful registration
    session.clear()
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["fullname"] = user["fullname"]

    flash("Your account has been created successfully!", "success")
    return redirect(url_for("home"))


@app.route("/profile/email", methods=["POST"])
def update_profile_email():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    email = request.form.get("email", "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        flash("Enter a valid email address.", "error")
        return redirect(url_for("main.profile"))

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "UPDATE users SET email = %s WHERE id = %s",
                (email, session["user_id"])
            )
            cursor.execute(
                "UPDATE items SET email = %s, contact_method = 'Email' WHERE owner_id = %s",
                (email, session["user_id"])
            )
        conn.commit()
    except psycopg2.IntegrityError:
        conn.rollback()
        flash("That email address is already used by another account.", "error")
        return redirect(url_for("main.profile"))
    finally:
        conn.close()

    flash("Your email address has been updated.", "success")
    return redirect(url_for("main.profile"))


# -------------------------
# Login
# -------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "GET":
        return render_template("login.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT *
                FROM users
                WHERE LOWER(username) = LOWER(%s)
                """,
                (username,)
            )

            user = cursor.fetchone()

        if user and check_password_hash(user["password"], password) and not user.get("is_suspended", False):

            # Record successful login
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO login_activity (user_id)
                    VALUES (%s)
                    """,
                    (user["id"],)
                )

            conn.commit()

        else:
            user = None

    finally:
        conn.close()

    if user:

        session.clear()

        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["fullname"] = user["fullname"]

        flash("Login successful.", "success")

        return redirect(url_for("home"))

    flash("Invalid username or password.", "error")

    return redirect(url_for("login"))


# -------------------------
# Private Admin Dashboard
# -------------------------

@app.route("/admin")
def admin_dashboard():

    admin_username = os.environ.get("ADMIN_USERNAME", "").strip().casefold()
    logged_in_username = session.get("username", "").strip().casefold()

    # Only the configured administrator can access this page
    if not admin_username or logged_in_username != admin_username:
        abort(403)

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:

            cursor.execute("""
                SELECT COUNT(*) AS total_users
                FROM users
            """)
            total_users = cursor.fetchone()["total_users"]

            cursor.execute("""
                SELECT
                    COUNT(*) FILTER (WHERE status = 'Lost') AS lost_reports,
                    COUNT(*) FILTER (WHERE status = 'Found') AS found_reports
                FROM items
            """)
            item_counts = cursor.fetchone()

            cursor.execute("""
                SELECT COUNT(*) AS total_logins
                FROM login_activity
            """)
            total_logins = cursor.fetchone()["total_logins"]

            cursor.execute("""
                SELECT
                    users.fullname,
                    users.username,
                    login_activity.login_time
                FROM login_activity
                LEFT JOIN users
                    ON login_activity.user_id = users.id
                ORDER BY login_activity.login_time DESC
                LIMIT 20
            """)
            recent_logins = cursor.fetchall()

            cursor.execute("""
                SELECT id, fullname, username, email, is_suspended, suspension_reason
                FROM users
                ORDER BY created_at DESC, id DESC
            """)
            managed_users = cursor.fetchall()

            cursor.execute("""
                SELECT
                    item_reports.id AS report_id,
                    item_reports.reason,
                    item_reports.details,
                    item_reports.created_at,
                    items.id AS item_id,
                    items.item_name,
                    items.status AS item_status,
                    reporter.fullname AS reporter_name,
                    owner.fullname AS owner_name
                FROM item_reports
                JOIN items ON item_reports.item_id = items.id
                LEFT JOIN users AS reporter ON item_reports.reporter_id = reporter.id
                LEFT JOIN users AS owner ON items.owner_id = owner.id
                WHERE item_reports.status = 'Pending'
                ORDER BY item_reports.created_at DESC
            """)
            reported_posts = cursor.fetchall()

    finally:
        conn.close()

    return render_template(
        "admin.html",
        total_users=total_users,
        total_logins=total_logins,
        lost_reports=item_counts["lost_reports"],
        found_reports=item_counts["found_reports"],
        timedelta=timedelta,
        recent_logins=recent_logins,
        managed_users=managed_users,
        reported_posts=reported_posts,
        admin_username=admin_username
    )


@app.route("/admin/users/<int:user_id>/suspend", methods=["POST"])
def admin_suspend_user(user_id):
    admin_username = os.environ.get("ADMIN_USERNAME", "").strip().casefold()
    logged_in_username = session.get("username", "").strip().casefold()
    if not admin_username or logged_in_username != admin_username:
        abort(403)

    reason = request.form.get("reason", "").strip() or "Inappropriate or policy-violating content"
    if len(reason) > 500:
        reason = reason[:500]

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT username FROM users WHERE id = %s", (user_id,))
            target = cursor.fetchone()
            if target is None:
                abort(404)
            if target["username"].strip().casefold() == admin_username:
                flash("The administrator account cannot be suspended here.", "error")
                return redirect(url_for("admin_dashboard"))

            cursor.execute("""
                UPDATE users
                SET is_suspended = TRUE, suspension_reason = %s
                WHERE id = %s
            """, (reason, user_id))

            # Hide all active listings from a suspended account.
            cursor.execute("""
                UPDATE items
                SET is_resolved = 1
                WHERE owner_id = %s AND is_resolved = 0
            """, (user_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    flash("User account suspended and active listings hidden.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/users/<int:user_id>/restore", methods=["POST"])
def admin_restore_user(user_id):
    admin_username = os.environ.get("ADMIN_USERNAME", "").strip().casefold()
    logged_in_username = session.get("username", "").strip().casefold()
    if not admin_username or logged_in_username != admin_username:
        abort(403)

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT username FROM users WHERE id = %s", (user_id,))
            target = cursor.fetchone()
            if target is None:
                abort(404)
            if target["username"].strip().casefold() == admin_username:
                flash("The administrator account cannot be changed here.", "error")
                return redirect(url_for("admin_dashboard"))

            cursor.execute("""
                UPDATE users
                SET is_suspended = FALSE, suspension_reason = NULL
                WHERE id = %s
            """, (user_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    flash("User account restored. Previously hidden reports remain hidden; the user can submit new reports.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/reports/<int:report_id>/dismiss", methods=["POST"])
def admin_dismiss_report(report_id):

    admin_username = os.environ.get("ADMIN_USERNAME", "").strip().casefold()
    logged_in_username = session.get("username", "").strip().casefold()
    if not admin_username or logged_in_username != admin_username:
        abort(403)

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE item_reports
                SET status = 'Dismissed'
                WHERE id = %s AND status = 'Pending'
            """, (report_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    flash("Report dismissed.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/reports/<int:report_id>/remove", methods=["POST"])
def admin_remove_reported_post(report_id):

    admin_username = os.environ.get("ADMIN_USERNAME", "").strip().casefold()
    logged_in_username = session.get("username", "").strip().casefold()
    if not admin_username or logged_in_username != admin_username:
        abort(403)

    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT item_id
                FROM item_reports
                WHERE id = %s AND status = 'Pending'
            """, (report_id,))
            report = cursor.fetchone()

            if report is None:
                flash("Report not found or already reviewed.", "error")
                return redirect(url_for("admin_dashboard"))

            cursor.execute("""
                UPDATE items SET is_resolved = 1
                WHERE id = %s
            """, (report["item_id"],))

            cursor.execute("""
                UPDATE item_reports SET status = 'Removed'
                WHERE id = %s
            """, (report_id,))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    flash("Reported post hidden from the portal.", "success")
    return redirect(url_for("admin_dashboard"))


# -------------------------
# Logout
# -------------------------

@app.route("/logout")
def logout():

    session.clear()

    flash("You have been logged out.", "success")

    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True)

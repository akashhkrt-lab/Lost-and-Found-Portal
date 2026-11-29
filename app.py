
import os
import re

from dotenv import load_dotenv
load_dotenv()

import psycopg2

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash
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


@app.before_request
def require_login_for_portal():

    public_endpoints = {"home", "login", "register", "static"}

    if request.endpoint in public_endpoints:
        return None

    if not session.get("user_id"):
        flash("Please log in or register to access the portal.", "error")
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

    # Add Cloudinary image URLs to matching items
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
    phone = request.form.get("phone", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirm_password", "")

    if not all([fullname, username, phone, password, confirm_password]):
        flash("Please complete all fields.", "error")
        return redirect(url_for("register"))

    if len(username) < 3:
        flash("Username must contain at least 3 characters.", "error")
        return redirect(url_for("register"))

    if not re.fullmatch(r"[0-9]{10}", phone):
        flash("Enter a valid 10-digit phone number.", "error")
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
            cursor.execute(
                """
                INSERT INTO users (fullname, username, phone, password)
                VALUES (%s, %s, %s, %s)
                RETURNING id, username, fullname
                """,
                (
                    fullname,
                    username,
                    phone,
                    generate_password_hash(password)
                )
            )

            user = cursor.fetchone()

        conn.commit()

    except psycopg2.IntegrityError:
        conn.rollback()
        flash(
            "That username is already registered. Please choose another.",
            "error"
        )
        return redirect(url_for("register"))

    finally:
        conn.close()

    session.clear()
    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["fullname"] = user["fullname"]

    flash("Registration successful. Welcome to Lost & Found!", "success")

    return redirect(url_for("home"))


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

    finally:
        conn.close()

    if user and check_password_hash(user["password"], password):

        session.clear()

        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["fullname"] = user["fullname"]

        flash("Login successful.", "success")

        return redirect(url_for("home"))

    flash("Invalid username or password.", "error")

    return redirect(url_for("login"))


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

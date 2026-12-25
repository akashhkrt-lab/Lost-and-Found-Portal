
import re

from flask import (
    Blueprint, request, jsonify, redirect, url_for,
    flash, session, render_template, abort
)

from models import add_item, get_all_items, get_items_by_status
from database import get_db_connection
from config import save_image, get_image_url, delete_image


main = Blueprint("main", __name__)


def wants_json_response():
    return (
        request.is_json
        or "application/json" in request.headers.get("Accept", "")
    )


def submit_item(status):

    # Make sure the user is logged in
    user_id = session.get("user_id")

    if not user_id:
        if wants_json_response():
            return jsonify({"error": "Please log in first"}), 401

        flash("Please log in before reporting an item.", "error")
        return redirect("/login")

    # Fetch registered contact details from the users table
    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT fullname, email
                FROM users
                WHERE id = %s
            """, (user_id,))

            user = cursor.fetchone()

    finally:
        conn.close()

    if user is None:
        session.clear()

        if wants_json_response():
            return jsonify({"error": "User account not found"}), 401

        flash("Your account could not be found. Please log in again.", "error")
        return redirect("/login")

    registered_name = (user["fullname"] or "").strip()
    registered_email = str(user["email"] or "").strip()

    image_file = request.files.get("image")

    # Contact details are taken automatically from the registered account
    item = {
        "item_name": request.form.get("item_name", "").strip(),
        "category": request.form.get("category", "").strip(),
        "description": request.form.get("description", "").strip(),
        "location": request.form.get("location", "").strip(),
        "date_lost_found": request.form.get("date_lost_found", "").strip(),
        "image": None,
        "status": status,
        "contact_name": registered_name,
        "email": registered_email,
        "contact_method": "Email",
        "additional_details": request.form.get(
            "additional_details", ""
        ).strip(),
        "owner_id": user_id,
    }

    # Validate required item information
    if not all([
        item["item_name"],
        item["category"],
        item["location"],
        item["date_lost_found"],
        item["contact_name"],
        item["email"]
    ]):
        if wants_json_response():
            return jsonify({
                "error": "Please complete all required fields and check your registered contact details"
            }), 400

        flash(
            "Please complete all required fields and check your registered contact details.",
            "error"
        )
        return redirect(
            url_for("lost" if status == "Lost" else "found")
        )

    # Validate the registered email address
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", item["email"]):
        if wants_json_response():
            return jsonify({
                "error": "Your registered email address is invalid. Please update it in your profile."
            }), 400

        flash(
            "Your registered email address is invalid. Please update it in your profile.",
            "error"
        )
        return redirect(
            url_for("lost" if status == "Lost" else "found")
        )

    # Add additional details to the description
    if item["additional_details"]:
        item["description"] = (
            item["description"]
            + "\nAdditional details: "
            + item["additional_details"]
        ).strip()

    try:
        item["image"] = (
            save_image(image_file)
            if image_file and image_file.filename else None
        )

        add_item(item)

    except ValueError as error:
        if wants_json_response():
            return jsonify({"error": str(error)}), 400

        flash(str(error), "error")
        return redirect(
            url_for("lost" if status == "Lost" else "found")
        )

    except Exception:
        if item["image"]:
            try:
                delete_image(item["image"])
            except Exception:
                pass

        if wants_json_response():
            return jsonify({"error": "Failed to save item"}), 500

        flash(
            "Unable to save your report. Please try again.",
            "error"
        )
        return redirect(
            url_for("lost" if status == "Lost" else "found")
        )

    if wants_json_response():
        return jsonify({
            "message": "Item submitted successfully"
        }), 201

    flash(
        f"{status} item report submitted successfully!",
        "success"
    )

    return redirect(url_for("search"))


@main.route("/report-lost", methods=["POST"])
def report_lost():
    return submit_item("Lost")


@main.route("/report-found", methods=["POST"])
def report_found():
    return submit_item("Found")


def serialize_item(row):
    item = dict(row)

    item["date"] = item.get("date_lost_found", "")
    item["image_url"] = get_image_url(item.get("image"))

    return item


@main.route("/api/items", methods=["GET"])
def all_items():
    return jsonify([
        serialize_item(item)
        for item in get_all_items()
    ])


@main.route("/api/items/lost", methods=["GET"])
def lost_items():
    return jsonify([
        serialize_item(item)
        for item in get_items_by_status("Lost")
    ])


@main.route("/api/items/found", methods=["GET"])
def found_items():
    return jsonify([
        serialize_item(item)
        for item in get_items_by_status("Found")
    ])


@main.route("/api/items/<int:item_id>", methods=["GET"])
def get_item(item_id):
    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM items
                WHERE id = %s AND is_resolved = 0
            """, (item_id,))

            item = cursor.fetchone()

    finally:
        conn.close()

    if item is None:
        return jsonify({"error": "Item not found"}), 404

    return jsonify(serialize_item(item))


@main.route("/api/search", methods=["GET"])
def search_items():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip().capitalize()
    location = request.args.get("location", "").strip()

    sql = """
        SELECT *
        FROM items
        WHERE is_resolved = 0
        AND item_name ILIKE %s
    """

    params = [f"%{query}%"]

    if category:
        sql += " AND category ILIKE %s"
        params.append(f"%{category}%")

    if status in ("Lost", "Found"):
        sql += " AND status = %s"
        params.append(status)

    if location:
        sql += " AND location ILIKE %s"
        params.append(f"%{location}%")

    sql += " ORDER BY created_at DESC, id DESC"

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(sql, params)
            items = cursor.fetchall()

    finally:
        conn.close()

    return jsonify([
        serialize_item(item)
        for item in items
    ])


@main.route("/api/items/<int:item_id>/contact", methods=["GET"])
def item_contact(item_id):
    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT contact_name, email, contact_method
                FROM items
                WHERE id = %s
            """, (item_id,))

            item = cursor.fetchone()

    finally:
        conn.close()

    if item is None:
        return jsonify({"error": "Item not found"}), 404

    if not item["email"]:
        return jsonify({
            "contact": "Contact details are not available."
        })

    return jsonify({
        "contact": (
            f"Name: {item['contact_name'] or 'Not provided'} "
            f"| Email: {item['email']}"
        )
    })


@main.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect("/login")

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM items
                WHERE owner_id = %s
                ORDER BY created_at DESC, id DESC
            """, (session["user_id"],))
            items = cursor.fetchall()

            cursor.execute(
                "SELECT email FROM users WHERE id = %s",
                (session["user_id"],)
            )
            account = cursor.fetchone()

    finally:
        conn.close()

    return render_template("profile.html", items=items, email=(account or {}).get("email", ""))


@main.route("/my-items/<int:item_id>/resolve", methods=["POST"])
def resolve_item(item_id):
    if not session.get("user_id"):
        return redirect("/login")

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE items
                SET is_resolved = 1
                WHERE id = %s AND owner_id = %s
            """, (item_id, session["user_id"]))

            affected = cursor.rowcount

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    if affected == 0:
        abort(404)

    flash(
        "Your report has been marked as resolved and removed from active listings.",
        "success"
    )

    return redirect(url_for("main.profile"))


@main.route("/my-items/<int:item_id>/delete", methods=["POST"])
def delete_item(item_id):
    if not session.get("user_id"):
        return redirect("/login")

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT image
                FROM items
                WHERE id = %s AND owner_id = %s
            """, (item_id, session["user_id"]))

            row = cursor.fetchone()

            if row is None:
                abort(404)

            cursor.execute("""
                DELETE FROM items
                WHERE id = %s AND owner_id = %s
            """, (item_id, session["user_id"]))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

    if row["image"]:
        try:
            delete_image(row["image"])
        except Exception:
            pass

    flash("Your report has been deleted.", "success")
    return redirect(url_for("main.profile"))


@main.route("/uploads/<path:filename>", methods=["GET"])
def get_image(filename):
    image_url = get_image_url(filename)

    if not image_url:
        abort(404)

    return redirect(image_url)



@main.route("/api/items/<int:item_id>/report", methods=["POST"])
def report_item(item_id):
    user_id = session.get("user_id")

    if not user_id:
        return jsonify({"error": "Please log in first."}), 401

    data = request.get_json(silent=True) or {}

    reason = str(data.get("reason", "")).strip()
    details = str(data.get("details", "")).strip()

    allowed_reasons = {
        "Inappropriate image",
        "Fake or misleading post",
        "Spam",
        "Abusive content",
        "Other"
    }

    # Validate selected reason
    if reason not in allowed_reasons:
        return jsonify({
            "error": "Please select a valid reason."
        }), 400

    # Validate explanation
    if len(details) > 500:
        return jsonify({
            "error": "Details must be 500 characters or fewer."
        }), 400

    if reason == "Other" and not details:
        return jsonify({
            "error": "Please explain why you are reporting this post."
        }), 400

    # Details are only accepted for Other
    if reason != "Other":
        details = ""

    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:

            # Check whether the item exists
            cursor.execute("""
                SELECT id, owner_id
                FROM items
                WHERE id = %s AND is_resolved = 0
            """, (item_id,))

            item = cursor.fetchone()

            if item is None:
                return jsonify({
                    "error": "This item is no longer available."
                }), 404

            # Prevent reporting your own post
            if item["owner_id"] == user_id:
                return jsonify({
                    "error": "You cannot report your own post."
                }), 400

            # Prevent duplicate pending reports
            cursor.execute("""
                SELECT id
                FROM item_reports
                WHERE item_id = %s
                AND reporter_id = %s
                AND status = 'Pending'
            """, (item_id, user_id))

            if cursor.fetchone():
                return jsonify({
                    "error": "You have already reported this post."
                }), 409

            # Save report
            cursor.execute("""
                INSERT INTO item_reports
                (item_id, reporter_id, reason, details)
                VALUES (%s, %s, %s, %s)
            """, (item_id, user_id, reason, details))

        conn.commit()

    except Exception:
        conn.rollback()

        return jsonify({
            "error": "Unable to submit the report. Please try again."
        }), 500

    finally:
        conn.close()

    return jsonify({
        "message": "Your report has been sent to the administrator."
    }), 201

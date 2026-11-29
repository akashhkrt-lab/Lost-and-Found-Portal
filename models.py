
from database import get_db_connection


def add_item(item):
    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO items (
                    item_name, category, description, location,
                    date_lost_found, image, status, contact_name,
                    phone, contact_method, additional_details, owner_id
                )
                VALUES (
                    %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s
                )
            """, (
                item["item_name"],
                item["category"],
                item["description"],
                item["location"],
                item["date_lost_found"],
                item["image"],
                item["status"],
                item.get("contact_name"),
                item.get("phone"),
                item.get("contact_method", "Phone"),
                item.get("additional_details", ""),
                item["owner_id"]
            ))

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_all_items():
    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM items
                WHERE is_resolved = 0
                ORDER BY created_at DESC, id DESC
            """)

            return cursor.fetchall()

    finally:
        conn.close()


def get_items_by_status(status):
    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT *
                FROM items
                WHERE status = %s
                AND is_resolved = 0
                ORDER BY created_at DESC, id DESC
            """, (status,))

            return cursor.fetchall()

    finally:
        conn.close()

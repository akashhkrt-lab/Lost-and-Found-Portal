
import os
import psycopg2
from psycopg2.extras import RealDictCursor


def get_db_connection():
    database_url = os.environ.get("DATABASE_URL")

    if not database_url:
        raise RuntimeError(
            "DATABASE_URL is missing. Configure your Neon database connection."
        )

    return psycopg2.connect(
        database_url,
        cursor_factory=RealDictCursor,
        sslmode="require"
    )


def initialize_database():
    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id SERIAL PRIMARY KEY,
                    fullname TEXT NOT NULL,
                    username TEXT NOT NULL,
                    email TEXT,
                    password TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                ALTER TABLE users
                ADD COLUMN IF NOT EXISTS email TEXT
            """)

            # Admin moderation: suspended accounts cannot log in or use the portal.
            cursor.execute("""
                ALTER TABLE users
                ADD COLUMN IF NOT EXISTS is_suspended BOOLEAN NOT NULL DEFAULT FALSE
            """)

            cursor.execute("""
                ALTER TABLE users
                ADD COLUMN IF NOT EXISTS suspension_reason TEXT
            """)

            # Older versions required a phone value. It is no longer used.
            cursor.execute("""
                DO $$
                BEGIN
                    IF EXISTS (
                        SELECT 1 FROM information_schema.columns
                        WHERE table_name = 'users' AND column_name = 'phone'
                    ) THEN
                        ALTER TABLE users ALTER COLUMN phone DROP NOT NULL;
                    END IF;
                END $$;
            """)

            cursor.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                users_email_lower_unique
                ON users (LOWER(email))
                WHERE email IS NOT NULL AND email <> ''
            """)

            cursor.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                users_username_lower_unique
                ON users (LOWER(username))
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS items (
                    id SERIAL PRIMARY KEY,
                    item_name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    description TEXT,
                    location TEXT NOT NULL,
                    date_lost_found TEXT NOT NULL,
                    image TEXT,
                    status TEXT NOT NULL CHECK(status IN ('Lost', 'Found')),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    contact_name TEXT,
                    email TEXT,
                    contact_method TEXT DEFAULT 'Email',
                    additional_details TEXT,
                    owner_id INTEGER REFERENCES users(id),
                    is_resolved INTEGER NOT NULL DEFAULT 0
                )
            """)

            cursor.execute("""
                ALTER TABLE items
                ADD COLUMN IF NOT EXISTS contact_name TEXT
            """)

            cursor.execute("""
                ALTER TABLE items
                ADD COLUMN IF NOT EXISTS email TEXT
            """)

            cursor.execute("""
                ALTER TABLE items
                ADD COLUMN IF NOT EXISTS contact_method TEXT DEFAULT 'Email'
            """)

            cursor.execute("""
                ALTER TABLE items
                ADD COLUMN IF NOT EXISTS additional_details TEXT
            """)

            cursor.execute("""
                ALTER TABLE items
                ADD COLUMN IF NOT EXISTS owner_id INTEGER
            """)

            cursor.execute("""
                ALTER TABLE items
                ADD COLUMN IF NOT EXISTS is_resolved INTEGER NOT NULL DEFAULT 0
            """)

            # Admin dashboard login tracking
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS login_activity (
                    id SERIAL PRIMARY KEY,
                    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    login_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS
                login_activity_user_id_index
                ON login_activity(user_id)
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS
                login_activity_time_index
                ON login_activity(login_time DESC)
            """)

            # Reports submitted by users for item listings.
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS item_reports (
                    id SERIAL PRIMARY KEY,
                    item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
                    reporter_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
                    reason TEXT NOT NULL,
                    details TEXT,
                    status TEXT NOT NULL DEFAULT 'Pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            cursor.execute("""
                CREATE INDEX IF NOT EXISTS
                item_reports_status_created_index
                ON item_reports(status, created_at DESC)
            """)

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()

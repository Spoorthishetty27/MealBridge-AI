"""
database.py - SQLite helpers for MealBridge AI.
"""
import sqlite3

DB_NAME = "mealbridge.db"


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK (role IN ('donor', 'ngo')),
        phone TEXT,
        address TEXT,
        lat REAL,
        lng REAL
    );

    CREATE TABLE IF NOT EXISTS donations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        donor_id INTEGER NOT NULL,
        food_name TEXT NOT NULL,
        quantity TEXT NOT NULL,
        expiry_time TEXT,
        pickup_address TEXT,
        lat REAL,
        lng REAL,
        status TEXT NOT NULL DEFAULT 'available',
        accepted_by INTEGER,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (donor_id) REFERENCES users(id),
        FOREIGN KEY (accepted_by) REFERENCES users(id)
    );
    """)
    conn.commit()
    conn.close()


# ---------- Users ----------
def create_user(name, email, password_hash, role, phone, address, lat, lng):
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO users (name, email, password_hash, role, phone, address, lat, lng) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (name, email, password_hash, role, phone, address, lat, lng),
        )
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def get_user_by_email(email):
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    return row


def get_user_by_id(user_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return row


def get_all_ngos():
    conn = get_db()
    rows = conn.execute("SELECT * FROM users WHERE role = 'ngo'").fetchall()
    conn.close()
    return rows


def count_users(role):
    conn = get_db()
    n = conn.execute("SELECT COUNT(*) FROM users WHERE role = ?", (role,)).fetchone()[0]
    conn.close()
    return n


# ---------- Donations ----------
def create_donation(donor_id, food_name, quantity, expiry_time, pickup_address, lat, lng):
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO donations (donor_id, food_name, quantity, expiry_time, pickup_address, lat, lng) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (donor_id, food_name, quantity, expiry_time, pickup_address, lat, lng),
    )
    conn.commit()
    donation_id = cur.lastrowid
    conn.close()
    return donation_id


def get_donation(donation_id):
    conn = get_db()
    row = conn.execute("SELECT * FROM donations WHERE id = ?", (donation_id,)).fetchone()
    conn.close()
    return row


def get_all_donations():
    conn = get_db()
    rows = conn.execute("SELECT * FROM donations ORDER BY created_at DESC").fetchall()
    conn.close()
    return rows


def get_donations_by_donor(donor_id):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM donations WHERE donor_id = ? ORDER BY created_at DESC", (donor_id,)
    ).fetchall()
    conn.close()
    return rows


def get_available_donations():
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM donations WHERE status = 'available' ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return rows


def get_donations_by_ngo(ngo_id):
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM donations WHERE accepted_by = ? ORDER BY created_at DESC", (ngo_id,)
    ).fetchall()
    conn.close()
    return rows


def accept_donation(donation_id, ngo_id):
    """Only succeeds if the donation is still 'available' (prevents double-accept)."""
    conn = get_db()
    cur = conn.execute(
        "UPDATE donations SET status = 'accepted', accepted_by = ? "
        "WHERE id = ? AND status = 'available'",
        (ngo_id, donation_id),
    )
    conn.commit()
    changed = cur.rowcount > 0
    conn.close()
    return changed


def update_donation_status(donation_id, status):
    conn = get_db()
    conn.execute("UPDATE donations SET status = ? WHERE id = ?", (status, donation_id))
    conn.commit()
    conn.close()
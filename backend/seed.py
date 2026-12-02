"""
seed.py - adds sample NGOs, donors and donations (Bengaluru) for testing.
Run from the backend folder:  python seed.py      (safe to run again)
All sample accounts use the password:  test123
"""
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash
import database as db

db.init_db()
PASSWORD = generate_password_hash("test123")

NGOS = [
    ("Akshaya Food Bank",   "akshaya@ngo.test",  "9000000001", "Indiranagar, Bengaluru",  12.9784, 77.6408),
    ("Hope Meals Trust",    "hope@ngo.test",     "9000000002", "Jayanagar, Bengaluru",    12.9250, 77.5938),
    ("Annadaan Foundation", "annadaan@ngo.test", "9000000003", "Malleshwaram, Bengaluru", 13.0035, 77.5710),
    ("Seva Kitchen",        "seva@ngo.test",     "9000000004", "Whitefield, Bengaluru",   12.9698, 77.7500),
]
DONORS = [
    ("Spice Garden Restaurant", "spice@donor.test",     "9100000001", "Koramangala, Bengaluru", 12.9352, 77.6245),
    ("Royal Banquet Hall",      "royal@donor.test",     "9100000002", "MG Road, Bengaluru",     12.9756, 77.6068),
    ("Green Leaf Cafe",         "greenleaf@donor.test", "9100000003", "HSR Layout, Bengaluru",  12.9116, 77.6474),
]

for n, e, p, a, la, lo in NGOS:
    db.create_user(n, e, PASSWORD, "ngo", p, a, la, lo)
for n, e, p, a, la, lo in DONORS:
    db.create_user(n, e, PASSWORD, "donor", p, a, la, lo)

conn = db.get_db()
count = conn.execute("SELECT COUNT(*) FROM donations").fetchone()[0]
conn.close()

if count == 0:
    now = datetime.now()
    for email, food, qty, hours in [
        ("spice@donor.test",     "Veg biryani",    "30 meals", 1.5),
        ("royal@donor.test",     "Wedding buffet", "80 meals", 4),
        ("greenleaf@donor.test", "Sandwiches",     "25 meals", 12),
    ]:
        d = db.get_user_by_email(email)
        expiry = (now + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M")
        db.create_donation(d["id"], food, qty, expiry, d["address"], d["lat"], d["lng"])

print("Sample data added.")
print("NGO logins:   akshaya@ngo.test, hope@ngo.test, annadaan@ngo.test, seva@ngo.test")
print("Donor logins: spice@donor.test, royal@donor.test, greenleaf@donor.test")
print("Password for all: test123")
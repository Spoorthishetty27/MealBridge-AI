"""
app.py - MealBridge AI Flask application (Member 2 owns this file).

Run:  pip install flask
      python app.py
"""
from functools import wraps

from flask import (Flask, flash, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import database as db

# Member 3 will provide matching.py. The app still works without it.
try:
    from matching import rank_ngos_for_donation  # (donation, ngos) -> list of dicts
except ImportError:
    rank_ngos_for_donation = None

import os
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)  # keeps mealbridge.db next to app.py
app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"))
app.secret_key = "change-this-before-the-demo"  # needed for sessions

db.init_db()


# ---------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------
def login_required(role=None):
    """Protect a route. Optionally require role='donor' or 'ngo'."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in first.")
                return redirect(url_for("login"))
            if role and session.get("role") != role:
                flash("You don't have access to that page.")
                return redirect(url_for("index"))
            return view(*args, **kwargs)
        return wrapped
    return decorator


def to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def rows_to_list(rows):
    return [dict(r) for r in rows]


# ---------------------------------------------------------------
# Pages: home, register, login, logout
# ---------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        role = request.form.get("role")  # 'donor' or 'ngo'
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if role not in ("donor", "ngo") or not name or not email or len(password) < 6:
            flash("Fill all fields. Password needs at least 6 characters.")
            return render_template("register.html")

        created = db.create_user(
            name, email, generate_password_hash(password), role,
            request.form.get("phone"), request.form.get("address"),
            to_float(request.form.get("lat")), to_float(request.form.get("lng")),
        )
        if not created:
            flash("That email is already registered.")
            return render_template("register.html")

        flash("Registration successful. Please log in.")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = db.get_user_by_email(email)

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            return redirect(url_for("donor_dashboard" if user["role"] == "donor"
                                    else "ngo_dashboard"))
        flash("Wrong email or password.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ---------------------------------------------------------------
# Donor
# ---------------------------------------------------------------
@app.route("/donor")
@login_required("donor")
def donor_dashboard():
    donations = db.get_donations_by_donor(session["user_id"])
    return render_template("donor.html", donations=donations, name=session["name"])


@app.route("/donate", methods=["POST"])
@login_required("donor")
def donate():
    food_name = request.form.get("food_name", "").strip()
    quantity = request.form.get("quantity", "").strip()
    if not food_name or not quantity:
        flash("Food name and quantity are required.")
        return redirect(url_for("donor_dashboard"))

    donation_id = db.create_donation(
        session["user_id"], food_name, quantity,
        request.form.get("expiry_time"), request.form.get("pickup_address"),
        to_float(request.form.get("lat")), to_float(request.form.get("lng")),
    )
    flash("Donation added!")
    return redirect(url_for("donor_dashboard", new=donation_id))


# ---------------------------------------------------------------
# NGO
# ---------------------------------------------------------------
@app.route("/ngo")
@login_required("ngo")
def ngo_dashboard():
    available = db.get_available_donations()
    mine = db.get_donations_by_ngo(session["user_id"])
    return render_template("ngo.html", available=available, accepted=mine,
                           name=session["name"])


@app.route("/donations/<int:donation_id>/accept", methods=["POST"])
@login_required("ngo")
def accept_donation(donation_id):
    if db.accept_donation(donation_id, session["user_id"]):
        flash("Donation accepted.")
    else:
        flash("Sorry, that donation was already taken.")
    return redirect(url_for("ngo_dashboard"))


@app.route("/donations/<int:donation_id>/status", methods=["POST"])
@login_required("ngo")
def update_status(donation_id):
    new_status = request.form.get("status")
    if new_status not in ("accepted", "picked_up", "delivered"):
        flash("Invalid status.")
        return redirect(url_for("ngo_dashboard"))

    donation = db.get_donation(donation_id)
    if not donation or donation["accepted_by"] != session["user_id"]:
        flash("You can only update donations you accepted.")
        return redirect(url_for("ngo_dashboard"))

    db.update_donation_status(donation_id, new_status)
    flash("Status updated.")
    return redirect(url_for("ngo_dashboard"))


# ---------------------------------------------------------------
# JSON APIs  (Member 1 uses fetch() on these, Member 4 uses them for the map)
# ---------------------------------------------------------------
@app.route("/api/donations")
@login_required()
def api_donations():
    """All currently available donations (for the map and NGO list)."""
    return jsonify(rows_to_list(db.get_available_donations()))


@app.route("/api/ngos")
@login_required()
def api_ngos():
    """NGO locations for the map. Never send password hashes."""
    ngos = [{"id": n["id"], "name": n["name"], "address": n["address"],
             "lat": n["lat"], "lng": n["lng"]} for n in db.get_all_ngos()]
    return jsonify(ngos)


@app.route("/api/donations/<int:donation_id>/matches")
@login_required()
def api_matches(donation_id):
    """Ranked NGO suggestions from Member 3's matching engine."""
    donation = db.get_donation(donation_id)
    if not donation:
        return jsonify({"error": "Donation not found"}), 404
    if rank_ngos_for_donation is None:
        return jsonify({"error": "matching.py not ready yet", "matches": []})

    matches = rank_ngos_for_donation(dict(donation), rows_to_list(db.get_all_ngos()))
    return jsonify({"donation_id": donation_id, "matches": matches})


@app.route("/api/stats")
@login_required()
def api_stats():
    """Simple numbers for Member 4's impact dashboard."""
    conn = db.get_db()
    total = conn.execute("SELECT COUNT(*) FROM donations").fetchone()[0]
    delivered = conn.execute(
        "SELECT COUNT(*) FROM donations WHERE status = 'delivered'").fetchone()[0]
    active = conn.execute(
        "SELECT COUNT(*) FROM donations WHERE status IN ('available','accepted','picked_up')"
    ).fetchone()[0]
    conn.close()
    return jsonify({"total_donations": total, "delivered": delivered, "active": active})

@app.route("/map")
@login_required()
def map_page():
    return render_template("map.html")
    
if __name__ == "__main__":
    app.run(debug=True)
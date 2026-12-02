"""
app.py - MealBridge AI Flask application.
Run:  pip install flask
      python seed.py     (once, adds sample data)
      python app.py
"""
import os
from functools import wraps

from flask import (Flask, flash, jsonify, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import database as db
from matching import (haversine_km, hours_left, parse_quantity,
                      rank_ngos_for_donation, urgency_level)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)  # keeps mealbridge.db next to app.py
app = Flask(__name__, template_folder=os.path.join(BASE_DIR, "templates"),
            static_folder=os.path.join(BASE_DIR, "static"))
app.secret_key = "change-this-before-the-demo"

db.init_db()
URGENCY_ORDER = {"high": 0, "medium": 1, "low": 2, "expired": 3}


# ---------- helpers ----------
def login_required(role=None):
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


def enrich(row):
    """Donation row -> dict with urgency info added."""
    d = dict(row)
    d["urgency"] = urgency_level(d.get("expiry_time"))
    h = hours_left(d.get("expiry_time"))
    d["hours_left"] = round(h, 1) if h is not None else None
    return d


# ---------- pages ----------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        role = request.form.get("role")
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if role not in ("donor", "ngo") or not name or not email or len(password) < 6:
            flash("Fill all fields. Password needs at least 6 characters.")
            return render_template("register.html")
        created = db.create_user(
            name, email, generate_password_hash(password), role,
            request.form.get("phone"), request.form.get("address"),
            to_float(request.form.get("lat")), to_float(request.form.get("lng")))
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
        user = db.get_user_by_email(email)
        if user and check_password_hash(user["password_hash"], request.form.get("password", "")):
            session["user_id"], session["name"], session["role"] = user["id"], user["name"], user["role"]
            return redirect(url_for("donor_dashboard" if user["role"] == "donor" else "ngo_dashboard"))
        flash("Wrong email or password.")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/donor")
@login_required("donor")
def donor_dashboard():
    donations = [enrich(r) for r in db.get_donations_by_donor(session["user_id"])]
    return render_template("donor.html", donations=donations, name=session["name"])


@app.route("/donate", methods=["POST"])
@login_required("donor")
def donate():
    food_name = request.form.get("food_name", "").strip()
    quantity = request.form.get("quantity", "").strip()
    if not food_name or not quantity:
        flash("Food name and quantity are required.")
        return redirect(url_for("donor_dashboard"))
    me = db.get_user_by_id(session["user_id"])
    lat, lng = to_float(request.form.get("lat")), to_float(request.form.get("lng"))
    if lat is None or lng is None:  # fall back to the donor's profile location
        lat, lng = me["lat"], me["lng"]
    db.create_donation(session["user_id"], food_name, quantity,
                       request.form.get("expiry_time"),
                       request.form.get("pickup_address") or me["address"], lat, lng)
    flash("Donation added! Click 'Best NGOs' to see the smart matches.")
    return redirect(url_for("donor_dashboard"))


@app.route("/ngo")
@login_required("ngo")
def ngo_dashboard():
    me = db.get_user_by_id(session["user_id"])
    available = []
    for r in db.get_available_donations():
        d = enrich(r)
        d["distance_km"] = None
        if None not in (me["lat"], me["lng"], d["lat"], d["lng"]):
            d["distance_km"] = round(haversine_km(me["lat"], me["lng"], d["lat"], d["lng"]), 1)
        available.append(d)
    available.sort(key=lambda d: (URGENCY_ORDER[d["urgency"]],
                                  d["distance_km"] if d["distance_km"] is not None else 9999))
    mine = [enrich(r) for r in db.get_donations_by_ngo(session["user_id"])]
    return render_template("ngo.html", available=available, accepted=mine, name=session["name"])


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
    donation = db.get_donation(donation_id)
    if new_status not in ("accepted", "picked_up", "delivered"):
        flash("Invalid status.")
    elif not donation or donation["accepted_by"] != session["user_id"]:
        flash("You can only update donations you accepted.")
    else:
        db.update_donation_status(donation_id, new_status)
        flash("Status updated.")
    return redirect(url_for("ngo_dashboard"))


@app.route("/map")
@login_required()
def map_page():
    return render_template("map.html")


@app.route("/impact")
@login_required()
def impact_page():
    return render_template("impact.html")


# ---------- JSON APIs ----------
@app.route("/api/donations")
@login_required()
def api_donations():
    return jsonify([enrich(r) for r in db.get_available_donations()])


@app.route("/api/ngos")
@login_required()
def api_ngos():
    return jsonify([{"id": n["id"], "name": n["name"], "address": n["address"],
                     "lat": n["lat"], "lng": n["lng"]} for n in db.get_all_ngos()])


@app.route("/api/donations/<int:donation_id>/matches")
@login_required()
def api_matches(donation_id):
    donation = db.get_donation(donation_id)
    if not donation:
        return jsonify({"error": "Donation not found"}), 404
    ngos = [dict(n) for n in db.get_all_ngos()]
    return jsonify({"donation_id": donation_id,
                    "matches": rank_ngos_for_donation(dict(donation), ngos)})


@app.route("/api/stats")
@login_required()
def api_stats():
    rows = db.get_all_donations()
    delivered = [r for r in rows if r["status"] == "delivered"]
    return jsonify({
        "total_donations": len(rows),
        "delivered": len(delivered),
        "active": sum(1 for r in rows if r["status"] in ("available", "accepted", "picked_up")),
        "meals_total": sum(parse_quantity(r["quantity"]) for r in rows),
        "meals_delivered": sum(parse_quantity(r["quantity"]) for r in delivered),
        "donors": db.count_users("donor"),
        "ngos": db.count_users("ngo"),
    })


if __name__ == "__main__":
    app.run(debug=True)
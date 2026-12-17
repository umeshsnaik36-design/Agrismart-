
import os
import sqlite3
import base64
import json
import urllib.parse
from functools import wraps

import requests
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify
)
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env", override=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()


# ==========================================
# CONFIGURATION
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

app = Flask(__name__)

app.secret_key = os.getenv(
    "SECRET_KEY",
    "change-this-secret-key-before-deployment"
)

DB = os.path.join(BASE_DIR, "database.db")


# ==========================================
# DATABASE CONNECTION
# ==========================================

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


# ==========================================
# DATABASE INITIALIZATION
# ==========================================

def init_db():

    with db() as con:

        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            mobile TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'farmer'
        );

        CREATE TABLE IF NOT EXISTS vegetables(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name_en TEXT NOT NULL,
            name_kn TEXT NOT NULL,
            price REAL NOT NULL DEFAULT 0,
            image_url TEXT NOT NULL DEFAULT '',
            unit TEXT NOT NULL DEFAULT 'kg',
            wholesale_price TEXT NOT NULL DEFAULT '',
            retail_price TEXT NOT NULL DEFAULT '',
            category TEXT NOT NULL DEFAULT '',
            photo_term TEXT NOT NULL DEFAULT '',
            icon TEXT NOT NULL DEFAULT '🥬'
        );

        CREATE TABLE IF NOT EXISTS site_settings(
            setting_key TEXT PRIMARY KEY,
            setting_value TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS fertilizers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            price REAL NOT NULL DEFAULT 0,
            description TEXT DEFAULT '',
            image_url TEXT NOT NULL DEFAULT '',
            unit TEXT NOT NULL DEFAULT 'bag'
        );
        """)

        con.execute(
            "INSERT OR IGNORE INTO site_settings(setting_key,setting_value) VALUES(?,?)",
            (
                "farmer_background",
                "https://images.unsplash.com/photo-1592982537447-6f2a6a0b2a4b?w=1800&q=85"
            )
        )

        con.execute(
            "INSERT OR IGNORE INTO site_settings(setting_key,setting_value) VALUES(?,?)",
            (
                "admin_background",
                "https://images.unsplash.com/photo-1500382017468-9049fed747ef?w=1800&q=85"
            )
        )

        # Default admin account
        admin_email = os.getenv(
            "ADMIN_EMAIL",
            "admin@agrismart.com"
        )

        admin_password = os.getenv(
            "ADMIN_PASSWORD",
            "Admin@123"
        )

        exists = con.execute(
            "SELECT id FROM users WHERE email=?",
            (admin_email,)
        ).fetchone()

        if not exists:
            con.execute(
                """
                INSERT INTO users(name,mobile,email,password,role)
                VALUES(?,?,?,?,?)
                """,
                (
                    "AgriSmart Admin",
                    "0000000000",
                    admin_email,
                    generate_password_hash(admin_password),
                    "admin"
                )
            )

        # Database migration
        columns = {
            row[1]
            for row in con.execute(
                "PRAGMA table_info(vegetables)"
            ).fetchall()
        }

        migrations = [
            ("wholesale_price", "TEXT NOT NULL DEFAULT ''"),
            ("retail_price", "TEXT NOT NULL DEFAULT ''"),
            ("category", "TEXT NOT NULL DEFAULT ''"),
            ("photo_term", "TEXT NOT NULL DEFAULT ''"),
            ("icon", "TEXT NOT NULL DEFAULT '🥬'")
        ]

        for col, definition in migrations:
            if col not in columns:
                con.execute(
                    f"ALTER TABLE vegetables ADD COLUMN {col} {definition}"
                )

        # Load vegetable catalogue
        data_path = os.path.join(
            BASE_DIR,
            "vegetable_data.json"
        )

        if os.path.exists(data_path):

            with open(data_path, encoding="utf-8") as f:
                catalog = json.load(f)

            for v in catalog:

                exists = con.execute(
                    "SELECT id FROM vegetables WHERE name_en=?",
                    (v["en"],)
                ).fetchone()

                if not exists:

                    image = (
                        "https://loremflickr.com/480/320/"
                        + urllib.parse.quote(v["photo"])
                    )

                    con.execute(
                        """
                        INSERT INTO vegetables(
                            name_en,name_kn,price,image_url,unit,
                            wholesale_price,retail_price,
                            category,photo_term,icon
                        )
                        VALUES(?,?,?,?,?,?,?,?,?,?)
                        """,
                        (
                            v["en"],
                            v["kn"],
                            0,
                            image,
                            "kg",
                            v["w"],
                            v["r"],
                            v["cat"],
                            v["photo"],
                            v["icon"]
                        )
                    )

        # Sample fertilizers
        if con.execute(
            "SELECT COUNT(*) FROM fertilizers"
        ).fetchone()[0] == 0:

            sample = [
                (
                    "Urea",
                    266,
                    "Nitrogen fertilizer for crop growth.",
                    "https://images.unsplash.com/photo-1589923188900-85dae523342b?w=600"
                ),
                (
                    "DAP",
                    1350,
                    "Phosphorus-rich fertilizer.",
                    "https://images.unsplash.com/photo-1586771107445-d3ca888129ce?w=600"
                ),
                (
                    "NPK",
                    900,
                    "Balanced nitrogen, phosphorus and potassium.",
                    "https://images.unsplash.com/photo-1589923188900-85dae523342b?w=600"
                )
            ]

            for item in sample:
                con.execute(
                    """
                    INSERT INTO fertilizers(
                        name,price,description,image_url
                    )
                    VALUES(?,?,?,?)
                    """,
                    item
                )


# ==========================================
# LOGIN DECORATOR
# ==========================================

def login_required(fn):

    @wraps(fn)
    def wrapper(*args, **kwargs):

        if not session.get("user_id"):

            # AJAX AI Doctor requests must receive JSON
            if (
                request.path == "/ai-doctor"
                and request.method == "POST"
            ):
                return jsonify(
                    success=False,
                    error="Please log in before using AI Doctor."
                ), 401

            flash("Please log in first.", "warning")

            return redirect(url_for("login"))

        return fn(*args, **kwargs)

    return wrapper


# ==========================================
# ADMIN DECORATOR
# ==========================================

def admin_required(fn):

    @wraps(fn)
    def wrapper(*args, **kwargs):

        if session.get("role") != "admin":

            flash("Admin access required.", "danger")

            return redirect(url_for("admin_login"))

        return fn(*args, **kwargs)

    return wrapper


# ==========================================
# HOME PAGE
# ==========================================

@app.route("/")
def home():

    with db() as con:

        setting = con.execute(
            """
            SELECT setting_value
            FROM site_settings
            WHERE setting_key='farmer_background'
            """
        ).fetchone()

    farmer_photo = (
        setting[0]
        if setting
        else "https://images.unsplash.com/photo-1592982537447-6f2a6a0b2a4b?w=1800&q=85"
    )

    return render_template(
        "index.html",
        farmer_photo=farmer_photo
    )


# ==========================================
# FARMER REGISTRATION
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        mobile = request.form.get("mobile", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not all([name, mobile, email, password]) or len(password) < 6:

            flash(
                "Enter all details. Password must be at least 6 characters.",
                "danger"
            )

        else:

            try:

                with db() as con:

                    con.execute(
                        """
                        INSERT INTO users(
                            name,mobile,email,password,role
                        )
                        VALUES(?,?,?,?,?)
                        """,
                        (
                            name,
                            mobile,
                            email,
                            generate_password_hash(password),
                            "farmer"
                        )
                    )

                flash(
                    "Registration successful. Please log in.",
                    "success"
                )

                return redirect(url_for("login"))

            except sqlite3.IntegrityError:

                flash(
                    "This email is already registered.",
                    "danger"
                )

    return render_template("register.html")


# ==========================================
# FARMER LOGIN
# ==========================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get("password", "")

        with db() as con:

            user = con.execute(
                "SELECT * FROM users WHERE email=?",
                (email,)
            ).fetchone()

        if (
            user
            and user["role"] == "farmer"
            and check_password_hash(user["password"], password)
        ):

            session.update(
                user_id=user["id"],
                name=user["name"],
                role="farmer"
            )

            return redirect(url_for("dashboard"))

        flash(
            "Invalid farmer login details.",
            "danger"
        )

    return render_template(
        "login.html",
        title="Farmer Login"
    )


# ==========================================
# ADMIN LOGIN
# ==========================================

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get("password", "")

        with db() as con:

            user = con.execute(
                """
                SELECT * FROM users
                WHERE email=? AND role='admin'
                """,
                (email,)
            ).fetchone()

        if user and check_password_hash(
            user["password"],
            password
        ):

            session.update(
                user_id=user["id"],
                name=user["name"],
                role="admin"
            )

            return redirect(url_for("admin"))

        flash(
            "Invalid admin login details.",
            "danger"
        )

    return render_template(
        "login.html",
        title="Admin Login"
    )


# ==========================================
# LOGOUT
# ==========================================

@app.route("/logout")
def logout():

    session.clear()

    flash("Logged out.", "success")

    return redirect(url_for("home"))


# ==========================================
# FARMER DASHBOARD
# ==========================================

@app.route("/dashboard")
@login_required
def dashboard():

    return render_template("dashboard.html")


# ==========================================
# VEGETABLE MARKET
# ==========================================

@app.route("/vegetables")
@login_required
def vegetables():

    with db() as con:

        items = con.execute(
            "SELECT * FROM vegetables ORDER BY id"
        ).fetchall()

    categories = sorted({
        v["category"]
        for v in items
        if v["category"]
    })

    return render_template(
        "vegetables.html",
        items=items,
        categories=categories
    )


# ==========================================
# FERTILIZERS
# ==========================================

@app.route("/fertilizers")
@login_required
def fertilizers():

    with db() as con:

        items = con.execute(
            "SELECT * FROM fertilizers ORDER BY name"
        ).fetchall()

    return render_template(
        "fertilizers.html",
        items=items
    )


# ==========================================
# WEATHER PAGE
# ==========================================

@app.route("/weather")
@login_required
def weather():

    return render_template("weather.html")


# ==========================================
# WEATHER API
# ==========================================

@app.route("/api/weather")
@login_required
def weather_api():

    city = request.args.get("city", "").strip()

    key = os.getenv("OPENWEATHER_API_KEY")

    if not city:
        return jsonify(error="Enter a city name."), 400

    if not key:
        return jsonify(
            error="Weather API key is not configured. Add OPENWEATHER_API_KEY in .env."
        ), 503

    try:

        r = requests.get(
            "https://api.openweathermap.org/data/2.5/weather",
            params={
                "q": city,
                "appid": key,
                "units": "metric"
            },
            timeout=12
        )

        data = r.json()

        if r.status_code != 200:

            return jsonify(
                error=data.get("message", "City not found.")
            ), r.status_code

        return jsonify(
            city=data["name"],
            country=data["sys"]["country"],
            temperature=data["main"]["temp"],
            feels_like=data["main"]["feels_like"],
            humidity=data["main"]["humidity"],
            wind=data["wind"]["speed"],
            condition=data["weather"][0]["description"].title(),
            icon=data["weather"][0]["icon"]
        )

    except requests.RequestException:

        return jsonify(
            error="Weather service is unavailable. Try again."
        ), 502


# ==========================================
# AI PLANT DOCTOR
# ==========================================

@app.route("/ai-doctor", methods=["GET", "POST"])
@login_required
def ai_doctor():

    # Display AI Doctor page
    if request.method == "GET":

        return render_template("ai_doctor.html")

    # Read farmer input
    question = request.form.get(
        "question", ""
    ).strip()

    language = request.form.get(
        "language", "English"
    ).strip()

    # Accept both frontend field names
    photo = (
        request.files.get("image")
        or request.files.get("photo")
    )

    # Gemini API key
    key = os.getenv(
        "GEMINI_API_KEY", ""
    ).strip()

    if not key:

        return jsonify(
            success=False,
            error="Gemini API key is missing. Add GEMINI_API_KEY to your .env file."
        ), 503

    if not question and (
        not photo or not photo.filename
    ):

        return jsonify(
            success=False,
            error="Enter a question or upload a plant photo."
        ), 400

    try:

        prompt = f"""
You are an agricultural plant-health assistant.

Analyze the farmer's question and uploaded plant image, if provided.

Farmer question:
{question or "Please inspect this plant."}

Answer in {language}.

Include:

1. Likely disease or plant-health problem.
2. Visible symptoms and uncertainty.
3. Possible causes.
4. Safe treatment steps, including organic options.
5. Suitable fertilizer or nutrient advice where relevant.
6. Prevention methods.
7. Safety precautions.

Do not claim certainty if the image is unclear.
Recommend confirmation by a local agricultural expert before applying pesticides.
"""

        parts = [
            {"text": prompt}
        ]

        # Process uploaded image
        if photo and photo.filename:

            raw = photo.read()

            if not raw:

                return jsonify(
                    success=False,
                    error="The uploaded image is empty."
                ), 400

            if len(raw) > 5 * 1024 * 1024:

                return jsonify(
                    success=False,
                    error="Image must be smaller than 5 MB."
                ), 400

            mime = photo.mimetype or ""

            if mime not in {
                "image/jpeg",
                "image/png",
                "image/webp"
            }:

                return jsonify(
                    success=False,
                    error="Please upload a JPG, PNG, or WEBP image."
                ), 400

            parts.append({
                "inline_data": {
                    "mime_type": mime,
                    "data": base64.b64encode(
                        raw
                    ).decode("utf-8")
                }
            })

        # Gemini API endpoint
        gemini_url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            "models/gemini-3.8-flash:generateContent"
        )

        response = requests.post(
            gemini_url,
            params={"key": key},
            json={
                "contents": [
                    {"parts": parts}
                ]
            },
            timeout=60
        )

        try:

            payload = response.json()

        except ValueError:

            return jsonify(
                success=False,
                error="Gemini returned an unreadable response."
            ), 502

        if response.status_code != 200:

            message = payload.get(
                "error", {}
            ).get(
                "message",
                "Gemini request failed."
            )

            return jsonify(
                success=False,
                error=message
            ), response.status_code

        candidates = payload.get("candidates") or []

        if not candidates:

            return jsonify(
                success=False,
                error="Gemini did not return a diagnosis. Try another clear photo."
            ), 502

        answer_parts = candidates[0].get(
            "content", {}
        ).get("parts", [])

        answer = "\n".join(
            part.get("text", "")
            for part in answer_parts
            if part.get("text")
        ).strip()

        if not answer:

            return jsonify(
                success=False,
                error="Gemini returned an empty diagnosis."
            ), 502

        # Successful JSON response
        return jsonify(
            success=True,
            answer=answer
        )

    except requests.Timeout:

        return jsonify(
            success=False,
            error="The AI service took too long to respond. Please try again."
        ), 504

    except requests.RequestException:

        return jsonify(
            success=False,
            error="Could not connect to Gemini. Check your internet connection."
        ), 502

    except Exception as e:

        app.logger.exception("AI Doctor failed")

        return jsonify(
            success=False,
            error=str(e)
        ), 500


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@app.route("/admin")
@admin_required
def admin():

    with db() as con:

        veg = con.execute(
            "SELECT * FROM vegetables ORDER BY id DESC"
        ).fetchall()

        fert = con.execute(
            "SELECT * FROM fertilizers ORDER BY id DESC"
        ).fetchall()

        farmers = con.execute(
            """
            SELECT id,name,mobile,email
            FROM users
            WHERE role='farmer'
            ORDER BY id DESC
            """
        ).fetchall()

        setting = con.execute(
            """
            SELECT setting_value
            FROM site_settings
            WHERE setting_key='farmer_background'
            """
        ).fetchone()

        admin_setting = con.execute(
            """
            SELECT setting_value
            FROM site_settings
            WHERE setting_key='admin_background'
            """
        ).fetchone()

    farmer_photo = (
        setting[0]
        if setting
        else "https://images.unsplash.com/photo-1592982537447-6f2a6a0b2a4b?w=1800&q=85"
    )

    admin_background = (
        admin_setting[0]
        if admin_setting
        else "https://images.unsplash.com/photo-1500382017468-9049fed747ef?w=1800&q=85"
    )

    return render_template(
        "admin.html",
        veg=veg,
        fert=fert,
        farmers=farmers,
        farmer_photo=farmer_photo,
        admin_background=admin_background
    )


# ==========================================
# UPDATE FARMER BACKGROUND
# ==========================================

@app.route("/admin/farmer-background", methods=["POST"])
@admin_required
def save_farmer_background():

    photo_url = request.form.get(
        "farmer_photo", ""
    ).strip()

    if not photo_url.startswith(("https://", "http://")):

        flash(
            "Please enter a valid image URL beginning with http:// or https://.",
            "danger"
        )

    else:

        with db() as con:

            con.execute(
                """
                INSERT INTO site_settings(
                    setting_key,setting_value
                )
                VALUES('farmer_background',?)
                ON CONFLICT(setting_key)
                DO UPDATE SET setting_value=excluded.setting_value
                """,
                (photo_url,)
            )

        flash(
            "Home page farmer background photo updated.",
            "success"
        )

    return redirect(url_for("admin"))


# ==========================================
# UPDATE ADMIN BACKGROUND
# ==========================================

@app.route("/admin/dashboard-background", methods=["POST"])
@admin_required
def save_admin_background():

    photo_url = request.form.get(
        "admin_background", ""
    ).strip()

    if not photo_url.startswith(("https://", "http://")):

        flash(
            "Please enter a valid Admin background image URL beginning with http:// or https://.",
            "danger"
        )

    else:

        with db() as con:

            con.execute(
                """
                INSERT INTO site_settings(
                    setting_key,setting_value
                )
                VALUES('admin_background',?)
                ON CONFLICT(setting_key)
                DO UPDATE SET setting_value=excluded.setting_value
                """,
                (photo_url,)
            )

        flash(
            "Admin Dashboard background photo updated.",
            "success"
        )

    return redirect(url_for("admin"))


# ==========================================
# SAVE / UPDATE VEGETABLE
# ==========================================

@app.route("/admin/vegetable/save", methods=["POST"])
@admin_required
def save_vegetable():

    item_id = request.form.get("id")

    name_en = request.form["name_en"].strip()
    name_kn = request.form["name_kn"].strip()

    wholesale = request.form["wholesale_price"].strip()
    retail = request.form["retail_price"].strip()

    image_url = request.form["image_url"].strip()

    unit = request.form.get("unit", "kg").strip()
    category = request.form.get("category", "").strip()
    photo_term = request.form.get("photo_term", "").strip()

    with db() as con:

        if item_id:

            con.execute(
                """
                UPDATE vegetables
                SET name_en=?,name_kn=?,wholesale_price=?,
                    retail_price=?,image_url=?,unit=?,
                    category=?,photo_term=?
                WHERE id=?
                """,
                (
                    name_en,
                    name_kn,
                    wholesale,
                    retail,
                    image_url,
                    unit,
                    category,
                    photo_term,
                    item_id
                )
            )

        else:

            con.execute(
                """
                INSERT INTO vegetables(
                    name_en,name_kn,price,image_url,unit,
                    wholesale_price,retail_price,category,photo_term
                )
                VALUES(?,?,0,?,?,?,?,?,?)
                """,
                (
                    name_en,
                    name_kn,
                    image_url,
                    unit,
                    wholesale,
                    retail,
                    category,
                    photo_term
                )
            )

    flash("Vegetable saved.", "success")

    return redirect(url_for("admin"))


# ==========================================
# DELETE VEGETABLE
# ==========================================

@app.route("/admin/vegetable/delete/<int:item_id>", methods=["POST"])
@admin_required
def delete_vegetable(item_id):

    with db() as con:

        con.execute(
            "DELETE FROM vegetables WHERE id=?",
            (item_id,)
        )

    flash("Vegetable deleted.", "success")

    return redirect(url_for("admin"))


# ==========================================
# SAVE / UPDATE FERTILIZER
# ==========================================

@app.route("/admin/fertilizer/save", methods=["POST"])
@admin_required
def save_fertilizer():

    item_id = request.form.get("id")

    values = (
        request.form["name"].strip(),
        float(request.form["price"]),
        request.form.get("description", "").strip(),
        request.form["image_url"].strip(),
        request.form.get("unit", "bag").strip()
    )

    with db() as con:

        if item_id:

            con.execute(
                """
                UPDATE fertilizers
                SET name=?,price=?,description=?,image_url=?,unit=?
                WHERE id=?
                """,
                (*values, item_id)
            )

        else:

            con.execute(
                """
                INSERT INTO fertilizers(
                    name,price,description,image_url,unit
                )
                VALUES(?,?,?,?,?)
                """,
                values
            )

    flash("Fertilizer saved.", "success")

    return redirect(url_for("admin"))


# ==========================================
# DELETE FERTILIZER
# ==========================================

@app.route("/admin/fertilizer/delete/<int:item_id>", methods=["POST"])
@admin_required
def delete_fertilizer(item_id):

    with db() as con:

        con.execute(
            "DELETE FROM fertilizers WHERE id=?",
            (item_id,)
        )

    flash("Fertilizer deleted.", "success")

    return redirect(url_for("admin"))


# ==========================================
# UPDATE FARMER DETAILS
# ==========================================

@app.route("/admin/farmer/update", methods=["POST"])
@admin_required
def update_farmer():

    user_id = request.form.get("id", type=int)

    name = request.form.get(
        "name", ""
    ).strip()

    mobile = request.form.get(
        "mobile", ""
    ).strip()

    email = request.form.get(
        "email", ""
    ).strip().lower()

    if not user_id or not name or not mobile or not email:

        flash(
            "Please enter the farmer name, mobile number and email.",
            "danger"
        )

        return redirect(url_for("admin"))

    try:

        with db() as con:

            cur = con.execute(
                """
                UPDATE users
                SET name=?, mobile=?, email=?
                WHERE id=? AND role='farmer'
                """,
                (name, mobile, email, user_id)
            )

            if cur.rowcount == 0:

                flash(
                    "Farmer account was not found.",
                    "danger"
                )

            else:

                flash(
                    "Farmer details updated successfully.",
                    "success"
                )

    except sqlite3.IntegrityError:

        flash(
            "That email address is already used by another account.",
            "danger"
        )

    return redirect(url_for("admin"))


# ==========================================
# DELETE FARMER
# ==========================================

@app.route("/admin/farmer/delete/<int:user_id>", methods=["POST"])
@admin_required
def delete_farmer(user_id):

    with db() as con:

        con.execute(
            """
            DELETE FROM users
            WHERE id=? AND role='farmer'
            """,
            (user_id,)
        )

    flash("Farmer account deleted.", "success")

    return redirect(url_for("admin"))


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":

    init_db()

    app.run(
        debug=True
    )

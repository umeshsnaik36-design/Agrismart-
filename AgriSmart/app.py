import smtplib
from email.message import EmailMessage
import ast
import re
import secrets
import time
import os
import sqlite3
import base64
import json
import urllib.parse
import requests

from pathlib import Path
from functools import wraps
from dotenv import load_dotenv

from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash, jsonify
)

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")
print("Gemini key:", bool(os.getenv("GEMINI_API_KEY")))
print("Groq key:", bool(os.getenv("GROQ_API_KEY")))
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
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
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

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
# TEXTBEE SMS FUNCTION
# ==========================================

def send_textbee_sms(mobile, message):
    api_key = os.getenv("TEXTBEE_API_KEY", "").strip()

    if not api_key:
        raise RuntimeError("TextBee API key is missing.")

    digits = "".join(ch for ch in str(mobile) if ch.isdigit())

    if len(digits) == 10:
        phone = "+91" + digits
    elif len(digits) == 12 and digits.startswith("91"):
        phone = "+" + digits
    else:
        raise ValueError("Invalid Indian mobile number.")

    response = requests.post(
        "https://api.textbee.dev/api/v1/gateway/send-sms",
        headers={
            "x-api-key": api_key,
            "Content-Type": "application/json"
        },
        json={
            "recipients": [phone],
            "message": message
        },
        timeout=20
    )

    if not response.ok:
        raise RuntimeError(
            f"TextBee HTTP {response.status_code}: {response.text[:300]}"
        )

    return response.json()
# ==========================================
# AGRISMART EMAIL FUNCTION
# ==========================================

def send_agrismart_email(to_email, subject, body):

    sender = os.getenv("MAIL_SENDER", "").strip()
    app_password = os.getenv("MAIL_APP_PASSWORD", "").replace(" ", "").strip()

    if not sender or not app_password:
        raise RuntimeError("Email settings are missing in .env")

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    with smtplib.SMTP_SSL(
        "smtp.gmail.com", 465, timeout=30
    ) as server:
        server.login(sender, app_password)
        server.send_message(msg)

    return True

    api_key = os.getenv("TEXTBEE_API_KEY", "").strip()

    if not api_key:
        raise RuntimeError("TextBee API key is missing.")

    digits = "".join(
        ch for ch in str(mobile) if ch.isdigit()
    )

    if len(digits) == 10:
        phone = "+91" + digits
    elif len(digits) == 12 and digits.startswith("91"):
        phone = "+" + digits
    else:
        raise ValueError("Invalid Indian mobile number.")

    response = requests.post(
        "https://api.textbee.dev/api/v1/gateway/send-sms",
        headers={
            "x-api-key": api_key,
            "Content-Type": "application/json"
        },
        json={
            "recipients": [phone],
            "message": message
        },
        timeout=20
    )

    if not response.ok:
        raise RuntimeError(
            "TextBee error: " + response.text[:200]
        )

    return response.json()
# ==========================================
# ADMIN PRODUCT PHOTO UPLOAD
# ==========================================

MAX_IMAGE_SIZE = 5 * 1024 * 1024

def save_catalogue_photo(upload, folder_name):

    if not upload or not upload.filename:
        return None

    extension = Path(upload.filename).suffix.lower().lstrip(".")

    allowed_types = {
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
        "webp": "image/webp"
    }

    if extension not in allowed_types:
        raise ValueError("Upload JPG, JPEG, PNG or WEBP only.")

    if upload.mimetype != allowed_types[extension]:
        raise ValueError("Invalid image format.")

    upload.stream.seek(0, os.SEEK_END)
    size = upload.stream.tell()
    upload.stream.seek(0)

    if size <= 0 or size > MAX_IMAGE_SIZE:
        raise ValueError("Photo must be smaller than 5 MB.")

    folder = os.path.join(
        BASE_DIR, "static", "uploads", folder_name
    )

    os.makedirs(folder, exist_ok=True)

    filename = secrets.token_hex(16) + "." + extension

    upload.save(os.path.join(folder, filename))

    return url_for(
        "static",
        filename=f"uploads/{folder_name}/{filename}"
    )


def validate_image_url(value):

    value = (value or "").strip()

    if not value:
        return ""

    if value.startswith(("https://", "http://", "/static/")):
        return value

    raise ValueError("Enter a valid image URL.")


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

               # FERTILIZER DATABASE MIGRATION
        fertilizer_columns = {
            row[1]
            for row in con.execute(
                "PRAGMA table_info(fertilizers)"
            ).fetchall()
        }

        fertilizer_migrations = [
            ("name_kn", "TEXT NOT NULL DEFAULT ''"),
            ("brand", "TEXT NOT NULL DEFAULT ''"),
            ("pack", "TEXT NOT NULL DEFAULT ''")
        ]

        for col, definition in fertilizer_migrations:
            if col not in fertilizer_columns:
                con.execute(
                    f"ALTER TABLE fertilizers ADD COLUMN {col} {definition}"
                )

        # IMPORT OLD FERTILIZER LIST
        # Keep the old fertilizers.html until this import is completed.
        legacy_template = (
            Path(BASE_DIR) / "templates" / "fertilizers.html"
        )

        if legacy_template.exists():
            old_html = legacy_template.read_text(encoding="utf-8")

            match = re.search(
                r"const\s+fertilizers\s*=\s*(\[.*?\]);",
                old_html,
                re.DOTALL
            )

            if match:
                try:
                    products = ast.literal_eval(match.group(1))
                except (SyntaxError, ValueError):
                    products = []

                for index, product in enumerate(products, start=1):

                    if not isinstance(product, (list, tuple)) or len(product) < 5:
                        continue

                    name_en, name_kn, brand, pack, raw_price = product[:5]

                    name_en = str(name_en).strip()
                    name_kn = str(name_kn).strip()
                    brand = str(brand).strip()
                    pack = str(pack).strip()

                    if not name_en:
                        continue

                    try:
                        price = float(
                            str(raw_price).replace("₹", "").replace(",", "").strip()
                        )
                    except (ValueError, TypeError):
                        price = 0

                    photo_path = os.path.join(
                        BASE_DIR,
                        "static",
                        "uploads",
                        "fertilizers",
                        f"fertilizer-{index}.jpg"
                    )

                    local_photo = (
                        f"/static/uploads/fertilizers/fertilizer-{index}.jpg"
                        if os.path.isfile(photo_path)
                        else ""
                    )

                    existing = con.execute(
                        """
                        SELECT id, name_kn, brand, pack, price, image_url
                        FROM fertilizers
                        WHERE lower(name) = lower(?)
                        """,
                        (name_en,)
                    ).fetchone()

                    if existing:
                        image_url = existing["image_url"] or ""

                        if (
                            "photo-1589923188900" in image_url
                            or "photo-1586771107445" in image_url
                        ):
                            image_url = local_photo
                        elif not image_url:
                            image_url = local_photo

                        con.execute(
                            """
                            UPDATE fertilizers
                            SET name_kn=?, brand=?, pack=?,
                                price=?, image_url=?
                            WHERE id=?
                            """,
                            (
                                existing["name_kn"] or name_kn,
                                existing["brand"] or brand,
                                existing["pack"] or pack,
                                existing["price"] if existing["price"] > 0 else price,
                                image_url,
                                existing["id"]
                            )
                        )
                    else:
                        con.execute(
                            """
                            INSERT INTO fertilizers(
                                name, name_kn, brand, pack,
                                price, description, image_url, unit
                            )
                            VALUES(?,?,?,?,?,?,?,?)
                            """,
                            (
                                name_en,
                                name_kn,
                                brand,
                                pack,
                                price,
                                "",
                                local_photo,
                                "bag"
                            )
                        )

                print("Fertilizer catalogue import completed.")
            else:
                print("WARNING: Old fertilizer list was not found.")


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

    print("FARMER BACKGROUND:", farmer_photo)

    return render_template(
        "login.html",
        title="Farmer Login",
        farmer_photo=farmer_photo
    )



# ==========================================
# FARMER REGISTRATION WITH SMS AND EMAIL
# ==========================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        mobile = request.form.get("mobile", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Validate details
        if not all([name, mobile, email, password]) or len(password) < 6:

            flash(
                "Enter all details. Password must be at least 6 characters.",
                "danger"
            )

            return render_template("register.html")

        # Save farmer account
        try:

            with db() as con:

                con.execute(
                    """
                    INSERT INTO users(
                        name, mobile, email, password, role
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

        except sqlite3.IntegrityError:

            flash(
                "This email is already registered.",
                "danger"
            )

            return render_template("register.html")

        # ==========================================
        # SEND WELCOME SMS
        # ==========================================
        sms_sent = False
        email_sent = False
        message = (
            f"Hello {name}! Your AgriSmart farmer "
            "registration was successful. "
            "Thank you for joining AgriSmart."
        )

        try:
            send_textbee_sms(mobile, message)
            sms_sent = True

        except Exception:
            app.logger.exception("Welcome SMS failed")

        # ==========================================
        # SEND WELCOME EMAIL
        # ==========================================

        try:
            send_agrismart_email(
                email,
                "AgriSmart Registration Successful",
                f"""
ನಮಸ್ಕಾರ {name},

AgriSmart ವೆಬ್‌ಸೈಟ್‌ಗೆ ನಿಮ್ಮ ನೋಂದಣಿ ಯಶಸ್ವಿಯಾಗಿದೆ.

ನಮ್ಮ ಸೇವೆಯನ್ನು ಬಳಸಿದ್ದಕ್ಕಾಗಿ ಧನ್ಯವಾದಗಳು.

ಶುಭಾಶಯಗಳು,
AgriSmart ತಂಡ
"""
            )
            email_sent = True

        except Exception:
            app.logger.exception("Registration email failed")

        # ==========================================
        # SHOW REGISTRATION STATUS
        # ==========================================

        if sms_sent and email_sent:

            flash(
                "Registration successful! SMS and Email sent.",
                "success"
            )

        elif sms_sent:

            flash(
                "Registration successful! Welcome SMS sent.",
                "success"
            )

        elif email_sent:

            flash(
                "Registration successful! Welcome Email sent.",
                "success"
            )

        else:

            flash(
                "Registration successful, but SMS and Email could not be sent.",
                "warning"
            )

        return redirect(url_for("login"))

    return render_template("register.html")
# ==========================================
# FARMER LOGIN
# ==========================================



@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")

        with db() as con:
            user = con.execute(
                """
                SELECT * FROM users
                WHERE role = 'farmer'
                AND (LOWER(email) = LOWER(?) OR mobile = ?)
                """,
                (identifier, identifier)
            ).fetchone()

        if user and check_password_hash(user["password"], password):

            session.update(
                user_id=user["id"],
                name=user["name"],
                role="farmer"
            )

            return redirect(url_for("dashboard"))

        flash("Invalid farmer login details.", "danger")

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

    print("FARMER BACKGROUND:", farmer_photo)

    return render_template(
        "login.html",
        title="Farmer Login",
        farmer_photo=farmer_photo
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
def fertilizers_page():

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
def ai_doctor():

    if request.method == "GET":
        return render_template("ai_doctor.html")

    try:
        question = request.form.get("question", "").strip()
        photo = request.files.get("image")
        language = request.form.get("language", "English").strip()
        mode = request.form.get("mode", "diagnosis").strip().lower()

        key = os.getenv("GEMINI_API_KEY")

        if not key:
            return jsonify(
                success=False,
                error="Gemini API key is missing. Check your .env file."
            ), 500

        # Selected response language
        if language == "Kannada":
            language_instruction = """
Respond completely in natural, simple Kannada.
Use Kannada script only.
Translate all headings, disease explanations, treatments,
fertilizer advice and safety instructions into Kannada.
Do not give the answer in English.
"""

        elif language == "Both":
            language_instruction = """
Respond in BOTH English and Kannada.
For every heading and every explanation:
First write the English version, followed immediately
by its complete Kannada translation.
Do not omit any treatment or fertilizer information
from either language.
"""

        else:
            language_instruction = """
Respond completely in simple English.
Do not mix Kannada into the answer.
"""

        # Diagnosis mode
        if mode == "diagnosis":

            if not photo or not photo.filename:
                return jsonify(
                    success=False,
                    error="Please upload a plant image for diagnosis."
                ), 400

            prompt = f"""
You are an expert AI Plant Doctor for farmers.

Carefully inspect the uploaded plant image.

Farmer's question:
{question or "Identify the plant disease and provide a complete solution."}

Automatically provide a complete diagnosis and solution.

Include these sections:

1. Plant identification and likely disease.
2. Visible symptoms and diagnostic uncertainty.
3. Possible causes of the disease.
4. Immediate treatment steps.
5. Organic treatment options where appropriate.
6. Suitable fertilizer and nutrient recommendations.
7. Prevention and future care.
8. Safety precautions.

IMPORTANT:
- Identify the disease only when supported by visible evidence.
- If uncertain, explain possible diseases instead of guessing.
- Give practical steps a farmer can follow.
- Do not invent fertilizer or pesticide dosages.
- Recommend expert confirmation before chemical treatment.
- Give a useful solution automatically; do not just describe symptoms.

{language_instruction}
"""

        # Chatbot mode
        elif mode == "chat":

            if not question:
                return jsonify(
                    success=False,
                    error="Please enter your question."
                ), 400

            prompt = f"""
You are the AgriSmart AI Plant Doctor chatbot.

Answer the farmer's follow-up question using the plant
diagnosis and conversation context supplied below.

Farmer's question and previous diagnosis context:
{question}

Your responsibilities:
1. Understand the previous plant diagnosis.
2. Give direct, practical solutions.
3. Explain treatment steps clearly.
4. Recommend suitable fertilizer and nutrients when relevant.
5. Explain how and when to apply treatments safely.
6. Answer questions about disease symptoms and prevention.
7. If the diagnosis context is missing, ask for the plant
   disease details or a plant photo.
8. Never claim a treatment is guaranteed.
9. Do not invent chemical dosages.

Give a complete and useful answer.
Do not unnecessarily ask the farmer to upload the same
plant photo again when diagnosis context is available.

{language_instruction}
"""

        else:
            return jsonify(
                success=False,
                error="Invalid request mode."
            ), 400

        # Prepare Gemini content
        parts = [{"text": prompt}]

        # Attach image if supplied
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

            if mime not in (
                "image/jpeg",
                "image/png",
                "image/webp"
            ):
                return jsonify(
                    success=False,
                    error="Upload JPG, PNG or WEBP image."
                ), 400

            parts.append({
                "inline_data": {
                    "mime_type": mime,
                    "data": base64.b64encode(raw).decode("utf-8")
                }
            })

        # Gemini API endpoint
        gemini_url = (
            "https://generativelanguage.googleapis.com/v1beta/"
            "models/gemini-3.1-flash-lite:generateContent"
        )

        response = requests.post(
            gemini_url,
            headers={
                "x-goog-api-key": key,
                "Content-Type": "application/json"
            },
            json={
                "contents": [
                    {"parts": parts}
                ],
                "generationConfig": {
                    "temperature": 0.3,
                    "maxOutputTokens": 4096
                }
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
                error="No answer received from Gemini. Please try again."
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
                error="Gemini returned an empty answer."
            ), 502

        return jsonify(
            success=True,
            answer=answer
        )

    except requests.Timeout:
        return jsonify(
            success=False,
            error="AI service timed out. Please try again."
        ), 504

    except requests.RequestException:
        app.logger.exception("Gemini connection failed")
        return jsonify(
            success=False,
            error="Could not connect to Gemini. Check your internet."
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
# UPDATE ADMIN BACKGROUND
# ==========================================

@app.route("/admin/dashboard-background", methods=["POST"])
@admin_required
def save_admin_background():

    photo = request.files.get("admin_background")

    if not photo or not photo.filename:
        flash("Please select a background photo.", "danger")
        return redirect(url_for("admin"))

    extension = photo.filename.rsplit(".", 1)[-1].lower()

    if extension not in {"jpg", "jpeg", "png"}:
        flash("Only JPG, JPEG and PNG images are allowed.", "danger")
        return redirect(url_for("admin"))

    if photo.mimetype not in ("image/jpeg", "image/png"):
        flash("Invalid image format.", "danger")
        return redirect(url_for("admin"))

    try:
        upload_folder = os.path.join(BASE_DIR, "static", "uploads")
        os.makedirs(upload_folder, exist_ok=True)

        filename = secure_filename("admin_background." + extension)
        file_path = os.path.join(upload_folder, filename)

        photo.save(file_path)

        image_path = "/static/uploads/" + filename

        with db() as con:
            con.execute(
                """
                INSERT INTO site_settings(setting_key, setting_value)
                VALUES('admin_background', ?)
                ON CONFLICT(setting_key)
                DO UPDATE SET setting_value=excluded.setting_value
                """,
                (image_path,)
            )

        flash("Admin background photo uploaded successfully!", "success")

    except Exception as e:
        app.logger.exception("Admin background upload failed")
        flash(f"Upload error: {e}", "danger")

    return redirect(url_for("admin"))
# ==========================================
# SAVE FARMER LOGIN BACKGROUND
# ==========================================

@app.route("/admin/farmer-background", methods=["POST"])
@admin_required
def save_farmer_background():

    photo = request.files.get("farmer_photo")

    if not photo or not photo.filename:
        flash("Please select a farmer background photo.", "danger")
        return redirect(url_for("admin"))

    extension = photo.filename.rsplit(".", 1)[-1].lower()

    if extension not in {"jpg", "jpeg", "png"}:
        flash("Only JPG, JPEG and PNG images are allowed.", "danger")
        return redirect(url_for("admin"))

    if photo.mimetype not in ("image/jpeg", "image/png"):
        flash("Invalid image format.", "danger")
        return redirect(url_for("admin"))

    try:
        upload_folder = os.path.join(BASE_DIR, "static", "uploads")
        os.makedirs(upload_folder, exist_ok=True)

        filename = secure_filename("farmer_background." + extension)
        file_path = os.path.join(upload_folder, filename)

        photo.save(file_path)

        image_path = "/static/uploads/" + filename

        with db() as con:
            con.execute(
                """
                INSERT INTO site_settings(setting_key, setting_value)
                VALUES('farmer_background', ?)
                ON CONFLICT(setting_key)
                DO UPDATE SET setting_value=excluded.setting_value
                """,
                (image_path,)
            )

        flash("Farmer background photo uploaded successfully!", "success")

    except Exception as e:
        app.logger.exception("Farmer background upload failed")
        flash(f"Upload error: {e}", "danger")

    return redirect(url_for("admin"))
# ==========================================
# SAVE / UPDATE VEGETABLE
# ==========================================

@app.route("/admin/vegetable/save", methods=["POST"])
@admin_required
def save_vegetable():

    item_id = request.form.get("id", "").strip()

    name_en = request.form.get("name_en", "").strip()
    name_kn = request.form.get("name_kn", "").strip()

    wholesale = request.form.get("wholesale_price", "").strip()
    retail = request.form.get("retail_price", "").strip()

    unit = request.form.get("unit", "kg").strip()
    category = request.form.get("category", "").strip()
    photo_term = request.form.get("photo_term", "").strip()

    if not name_en or not name_kn:
        flash("Enter English and Kannada vegetable names.", "danger")
        return redirect(url_for("admin"))

    try:
        wholesale = float(wholesale)
        retail = float(retail)

        if wholesale < 0 or retail < 0:
            raise ValueError("Prices cannot be negative.")

        if not unit:
            raise ValueError("Please enter the unit.")

        with db() as con:

            old_item = None

            if item_id:
                old_item = con.execute(
                    "SELECT image_url FROM vegetables WHERE id=?",
                    (item_id,)
                ).fetchone()

                if not old_item:
                    raise ValueError("Vegetable not found.")

            # PHOTO UPLOAD
            photo = request.files.get("photo")

            if photo and photo.filename:
                image_url = save_catalogue_photo(
                    photo, "vegetables"
                )
            else:
                image_url = validate_image_url(
                    request.form.get("image_url", "")
                )

                # Keep existing photo
                if not image_url and old_item:
                    image_url = old_item["image_url"]

            # UPDATE EXISTING VEGETABLE
            if item_id:

                con.execute(
                    """
                    UPDATE vegetables
                    SET name_en=?,
                        name_kn=?,
                        price=?,
                        wholesale_price=?,
                        retail_price=?,
                        image_url=?,
                        unit=?,
                        category=?,
                        photo_term=?
                    WHERE id=?
                    """,
                    (
                        name_en,
                        name_kn,
                        retail,
                        wholesale,
                        retail,
                        image_url,
                        unit,
                        category,
                        photo_term,
                        item_id
                    )
                )

            # ADD NEW VEGETABLE
            else:

                con.execute(
                    """
                    INSERT INTO vegetables(
                        name_en,
                        name_kn,
                        price,
                        image_url,
                        unit,
                        wholesale_price,
                        retail_price,
                        category,
                        photo_term
                    )
                    VALUES(?,?,?,?,?,?,?,?,?)
                    """,
                    (
                        name_en,
                        name_kn,
                        retail,
                        image_url,
                        unit,
                        wholesale,
                        retail,
                        category,
                        photo_term
                    )
                )

        flash("Vegetable saved successfully!", "success")

    except ValueError as e:
        flash(str(e), "danger")

    except Exception:
        app.logger.exception("Vegetable save failed")
        flash("Could not save vegetable. Check application log.", "danger")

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
# DELETE VEGETABLE
# ==========================================

@app.route("/admin/vegetable/delete/<int:item_id>", methods=["POST"])
@admin_required
def delete_vegetable(item_id):

    try:
        with db() as con:
            con.execute(
                "DELETE FROM vegetables WHERE id=?",
                (item_id,)
            )

        flash("Vegetable deleted successfully!", "success")

    except Exception:
        app.logger.exception("Vegetable deletion failed")
        flash("Could not delete vegetable.", "danger")

    return redirect(url_for("admin"))
# ==========================================
# SAVE / UPDATE FERTILIZER
# ==========================================

@app.route("/admin/fertilizer/save", methods=["POST"])
@admin_required
def save_fertilizer():

    item_id = request.form.get("id", "").strip()

    name = request.form.get("name", "").strip()
    name_kn = request.form.get("name_kn", "").strip()
    brand = request.form.get("brand", "").strip()
    pack = request.form.get("pack", "").strip()
    description = request.form.get("description", "").strip()
    unit = request.form.get("unit", "bag").strip()

    try:
        price = float(request.form.get("price", "0").replace(",", ""))

        if price < 0:
            raise ValueError("Price cannot be negative.")

        if not name:
            raise ValueError("Enter the fertilizer name.")

        with db() as con:

            old_item = None

            if item_id:
                old_item = con.execute(
                    "SELECT image_url FROM fertilizers WHERE id=?",
                    (item_id,)
                ).fetchone()

                if not old_item:
                    raise ValueError("Fertilizer not found.")

            photo = request.files.get("photo")

            if photo and photo.filename:
                image_url = save_catalogue_photo(photo, "fertilizers")
            else:
                image_url = validate_image_url(
                    request.form.get("image_url", "")
                )

                if not image_url and old_item:
                    image_url = old_item["image_url"]

            if item_id:
                con.execute(
                    """
                    UPDATE fertilizers
                    SET name=?, name_kn=?, brand=?, pack=?,
                        price=?, description=?, image_url=?, unit=?
                    WHERE id=?
                    """,
                    (
                        name, name_kn, brand, pack,
                        price, description, image_url, unit, item_id
                    )
                )
            else:
                con.execute(
                    """
                    INSERT INTO fertilizers(
                        name, name_kn, brand, pack,
                        price, description, image_url, unit
                    )
                    VALUES(?,?,?,?,?,?,?,?)
                    """,
                    (
                        name, name_kn, brand, pack,
                        price, description, image_url, unit
                    )
                )

        flash("Fertilizer saved successfully!", "success")

    except ValueError as e:
        flash(str(e), "danger")

    except Exception:
        app.logger.exception("Fertilizer save failed")
        flash("Could not save fertilizer. Check the application log.", "danger")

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
# ==========================================
# FORGOT PASSWORD OTP TABLE
# ==========================================

def ensure_password_reset_table():

    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS password_reset_otps (
                user_id INTEGER PRIMARY KEY,
                otp_hash TEXT NOT NULL,
                expires_at REAL NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                sent_at REAL NOT NULL
            )
        """)


# ==========================================
# FORGOT PASSWORD - SEND SMS OTP
# ==========================================

@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():

    ensure_password_reset_table()

    if request.method == "POST":

        identifier = request.form.get("identifier", "").strip()

        if not identifier:
            flash("Enter your registered mobile number or email.", "danger")
            return render_template("forgot_password.html")

        with db() as con:

            user = con.execute("""
    SELECT id, name, mobile, email
    FROM users
    WHERE role = 'farmer'
    AND (LOWER(email) = LOWER(?) OR mobile = ?)
""", (identifier, identifier)).fetchone()

        if not user:
            flash("Farmer account not found. Please check your details.", "danger")
            return render_template("forgot_password.html")

        now = time.time()

        # Prevent repeated OTP requests within 60 seconds
        with db() as con:
            previous = con.execute("""
                SELECT sent_at
                FROM password_reset_otps
                WHERE user_id = ?
            """, (user["id"],)).fetchone()

        if previous and now - previous["sent_at"] < 60:

            session["reset_user_id"] = user["id"]

            flash("Please wait 60 seconds before requesting another OTP.", "warning")
            return redirect(url_for("reset_password"))

        # Generate a six-digit OTP
        otp = str(secrets.randbelow(900000) + 100000)

        # Store only the hashed OTP
        with db() as con:
            con.execute("""
                INSERT INTO password_reset_otps
                (user_id, otp_hash, expires_at, attempts, sent_at)
                VALUES (?, ?, ?, 0, ?)
                ON CONFLICT(user_id) DO UPDATE SET
                    otp_hash = excluded.otp_hash,
                    expires_at = excluded.expires_at,
                    attempts = 0,
                    sent_at = excluded.sent_at
            """, (
                user["id"],
                generate_password_hash(otp),
                now + 300,
                now
            ))


           # ==========================================
        # SEND OTP TO SMS AND EMAIL
        # ==========================================

        sms_sent = False
        email_sent = False

        message = (
            f"Your AgriSmart password reset OTP is {otp}. "
            "It expires in 5 minutes. Do not share this code."
        )
        # Send OTP to farmer's mobile
        try:
            send_textbee_sms(user["mobile"], message)
            sms_sent = True

        except Exception as e:
            print("SMS ERROR:", repr(e))
            app.logger.exception("OTP SMS failed")

        # Send OTP to farmer's email
        try:
            send_agrismart_email(
                user["email"],
                "AgriSmart Password Reset OTP",
                f"""
ನಮಸ್ಕಾರ {user["name"]},

ನಿಮ್ಮ AgriSmart Password Reset OTP:
{otp}

ಈ OTP 5 ನಿಮಿಷಗಳವರೆಗೆ ಮಾತ್ರ ಮಾನ್ಯವಾಗಿರುತ್ತದೆ.

ಈ OTP ಅನ್ನು ಯಾರೊಂದಿಗೂ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ.

ಧನ್ಯವಾದಗಳು,
AgriSmart ತಂಡ
"""
                    )
            email_sent = True

        except Exception as e:
            print("EMAIL ERROR:", repr(e))
            app.logger.exception("OTP Email failed")
        # Check sending status
        if not sms_sent and not email_sent:

            with db() as con:
                con.execute("""
                    DELETE FROM password_reset_otps
                    WHERE user_id = ?
                """, (user["id"],))

            flash(
                "SMS ಮತ್ತು Email ಎರಡಕ್ಕೂ OTP ಕಳುಹಿಸಲು ಸಾಧ್ಯವಾಗಲಿಲ್ಲ.",
                "danger"
            )

            return redirect(url_for("forgot_password"))

        session["reset_user_id"] = user["id"]

        if sms_sent and email_sent:
            flash("OTP ಮೊಬೈಲ್ ಮತ್ತು Email ಎರಡಕ್ಕೂ ಕಳುಹಿಸಲಾಗಿದೆ.", "success")

        elif sms_sent:
            flash("OTP ಮೊಬೈಲ್‌ಗೆ ಕಳುಹಿಸಲಾಗಿದೆ.", "success")

        else:
            flash("OTP Email‌ಗೆ ಕಳುಹಿಸಲಾಗಿದೆ.", "success")

        return redirect(url_for("reset_password"))

    return render_template("forgot_password.html")


# ==========================================
# RESET PASSWORD - VERIFY OTP
# ==========================================

@app.route("/reset-password", methods=["GET", "POST"])
def reset_password():

    ensure_password_reset_table()

    user_id = session.get("reset_user_id")

    if not user_id:
        flash("Please request a new OTP.", "warning")
        return redirect(url_for("forgot_password"))

    with db() as con:
        record = con.execute("""
            SELECT *
            FROM password_reset_otps
            WHERE user_id = ?
        """, (user_id,)).fetchone()

    if not record:
        session.pop("reset_user_id", None)
        flash("OTP not found. Please request a new OTP.", "danger")
        return redirect(url_for("forgot_password"))

    if time.time() > record["expires_at"]:
        with db() as con:
            con.execute("""
                DELETE FROM password_reset_otps
                WHERE user_id = ?
            """, (user_id,))

        session.pop("reset_user_id", None)

        flash("OTP expired. Please request a new OTP.", "danger")
        return redirect(url_for("forgot_password"))

    if record["attempts"] >= 5:
        with db() as con:
            con.execute("""
                DELETE FROM password_reset_otps
                WHERE user_id = ?
            """, (user_id,))

        session.pop("reset_user_id", None)

        flash("Too many incorrect OTP attempts. Request a new OTP.", "danger")
        return redirect(url_for("forgot_password"))

    if request.method == "POST":

        entered_code = request.form.get("code", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # Verify OTP
        if (
            not entered_code.isdigit()
            or len(entered_code) != 6
            or not check_password_hash(record["otp_hash"], entered_code)
        ):

            with db() as con:
                con.execute("""
                    UPDATE password_reset_otps
                    SET attempts = attempts + 1
                    WHERE user_id = ?
                """, (user_id,))

            flash("Incorrect OTP. Please try again.", "danger")

        elif len(password) < 6:

            flash("Password must contain at least 6 characters.", "danger")

        elif password != confirm_password:

            flash("Passwords do not match.", "danger")

        else:

            with db() as con:

                result = con.execute("""
                    UPDATE users
                    SET password = ?
                    WHERE id = ? AND role = 'farmer'
                """, (
                    generate_password_hash(password),
                    user_id
                ))

                if result.rowcount == 0:
                    flash("Farmer account was not found.", "danger")
                    return redirect(url_for("forgot_password"))

                con.execute("""
                    DELETE FROM password_reset_otps
                    WHERE user_id = ?
                """, (user_id,))

            session.pop("reset_user_id", None)

            flash("Password changed successfully. Please log in.", "success")

            return redirect(url_for("login"))

    return render_template("reset_password.html")
if __name__ == "__main__":
    from waitress import serve

    print("Gemini key:", bool(os.getenv("GEMINI_API_KEY")))
    print("Groq key:", bool(os.getenv("GROQ_API_KEY")))
    print("AgriSmart Server Started Successfully")
    print("Open your browser: http://127.0.0.1:5000")

    serve(app, host="127.0.0.1", port=5000)
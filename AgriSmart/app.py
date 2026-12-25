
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

from datetime import datetime, timezone, timedelta
from pathlib import Path
from functools import wraps

from dotenv import load_dotenv

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    jsonify
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from werkzeug.utils import secure_filename


# ==========================================
# ENVIRONMENT CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env", override=True)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()

print("Gemini key:", bool(GEMINI_API_KEY))
print("Groq key:", bool(GROQ_API_KEY))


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

        # Vegetable catalogue is discovered dynamically from AGMARKNET.
        # Existing vegetable rows are preserved; no fixed vegetable_data.json is required.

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

        # ==========================================
        # DAILY PRICE TRACKING COLUMNS
        # ==========================================

        vegetable_price_columns = {
            row[1]
            for row in con.execute(
                "PRAGMA table_info(vegetables)"
            ).fetchall()
        }

        vegetable_price_migrations = {
            "market_name": "TEXT NOT NULL DEFAULT ''",
            "min_price": "REAL NOT NULL DEFAULT 0",
            "max_price": "REAL NOT NULL DEFAULT 0",
            "modal_price": "REAL NOT NULL DEFAULT 0",
            "price_source": "TEXT NOT NULL DEFAULT ''",
            "last_updated": "TEXT NOT NULL DEFAULT ''"
        }

        for column, definition in vegetable_price_migrations.items():
            if column not in vegetable_price_columns:
                con.execute(
                    f"ALTER TABLE vegetables ADD COLUMN {column} {definition}"
                )

        fertilizer_price_columns = {
            row[1]
            for row in con.execute(
                "PRAGMA table_info(fertilizers)"
            ).fetchall()
        }

        fertilizer_price_migrations = {
            "price_source": "TEXT NOT NULL DEFAULT ''",
            "last_updated": "TEXT NOT NULL DEFAULT ''"
        }

        for column, definition in fertilizer_price_migrations.items():
            if column not in fertilizer_price_columns:
                con.execute(
                    f"ALTER TABLE fertilizers ADD COLUMN {column} {definition}"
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
# AUTOMATIC PRICE FETCHING
# ==========================================

def _clean_text(value):
    return " ".join(str(value or "").strip().lower().split())


def _to_float(value):
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _date_key(value):
    """Convert common source date formats into a sortable value."""
    value = str(value or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    return datetime.min.date()


# AGMARKNET publishes mixed agricultural commodities. This alias map limits
# automatic catalogue creation to recognized vegetables and their common names.
# It is not a fixed display catalogue: rows are created only when the API reports them.
AGMARKNET_VEGETABLE_ALIASES = {
    "amaranthus": "Amaranthus", "amaranth": "Amaranthus",
    "amaranth leaves": "Amaranthus", "amaranthus leaves": "Amaranthus",
    "ash gourd": "Ash Gourd", "winter melon": "Ash Gourd",
    "ash gourd winter melon": "Ash Gourd",
    "baby corn": "Baby Corn", "corn baby": "Baby Corn",
    "banana flower": "Banana Flower", "banana blossom": "Banana Flower",
    "banana stem": "Banana Stem", "plantain stem": "Banana Stem",
    "banana green": "Raw Banana", "raw banana": "Raw Banana", "plantain": "Raw Banana",
    "beans": "Beans", "french beans": "Beans", "beans french": "Beans",
    "beetroot": "Beetroot", "beet root": "Beetroot",
    "bhindi": "Ladies Finger", "okra": "Ladies Finger", "lady finger": "Ladies Finger",
    "ladies finger": "Ladies Finger", "bendi": "Ladies Finger",
    "bitter gourd": "Bitter Gourd", "karela": "Bitter Gourd",
    "bottle gourd": "Bottle Gourd", "lauki": "Bottle Gourd",
    "brinjal": "Brinjal", "eggplant": "Brinjal", "aubergine": "Brinjal",
    "cabbage": "Cabbage", "red cabbage": "Red Cabbage",
    "capsicum": "Capsicum", "bell pepper": "Capsicum",
    "carrot": "Carrot", "cauliflower": "Cauliflower",
    "chow chow": "Chow Chow", "chayote": "Chow Chow",
    "cluster beans": "Cluster Beans", "guar": "Cluster Beans", "guar beans": "Cluster Beans",
    "colocasia": "Colocasia", "arbi": "Colocasia", "taro": "Colocasia",
    "cucumber": "Cucumber", "cucumbar kheera": "Cucumber", "drumstick": "Drumstick", "moringa pods": "Drumstick",
    "elephant yam": "Elephant Yam", "suran": "Elephant Yam", "yam": "Yam",
    "garlic": "Garlic", "ginger": "Ginger",
    "green chilli": "Green Chilli", "green chillies": "Green Chilli",
    "chilli green": "Green Chilli", "chillies green": "Green Chilli",
    "green peas": "Green Peas", "peas green": "Green Peas",
    "ivy gourd": "Ivy Gourd", "tindora": "Ivy Gourd", "kovakkai": "Ivy Gourd",
    "knol khol": "Knol Khol", "knool khol": "Knol Khol", "kohlrabi": "Knol Khol",
    "methi leaves": "Fenugreek Leaves", "fenugreek leaves": "Fenugreek Leaves",
    "mint": "Mint Leaves", "mint leaves": "Mint Leaves",
    "onion": "Onion", "onion big": "Onion", "onion (big)": "Onion",
    "small onion": "Shallots", "onion small": "Shallots", "onion (small)": "Shallots", "shallots": "Shallots",
    "potato": "Potato", "potatoes": "Potato", "pumpkin": "Pumpkin", "red pumpkin": "Pumpkin",
    "raddish": "Radish", "ridgeguard tori": "Ridge Gourd", "ridgeguard": "Ridge Gourd",
    "snakeguard": "Snake Gourd", "ginger green": "Ginger", "green ginger": "Ginger",
    "radish": "Radish", "ridge gourd": "Ridge Gourd", "turai": "Ridge Gourd",
    "snake gourd": "Snake Gourd", "spinach": "Spinach", "palak": "Spinach",
    "sweet potato": "Sweet Potato", "tomato": "Tomato", "tomatoes": "Tomato",
    "spring onion": "Spring Onion", "spring onions": "Spring Onion",
    "coriander leaves": "Coriander Leaves", "coriander": "Coriander Leaves",
    "curry leaves": "Curry Leaves", "lemon": "Lemon",
    "mushroom": "Mushroom", "mushrooms": "Mushroom",
    "broad beans": "Broad Beans", "avare": "Broad Beans", "avarekai": "Broad Beans",
    "cowpea": "Cowpea", "cowpea pods": "Cowpea", "long beans": "Cowpea",
    "broad bean": "Broad Beans", "bottle gourd small": "Bottle Gourd",
    "bunch beans": "Beans", "green avare": "Broad Beans",
    "seemebadnekai": "Chow Chow", "thondekai": "Ivy Gourd",
    "thogrikai": "Broad Beans", "snake gourd": "Snake Gourd",
    "pointed gourd": "Pointed Gourd", "parwal": "Pointed Gourd",
    "zucchini": "Zucchini", "broccoli": "Broccoli", "lettuce": "Lettuce",
    "turnip": "Turnip", "raw papaya": "Raw Papaya", "papaya raw": "Raw Papaya",
    "raw mango": "Raw Mango", "green mango": "Raw Mango", "corn": "Corn",
    # Combined names already used by older AgriSmart catalogue rows.
    "brinjal / eggplant": "Brinjal",
    "broad beans / flat beans": "Broad Beans",
    "capsicum / bell pepper": "Capsicum",
    "chayote / chow chow": "Chow Chow",
    "ivy gourd / tindora": "Ivy Gourd",
    "knol khol / kohlrabi": "Knol Khol",
    "ladies finger / okra": "Ladies Finger",
    "cowpea / long beans": "Cowpea",
    "colocasia / taro root": "Colocasia",
    "fenugreek leaves / methi": "Fenugreek Leaves",
    "spinach / palak": "Spinach",
    "sorrel leaves / gongura": "Sorrel Leaves",
    "raw banana / plantain": "Raw Banana",
    "onion (small / shallots)": "Shallots",
}

VEGETABLE_KANNADA_NAMES = {
    "Tomato": "ಟೊಮೇಟೊ", "Onion": "ಈರುಳ್ಳಿ", "Potato": "ಆಲೂಗಡ್ಡೆ",
    "Brinjal": "ಬದನೆಕಾಯಿ", "Cabbage": "ಎಲೆಕೋಸು", "Cauliflower": "ಹೂಕೋಸು",
    "Carrot": "ಕ್ಯಾರೆಟ್", "Capsicum": "ದಪ್ಪ ಮೆಣಸಿನಕಾಯಿ", "Beans": "ಹುರಳಿಕಾಯಿ",
    "Green Peas": "ಬಟಾಣಿ", "Cucumber": "ಸೌತೆಕಾಯಿ", "Ladies Finger": "ಬೆಂಡೆಕಾಯಿ",
    "Green Chilli": "ಹಸಿಮೆಣಸಿನಕಾಯಿ", "Bottle Gourd": "ಸೋರೆಕಾಯಿ",
    "Ridge Gourd": "ಹೀರೆಕಾಯಿ", "Bitter Gourd": "ಹಾಗಲಕಾಯಿ",
    "Snake Gourd": "ಪಡುವಲಕಾಯಿ", "Drumstick": "ನುಗ್ಗೆಕಾಯಿ", "Radish": "ಮೂಲಂಗಿ",
    "Beetroot": "ಬೀಟ್ರೂಟ್", "Sweet Potato": "ಸಿಹಿ ಗೆಣಸು", "Pumpkin": "ಕುಂಬಳಕಾಯಿ",
    "Ash Gourd": "ಬೂದು ಕುಂಬಳಕಾಯಿ", "Baby Corn": "ಬೇಬಿ ಕಾರ್ನ್",
    "Banana Flower": "ಬಾಳೆಹೂವು", "Banana Stem": "ಬಾಳೆದಿಂಡು",
    "Chow Chow": "ಸೀಮೆ ಬದನೆಕಾಯಿ",
    "Cluster Beans": "ಗೋರಿಕಾಯಿ", "Broad Beans": "ಅವರೆಕಾಯಿ",
    "Ivy Gourd": "ತೊಂಡೆಕಾಯಿ", "Garlic": "ಬೆಳ್ಳುಳ್ಳಿ", "Ginger": "ಶುಂಠಿ",
    "Spinach": "ಪಾಲಕ್ ಸೊಪ್ಪು", "Amaranthus": "ದಂಟಿನ ಸೊಪ್ಪು",
    "Coriander Leaves": "ಕೊತ್ತಂಬರಿ ಸೊಪ್ಪು", "Mint Leaves": "ಪುದೀನಾ ಸೊಪ್ಪು",
    "Curry Leaves": "ಕರಿಬೇವು", "Lemon": "ನಿಂಬೆಹಣ್ಣು",
}


def _canonical_vegetable_name(value):
    """Return one stable catalogue name for common vegetable aliases."""
    key = _clean_text(value).replace("_", " ").replace("-", " ").lower()
    key = " ".join(key.split()).strip(" ,;:")
    match = AGMARKNET_VEGETABLE_ALIASES.get(key)
    if match:
        return match

    # Remove market variety/grade suffixes such as "Tomato (Local)".
    base = re.sub(r"\s*[\(\[].*?[\)\]]\s*", " ", key)
    base = " ".join(base.split()).strip(" ,;:")
    match = AGMARKNET_VEGETABLE_ALIASES.get(base)
    if match:
        return match

    # Older catalogues contain combined labels ("Brinjal / Eggplant",
    # "Ladies Finger / Okra", etc.). Resolve either side to the same key,
    # even when a particular spelling is missing from the explicit alias map.
    for part in re.split(r"\s*(?:/|\bor\b|\band\b)\s*", base):
        part = " ".join(part.split()).strip(" ,;:")
        match = AGMARKNET_VEGETABLE_ALIASES.get(part)
        if match:
            return match
    return None


def _mark_agmarknet_checked():
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with db() as con:
        con.execute(
            "INSERT OR REPLACE INTO site_settings(setting_key,setting_value) VALUES(?,?)",
            ("india_mandi_last_checked", checked_at)
        )


def refresh_vegetable_prices():
    """Fetch the newest reported Karnataka mandi quote for each vegetable.

    The API's default/latest-day response can be a partial daily feed (for
    example, only a handful of markets may have reported so far). To avoid
    marking every other vegetable unavailable, check the available dates in
    the API's 30-day retention window and keep the newest genuine quote for
    each recognized vegetable. All source prices are ₹/quintal and are stored
    as ₹/kg. The original arrival date and market are retained for display.
    """
    api_url = "https://api.dharun.dev/v1/mandi"
    state = os.getenv("AGMARKNET_STATE", "Karnataka").strip() or "Karnataka"
    district = os.getenv("AGMARKNET_DISTRICT", "").strip()
    market_filter = os.getenv("AGMARKNET_MARKET", "").strip()
    headers = {"Accept": "application/json", "User-Agent": "AgriSmart/1.0"}

    # Read the catalogue first. We can stop searching older days once every
    # existing catalogue vegetable has a reported quote.
    with db() as con:
        existing_rows = con.execute(
            "SELECT id, name_en FROM vegetables"
        ).fetchall()
    target_names = {
        (_canonical_vegetable_name(row["name_en"]) or _clean_text(row["name_en"]))
        for row in existing_rows
    }

    newest_by_vegetable = {}
    ignored = 0
    no_price = 0
    fetch_errors = []

    def add_records(records):
        nonlocal ignored, no_price
        if not isinstance(records, list):
            return
        for record in records:
            if not isinstance(record, dict):
                continue
            canonical = _canonical_vegetable_name(record.get("commodity"))
            if not canonical:
                ignored += 1
                continue
            minimum = _to_float(record.get("min_price"))
            maximum = _to_float(record.get("max_price"))
            modal = _to_float(record.get("modal_price"))
            if (minimum is None or maximum is None or modal is None
                    or minimum < 0 or maximum < minimum or modal <= 0):
                no_price += 1
                continue
            arrival_date = str(record.get("arrival_date") or record.get("date") or "").strip()
            previous = newest_by_vegetable.get(canonical)
            if (previous is None or _date_key(arrival_date) > _date_key(
                    previous.get("arrival_date") or previous.get("date") or "")):
                newest_by_vegetable[canonical] = record

    # Use India local date for historical queries. The first request deliberately
    # omits `date`: the API then returns its newest published mandi day. When
    # tomorrow's data is published, the next page opening automatically picks it up.
    india_tz = timezone(timedelta(hours=5, minutes=30))
    today = datetime.now(india_tz).date()
    # First request the API's newest published feed, then look backwards through
    # its 30-day retention window only when older reports are needed for coverage.
    for day_offset in range(30):
        params = {"state": state, "limit": 1000}
        if district:
            params["district"] = district
        if market_filter:
            params["market"] = market_filter
        if day_offset:
            params["date"] = (today - timedelta(days=day_offset)).isoformat()
        try:
            response = requests.get(
                api_url, params=params, headers=headers, timeout=12
            )
            response.raise_for_status()
            payload = response.json()
            records = payload.get("data", []) if isinstance(payload, dict) else []
            if not isinstance(records, list):
                raise ValueError("Mandi API returned an unexpected data format.")
            add_records(records)
        except (requests.RequestException, ValueError) as exc:
            fetch_errors.append(f"{params.get('date', 'latest')}: {exc}")
            app.logger.warning("Mandi API fetch failed for %s: %s", params.get("date", "latest"), exc)
            # Keep trying older dates; one failed day should not block other quotes.
            continue

        # If every existing vegetable already has a quote, older API calls
        # cannot improve coverage for the catalogue.
        if target_names and target_names.issubset(newest_by_vegetable.keys()):
            break

    if not newest_by_vegetable:
        _mark_agmarknet_checked()
        return {
            "status": "error" if fetch_errors else "unavailable",
            "discovered": 0, "updated": 0, "no_price": no_price,
            "message": ("Mandi API could not be reached: " + "; ".join(fetch_errors[:2]))
                       if fetch_errors else "No valid Karnataka vegetable quotes were returned in the last 30 days."
        }

    discovered = 0
    updated = 0
    with db() as con:
        existing_rows = con.execute(
            "SELECT id, name_en FROM vegetables"
        ).fetchall()
        existing_ids = {}
        for row in existing_rows:
            known_name = (_canonical_vegetable_name(row["name_en"])
                          or _clean_text(row["name_en"]))
            existing_ids.setdefault(known_name, []).append(row["id"])

        for canonical, record in newest_by_vegetable.items():
            vegetable_ids = existing_ids.get(canonical, [])
            if not vegetable_ids:
                photo_term = canonical.lower() + " vegetable"
                image_url = "https://loremflickr.com/480/320/" + urllib.parse.quote(photo_term)
                cursor = con.execute(
                    """INSERT INTO vegetables(
                        name_en,name_kn,price,image_url,unit,wholesale_price,
                        retail_price,category,photo_term,icon,market_name,
                        min_price,max_price,modal_price,price_source,last_updated
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (canonical, VEGETABLE_KANNADA_NAMES.get(canonical, ""), 0,
                     image_url, "kg", "", "", "Vegetables", photo_term,
                     "🥬", "", 0, 0, 0, "", "")
                )
                vegetable_ids = [cursor.lastrowid]
                existing_ids[canonical] = vegetable_ids
                discovered += 1

            minimum_kg = round(_to_float(record.get("min_price")) / 100, 2)
            maximum_kg = round(_to_float(record.get("max_price")) / 100, 2)
            modal_kg = round(_to_float(record.get("modal_price")) / 100, 2)
            arrival_date = str(record.get("arrival_date") or record.get("date") or "").strip()
            updated_at = arrival_date or datetime.now(timezone.utc).date().isoformat()
            market_name = str(record.get("market", "")).strip()
            # Update every legacy duplicate row that represents this same
            # vegetable, so no alias card keeps showing a stale Not available.
            for vegetable_id in vegetable_ids:
                con.execute(
                    """UPDATE vegetables
                       SET price=?, wholesale_price=?, min_price=?, max_price=?,
                           modal_price=?, market_name=?, price_source=?, last_updated=?
                       WHERE id=?""",
                    (modal_kg, f"{modal_kg:.2f}", minimum_kg, maximum_kg,
                     modal_kg, market_name, "AGMARKNET via India Mandi API",
                     updated_at, vegetable_id)
                )
                updated += 1

    _mark_agmarknet_checked()
    return {
        "status": "success",
        "discovered": discovered,
        "updated": updated,
        "no_price": no_price,
        "ignored_non_vegetable_records": ignored,
        "dates_checked": min(30, day_offset + 1),
        "message": (
            f"Discovered {discovered} new vegetables and updated {updated} "
            f"latest reported mandi prices in ₹/kg. Checked up to "
            f"{min(30, day_offset + 1)} available dates."
        )
    }

def refresh_fertilizer_prices():
    """
    Fetch fertilizer prices from a configured JSON feed.

    There is no universal public daily retail-price API for all fertilizer
    brands and pack sizes. Configure FERTILIZER_PRICE_FEED_URL to a trusted
    provider or official feed returning:
      {"prices":[{"name":"Urea","brand":"Brand","pack":"45 kg",
                  "price":266,"source":"Source name",
                  "updated_at":"2026-12-25"}]}

    Only exact name + brand + pack matches are updated. No sample or
    estimated price is ever inserted by this function.
    """
    feed_url = os.getenv("FERTILIZER_PRICE_FEED_URL", "").strip()
    if not feed_url:
        return {
            "status": "skipped",
            "updated": 0,
            "message": (
                "FERTILIZER_PRICE_FEED_URL is not configured. "
                "No fertilizer prices were changed."
            )
        }

    headers = {"Accept": "application/json"}
    token = os.getenv("FERTILIZER_PRICE_FEED_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.get(
            feed_url,
            headers=headers,
            timeout=30
        )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        app.logger.exception("Fertilizer price feed failed")
        return {
            "status": "error",
            "updated": 0,
            "message": f"Could not retrieve fertilizer prices: {exc}"
        }

    products = payload.get("prices", []) if isinstance(payload, dict) else payload
    if not isinstance(products, list):
        return {
            "status": "unavailable",
            "updated": 0,
            "message": "Fertilizer feed must contain a JSON prices list."
        }

    updated = 0
    skipped = 0
    with db() as con:
        for item in products:
            if not isinstance(item, dict):
                skipped += 1
                continue

            name = _clean_text(item.get("name"))
            brand = _clean_text(item.get("brand"))
            pack = _clean_text(item.get("pack"))
            price = _to_float(item.get("price"))
            source_name = str(item.get("source", "")).strip()
            updated_at = str(
                item.get("updated_at", "")
            ).strip() or datetime.now(timezone.utc).date().isoformat()

            if not name or price is None or price <= 0 or not source_name:
                skipped += 1
                continue

            cursor = con.execute(
                """
                UPDATE fertilizers
                SET price=?, price_source=?, last_updated=?
                WHERE lower(trim(name))=?
                  AND lower(trim(COALESCE(brand, '')))=?
                  AND lower(trim(COALESCE(pack, '')))=?
                """,
                (price, source_name, updated_at, name, brand, pack)
            )

            if cursor.rowcount:
                updated += cursor.rowcount
            else:
                skipped += 1

    return {
        "status": "success",
        "updated": updated,
        "skipped": skipped,
        "message": "Fertilizer feed checked; only exact product matches were updated."
    }


def refresh_all_prices():
    """Entry point for a daily GitHub Actions scheduled job."""
    return {
        "vegetables": refresh_vegetable_prices(),
        "fertilizers": refresh_fertilizer_prices()
    }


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
        selected_role = request.form.get("role", "farmer").strip().lower()

        if selected_role not in ("farmer", "admin"):
            flash("Invalid login selection.", "danger")
            return redirect(url_for("home"))

        with db() as con:
            user = con.execute(
                """
                SELECT * FROM users
                WHERE role = ?
                AND (LOWER(email) = LOWER(?) OR mobile = ?)
                """,
                (selected_role, identifier, identifier)
            ).fetchone()

        if user and check_password_hash(user["password"], password):

            session.clear()

            session.update(
                user_id=user["id"],
                name=user["name"],
                role=user["role"]
            )

            if user["role"] == "admin":
                return redirect(url_for("admin"))

            return redirect(url_for("dashboard"))

        flash("Invalid login details. Please try again.", "danger")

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
        "login.html",
        title="AgriSmart Login",
        farmer_photo=farmer_photo
    )
# ==========================================
# ADMIN LOGIN
# ==========================================

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        identifier = request.form.get("identifier", "").strip()
        password = request.form.get("password", "")

        with db() as con:
            user = con.execute(
                """
                SELECT * FROM users
                WHERE role = 'admin'
                AND (LOWER(email) = LOWER(?) OR mobile = ?)
                """,
                (identifier, identifier)
            ).fetchone()

        if user and check_password_hash(user["password"], password):

            session.update(
                user_id=user["id"],
                name=user["name"],
                role="admin"
            )

            return redirect(url_for("admin"))

        flash("Invalid admin login details.", "danger")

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
    # Fetch the newest published mandi data every time the Vegetable Market opens.
    # The API's un-dated request automatically picks up a newly published day
    # (including tomorrow's data once the provider releases it); older reports
    # are checked only to fill vegetables absent from the latest partial feed.
    result = refresh_vegetable_prices()
    if result.get("status") == "error":
        app.logger.warning("Automatic vegetable price refresh failed: %s", result.get("message"))
        flash("Live mandi prices could not be refreshed. Showing the last saved prices.", "warning")

    with db() as con:
        database_items = con.execute(
            "SELECT * FROM vegetables ORDER BY name_en COLLATE NOCASE"
        ).fetchall()

    # Older project databases may contain multiple display labels for one
    # vegetable (for example, Brinjal and Brinjal / Eggplant). Render one card
    # per canonical vegetable and prefer the row with a genuine mandi quote.
    unique_items = {}
    for row in database_items:
        item = dict(row)
        canonical = _canonical_vegetable_name(item.get("name_en"))
        identity = canonical or " ".join(_clean_text(item.get("name_en")).lower().split())
        current = unique_items.get(identity)
        item_has_price = bool(_to_float(item.get("modal_price")) and _to_float(item.get("modal_price")) > 0)
        current_has_price = bool(current and _to_float(current.get("modal_price")) and _to_float(current.get("modal_price")) > 0)

        # Prefer the canonical English/Kannada label, then prefer a real quote,
        # and finally prefer the newest reported quote among duplicate rows.
        if canonical:
            item["name_en"] = canonical
            item["name_kn"] = VEGETABLE_KANNADA_NAMES.get(canonical) or item.get("name_kn", "")
        replace = current is None
        if current is not None:
            current_is_canonical = current.get("name_en") == identity
            item_is_canonical = canonical is not None
            if item_has_price and not current_has_price:
                replace = True
            elif item_has_price == current_has_price:
                if item_is_canonical and not current_is_canonical:
                    replace = True
                elif item_has_price and _date_key(item.get("last_updated")) > _date_key(current.get("last_updated")):
                    replace = True
        if replace:
            unique_items[identity] = item

    items = sorted(unique_items.values(), key=lambda item: item["name_en"].lower())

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


@app.route("/admin/prices/refresh", methods=["POST"])
@admin_required
def admin_refresh_prices():
    results = refresh_all_prices()
    vegetable_result = results["vegetables"]
    fertilizer_result = results["fertilizers"]

    flash(
        "Vegetable prices: " + vegetable_result.get("message", "Checked."),
        "info" if vegetable_result["status"] in ("success", "skipped") else "warning"
    )
    flash(
        "Fertilizer prices: " + fertilizer_result.get("message", "Checked."),
        "info" if fertilizer_result["status"] in ("success", "skipped") else "warning"
    )
    return redirect(url_for("admin"))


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
        if not name:
            raise ValueError("Enter fertilizer name.")

        with db() as con:

            old_item = None

            if item_id:
                old_item = con.execute(
                    "SELECT * FROM fertilizers WHERE id=?",
                    (item_id,)
                ).fetchone()

                if not old_item:
                    raise ValueError("Fertilizer not found.")

            photo = request.files.get("photo")

            if photo and photo.filename:
                image_url = save_catalogue_photo(
                    photo, "fertilizers"
                )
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
                        description=?, image_url=?, unit=?
                    WHERE id=?
                    """,
                    (
                        name, name_kn, brand, pack,
                        description, image_url, unit, item_id
                    )
                )

                flash("Fertilizer updated successfully!", "success")

            else:
                con.execute(
                    """
                    INSERT INTO fertilizers
                    (name, name_kn, brand, pack, price,
                     description, image_url, unit)
                    VALUES (?, ?, ?, ?, 0, ?, ?, ?)
                    """,
                    (
                        name, name_kn, brand, pack,
                        description, image_url, unit
                    )
                )

                flash("Fertilizer added successfully!", "success")

    except ValueError as e:
        flash(str(e), "danger")

    except Exception:
        app.logger.exception("Fertilizer save error")
        flash("Fertilizer save failed.", "danger")

    return redirect(url_for("admin"))


# ==========================================
# UPDATE FERTILIZER PRICE
# ==========================================

@app.route("/admin/fertilizer/update-price", methods=["POST"])
@admin_required
def update_fertilizer_price():

    item_id = request.form.get("id", "").strip()
    price_text = request.form.get("price", "").strip()

    try:
        if not item_id:
            raise ValueError("Fertilizer ID missing.")

        price = float(price_text.replace(",", ""))

        if price <= 0:
            raise ValueError("Enter a valid price.")

        with db() as con:

            result = con.execute(
                """
                UPDATE fertilizers
                SET price=?,
                    last_updated=CURRENT_TIMESTAMP,
                    price_source='Admin Manual'
                WHERE id=?
                """,
                (price, item_id)
            )

            if result.rowcount == 0:
                raise ValueError("Fertilizer not found.")

        flash("Fertilizer price updated!", "success")

    except ValueError as e:
        flash(str(e), "danger")

    except Exception:
        app.logger.exception("Price update error")
        flash("Price update failed.", "danger")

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
# Initialize/migrate the database when the application is imported
# (including when started by Gunicorn on a hosting platform).
init_db()


if __name__ == "__main__":
    from waitress import serve

    print("Gemini key:", bool(os.getenv("GEMINI_API_KEY")))
    print("Groq key:", bool(os.getenv("GROQ_API_KEY")))
    print("AgriSmart Server Started Successfully")
    print("Open your browser: http://127.0.0.1:5000")

    serve(app, host="127.0.0.1", port=5000)
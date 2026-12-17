# AgriSmart

A Flask + SQLite agriculture information project with farmer accounts, vegetable and fertilizer catalogs, city weather search, Gemini plant-photo assistant, and a separate admin dashboard.

## Setup (Windows)
1. Install Python 3.10 or newer.
2. Open this folder in VS Code terminal.
3. Create environment: `py -m venv .venv`
4. Activate: `.venv\Scripts\activate`
5. Install: `pip install -r requirements.txt`
6. Copy `.env.example` to `.env` and add API keys / change passwords.
7. Run: `python app.py`
8. Open `http://127.0.0.1:5000`

## Setup (Linux/macOS)
`python3 -m venv .venv`
`source .venv/bin/activate`
`pip install -r requirements.txt`
Copy `.env.example` to `.env`, edit it, then `python app.py`.

## Demo admin login
Email: `admin@agrismart.com`
Password: `Admin@123`

Change these immediately in `.env` before using the project beyond a local demo. The admin is created only the first time the database is initialized. If you change the initial admin credentials after the database has already been created, update the admin account in the database or remove `database.db` (this deletes local demo data) and restart.

## API keys
- Weather: create an API key with OpenWeatherMap and set `OPENWEATHER_API_KEY` in `.env`.
- AI Doctor: create a Gemini API key in Google AI Studio and set `GEMINI_API_KEY` in `.env`. The app sends the submitted question and optional plant image to Gemini. Keep the key on the server; never put it in browser JavaScript.

## Notes
- The vegetable catalog starts with 62 entries, each with English/Kannada names, an online photo, a wholesale rate, and a retail rate. These are sample/reference rates, not live market rates. Admin can edit both rates, names, categories, and image URLs from the Admin Dashboard.
- Online image URLs need internet access and may change or stop working. Admin can replace URLs.
- Plant diagnosis is informational only. Confirm serious crop problems and pesticide/fertilizer use with a local agricultural officer/KVK. Follow product labels.
- This is an educational starter project. Before public deployment add CSRF protection, HTTPS, rate limiting, stronger validation, backups, and production server configuration.


### Admin: change home page farmer photo
Log in using Admin Login, open Admin Dashboard, find “Home Page Farmer Background Photo”, paste a direct image URL, and select “Update Home Background”. The home page photo is stored in SQLite settings.

"""
Digonto (দিগন্ত) – a bilingual (Bangla / English) personal writings website.

Features
  * Owner uploads writings and marks each one PUBLIC or PRIVATE.
  * Readers register for free and must log in to read public writings.
  * Owner-only pages: dashboard, reader datasheet (+CSV export), reading log,
    appearance (blue / green / red, three light shades) and security settings.
  * Bangla / English switch in the menu bar.

Run:  python app.py      then open http://127.0.0.1:5000
"""
import csv
import io
import os
import re
import html as htmllib
import secrets
import sqlite3
import uuid
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, send_from_directory, session, url_for)
from markupsafe import Markup, escape
from werkzeug.security import check_password_hash
from werkzeug.security import generate_password_hash as _gen_hash


def generate_password_hash(password):
    # pbkdf2 works on every Python build (macOS system Python lacks scrypt)
    return _gen_hash(password, method="pbkdf2:sha256", salt_length=16)


# --------------------------------------------------------------------------
# Paths and app setup
# --------------------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)
DB_PATH = os.path.join(INSTANCE_DIR, "digonto.db")
KEY_PATH = os.path.join(INSTANCE_DIR, "secret.key")
UPLOAD_DIR = os.path.join(INSTANCE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)


def load_secret_key():
    """Create a random secret key once and keep it in instance/secret.key."""
    if not os.path.exists(KEY_PATH):
        with open(KEY_PATH, "w") as f:
            f.write(secrets.token_hex(32))
    with open(KEY_PATH) as f:
        return f.read().strip()


app = Flask(__name__)
app.config.update(
    SECRET_KEY=load_secret_key(),
    MAX_CONTENT_LENGTH=250 * 1024 * 1024,          # 250 MB upload limit
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("DIGONTO_SECURE_COOKIES") == "1",
)

# --------------------------------------------------------------------------
# Themes: three base colours, three light shades each
# --------------------------------------------------------------------------
THEMES = {
    "blue": {
        "light": dict(bg="#f4f8ff", soft="#e3eeff", border="#c9dcfb", primary="#2f6fe0", dark="#1e4fa8"),
        "soft":  dict(bg="#eaf2ff", soft="#d3e4ff", border="#b3ceff", primary="#2a62c9", dark="#1b4590"),
        "mild":  dict(bg="#dbe8fb", soft="#c2d8f7", border="#9fc0ee", primary="#1f55b3", dark="#153d80"),
    },
    "green": {
        "light": dict(bg="#f3fbf5", soft="#def5e4", border="#bfe6ca", primary="#2f9e55", dark="#1f7140"),
        "soft":  dict(bg="#e6f6ea", soft="#cdeed7", border="#a8dfba", primary="#278a49", dark="#196334"),
        "mild":  dict(bg="#d5eedd", soft="#b9e2c7", border="#92d0a8", primary="#1f7a3f", dark="#145a2d"),
    },
    "red": {
        "light": dict(bg="#fff5f5", soft="#ffe3e3", border="#ffc9c9", primary="#d9534f", dark="#a63a36"),
        "soft":  dict(bg="#ffeaea", soft="#ffd2d2", border="#ffb0b0", primary="#c9403b", dark="#962f2b"),
        "mild":  dict(bg="#fbdcdc", soft="#f6c0c0", border="#eb9b9b", primary="#b53530", dark="#85231f"),
    },
}

DEFAULTS = {
    "theme": "blue", "shade": "soft",
    "registration_open": "1", "min_password": "8",
    "max_attempts": "5", "lockout_minutes": "15", "session_hours": "12",
}

# --------------------------------------------------------------------------
# Translations (English / Bangla)
# --------------------------------------------------------------------------
T = {
    "en": {
        "site_name": "Digonto", "tagline": "Notes from my exploration of the world",
        "nav_home": "Home", "nav_library": "Library", "nav_login": "Log in",
        "nav_register": "Join free", "nav_logout": "Log out", "nav_dashboard": "Dashboard",
        "nav_readers": "Readers", "nav_activity": "Reading log", "nav_settings": "Settings",
        "nav_new": "New writing",
        "hero_title": "Wander through my words",
        "hero_text": "Essays, notes and reflections from a lifelong exploration of the world. Create a free account to read the public writings.",
        "latest": "Latest writings", "all_writings": "All public writings",
        "no_writings": "No public writings yet.", "read": "Read", "login_to_read": "Log in to read",
        "public": "Public", "private": "Private", "language": "Language", "lang_en": "English", "lang_bn": "Bangla",
        "email": "Email", "password": "Password", "confirm_password": "Confirm password", "name": "Name",
        "login_title": "Welcome back", "register_title": "Create a free reader account",
        "have_account": "Already have an account?", "no_account": "New here?",
        "setup_title": "Set up your site", "setup_text": "Create the owner account. This is the only account that can upload writings and see the reader list.",
        "create_owner": "Create owner account",
        "bad_login": "Wrong email or password.", "locked": "Too many attempts. Try again later.",
        "blocked": "This account has been blocked by the owner.", "reg_closed": "New registrations are closed right now.",
        "pw_short": "Password is too short (minimum {n} characters).", "pw_mismatch": "Passwords do not match.",
        "email_bad": "Please enter a valid email.", "email_taken": "This email is already registered.",
        "name_required": "Name is required.", "saved": "Saved.", "deleted": "Deleted.",
        "welcome": "Welcome!", "logged_out": "You have been logged out.",
        "title_required": "Title is required.", "body_required": "Write something or attach a file.",
        "setup_done": "Owner account created.", "login_needed": "Please log in to continue.",
        "back": "Back", "created": "Written", "updated": "Updated",
        "total_writings": "Writings", "public_writings": "Public", "private_writings": "Private",
        "total_readers": "Readers", "total_reads": "Total reads",
        "title": "Title", "visibility": "Visibility", "actions": "Actions", "edit": "Edit", "delete": "Delete",
        "make_public": "Make public", "make_private": "Make private", "confirm_delete": "Delete this writing permanently?",
        "save": "Save", "cancel": "Cancel", "upload_file": "Or upload a .txt / .md file",
        "upload_hint": "The file text fills the writing if the box below is empty.", "body": "Writing",
        "edit_writing": "Edit writing", "new_writing": "New writing", "no_docs": "You have not written anything yet.",
        "joined": "Joined", "last_login": "Last login", "reads": "Reads", "status": "Status",
        "active": "Active", "blocked_s": "Blocked", "block": "Block", "unblock": "Unblock",
        "export_csv": "Export CSV", "owner_only_note": "This datasheet is visible only to you, the owner.",
        "no_readers": "No readers have registered yet.",
        "when": "When", "reader": "Reader", "writing": "Writing", "per_writing": "Reads per public writing",
        "unique_readers": "Unique readers", "recent_reads": "Recent reads", "no_reads": "No reads yet.",
        "appearance": "Appearance", "color_theme": "Colour theme", "shade": "Shade",
        "blue": "Blue", "green": "Green", "red": "Red",
        "shade_light": "Light", "shade_soft": "Soft", "shade_mild": "Mild",
        "security": "Security", "security_status": "Security status",
        "status_good": "All checks passed", "status_attention": "Needs attention",
        "chk_key": "Random secret key in use", "chk_debug": "Debug mode is off",
        "chk_pw": "Minimum password length is 8 or more", "chk_lock": "Login lockout is on",
        "chk_https": "Connection is HTTPS (needed once the site is online)",
        "registration_open": "Allow new reader registrations", "min_password": "Minimum password length",
        "max_attempts": "Failed logins before lockout", "lockout_minutes": "Lockout minutes",
        "session_hours": "Stay logged in (hours)", "change_password": "Change your password",
        "current_password": "Current password", "new_password": "New password",
        "wrong_current": "Current password is wrong.",
        "not_found": "Page not found", "footer": "Exploring the world, one page at a time.",
        "by_owner": "Owner", "reading_as": "Reading",
        "upload_label": "Attach a file (PDF, EPUB, Word, Excel, PowerPoint, images, any document)",
        "upload_hint2": "Text is extracted from PDF, EPUB, Word, text files and fills the box below if it is empty. Max 250 MB.",
        "current_file": "Attached file", "remove_file": "Remove the attached file",
        "download": "Download", "open_file": "Open file", "attachment": "Attachment",
        "no_preview": "This file type cannot be shown in the browser. Please download it.",
        "file_blocked": "This file type is not allowed (programs and scripts are blocked for safety).",
        "file_big": "The file is too large (maximum 250 MB).",
    },
    "bn": {
        "site_name": "দিগন্ত", "tagline": "পৃথিবী অন্বেষণের আমার লেখাগুলো",
        "nav_home": "হোম", "nav_library": "লেখাসমূহ", "nav_login": "লগইন",
        "nav_register": "বিনামূল্যে যোগ দিন", "nav_logout": "লগআউট", "nav_dashboard": "ড্যাশবোর্ড",
        "nav_readers": "পাঠক", "nav_activity": "পড়ার তালিকা", "nav_settings": "সেটিংস",
        "nav_new": "নতুন লেখা",
        "hero_title": "আমার লেখার ভুবনে ঘুরে আসুন",
        "hero_text": "পৃথিবীকে জানা-বোঝার পথে লেখা প্রবন্ধ, নোট ও ভাবনা। পাবলিক লেখাগুলো পড়তে বিনামূল্যে অ্যাকাউন্ট খুলুন।",
        "latest": "সাম্প্রতিক লেখা", "all_writings": "সব পাবলিক লেখা",
        "no_writings": "এখনো কোনো পাবলিক লেখা নেই।", "read": "পড়ুন", "login_to_read": "পড়তে লগইন করুন",
        "public": "পাবলিক", "private": "ব্যক্তিগত", "language": "ভাষা", "lang_en": "ইংরেজি", "lang_bn": "বাংলা",
        "email": "ইমেইল", "password": "পাসওয়ার্ড", "confirm_password": "পাসওয়ার্ড নিশ্চিত করুন", "name": "নাম",
        "login_title": "আবার স্বাগতম", "register_title": "বিনামূল্যে পাঠক অ্যাকাউন্ট খুলুন",
        "have_account": "আগে থেকেই অ্যাকাউন্ট আছে?", "no_account": "নতুন এসেছেন?",
        "setup_title": "আপনার সাইট সেটআপ করুন", "setup_text": "মালিকের অ্যাকাউন্ট তৈরি করুন। শুধু এই অ্যাকাউন্ট দিয়েই লেখা আপলোড করা ও পাঠকের তালিকা দেখা যাবে।",
        "create_owner": "মালিকের অ্যাকাউন্ট তৈরি করুন",
        "bad_login": "ইমেইল বা পাসওয়ার্ড ভুল।", "locked": "অনেকবার ভুল চেষ্টা হয়েছে। পরে আবার চেষ্টা করুন।",
        "blocked": "মালিক এই অ্যাকাউন্টটি ব্লক করেছেন।", "reg_closed": "এই মুহূর্তে নতুন নিবন্ধন বন্ধ আছে।",
        "pw_short": "পাসওয়ার্ড খুব ছোট (কমপক্ষে {n} অক্ষর)।", "pw_mismatch": "পাসওয়ার্ড দুটি মেলেনি।",
        "email_bad": "সঠিক ইমেইল দিন।", "email_taken": "এই ইমেইল আগেই নিবন্ধিত।",
        "name_required": "নাম দিতে হবে।", "saved": "সংরক্ষিত হয়েছে।", "deleted": "মুছে ফেলা হয়েছে।",
        "welcome": "স্বাগতম!", "logged_out": "আপনি লগআউট হয়েছেন।",
        "title_required": "শিরোনাম দিতে হবে।", "body_required": "কিছু লিখুন অথবা ফাইল সংযুক্ত করুন।",
        "setup_done": "মালিকের অ্যাকাউন্ট তৈরি হয়েছে।", "login_needed": "চালিয়ে যেতে লগইন করুন।",
        "back": "ফিরে যান", "created": "লেখা হয়েছে", "updated": "হালনাগাদ",
        "total_writings": "লেখা", "public_writings": "পাবলিক", "private_writings": "ব্যক্তিগত",
        "total_readers": "পাঠক", "total_reads": "মোট পড়া",
        "title": "শিরোনাম", "visibility": "দৃশ্যমানতা", "actions": "কার্যক্রম", "edit": "সম্পাদনা", "delete": "মুছুন",
        "make_public": "পাবলিক করুন", "make_private": "ব্যক্তিগত করুন", "confirm_delete": "লেখাটি চিরতরে মুছে ফেলবেন?",
        "save": "সংরক্ষণ", "cancel": "বাতিল", "upload_file": "অথবা .txt / .md ফাইল আপলোড করুন",
        "upload_hint": "নিচের ঘরটি খালি থাকলে ফাইলের লেখা সেখানে বসবে।", "body": "লেখা",
        "edit_writing": "লেখা সম্পাদনা", "new_writing": "নতুন লেখা", "no_docs": "আপনি এখনো কিছু লেখেননি।",
        "joined": "যোগ দিয়েছেন", "last_login": "শেষ লগইন", "reads": "পড়া", "status": "অবস্থা",
        "active": "সক্রিয়", "blocked_s": "ব্লকড", "block": "ব্লক", "unblock": "আনব্লক",
        "export_csv": "CSV এক্সপোর্ট", "owner_only_note": "এই ডেটাশিট শুধু আপনি, মালিক, দেখতে পারেন।",
        "no_readers": "এখনো কেউ নিবন্ধন করেননি।",
        "when": "কখন", "reader": "পাঠক", "writing": "লেখা", "per_writing": "প্রতিটি পাবলিক লেখার পড়া",
        "unique_readers": "আলাদা পাঠক", "recent_reads": "সাম্প্রতিক পড়া", "no_reads": "এখনো কেউ পড়েননি।",
        "appearance": "চেহারা", "color_theme": "রঙের থিম", "shade": "শেড",
        "blue": "নীল", "green": "সবুজ", "red": "লাল",
        "shade_light": "হালকা", "shade_soft": "কোমল", "shade_mild": "মৃদু",
        "security": "নিরাপত্তা", "security_status": "নিরাপত্তার অবস্থা",
        "status_good": "সব পরীক্ষা সফল", "status_attention": "মনোযোগ দরকার",
        "chk_key": "র‍্যান্ডম সিক্রেট কী ব্যবহার হচ্ছে", "chk_debug": "ডিবাগ মোড বন্ধ",
        "chk_pw": "পাসওয়ার্ডের ন্যূনতম দৈর্ঘ্য ৮ বা তার বেশি", "chk_lock": "লগইন লকআউট চালু",
        "chk_https": "সংযোগ HTTPS (সাইট অনলাইনে গেলে প্রয়োজন)",
        "registration_open": "নতুন পাঠক নিবন্ধনের অনুমতি", "min_password": "পাসওয়ার্ডের ন্যূনতম দৈর্ঘ্য",
        "max_attempts": "লকআউটের আগে ভুল লগইন", "lockout_minutes": "লকআউটের মিনিট",
        "session_hours": "লগইন থাকবে (ঘণ্টা)", "change_password": "আপনার পাসওয়ার্ড বদলান",
        "current_password": "বর্তমান পাসওয়ার্ড", "new_password": "নতুন পাসওয়ার্ড",
        "wrong_current": "বর্তমান পাসওয়ার্ড ভুল।",
        "not_found": "পাতাটি পাওয়া যায়নি", "footer": "পৃথিবীকে জানা, এক পাতা করে।",
        "by_owner": "মালিক", "reading_as": "পাঠক",
        "upload_label": "ফাইল সংযুক্ত করুন (PDF, EPUB, Word, Excel, PowerPoint, ছবি, যেকোনো ডকুমেন্ট)",
        "upload_hint2": "PDF, EPUB, Word ও টেক্সট ফাইল থেকে লেখা বের করে নিচের ঘর খালি থাকলে সেখানে বসানো হয়। সর্বোচ্চ ২৫০ MB।",
        "current_file": "সংযুক্ত ফাইল", "remove_file": "সংযুক্ত ফাইলটি সরিয়ে দিন",
        "download": "ডাউনলোড", "open_file": "ফাইল খুলুন", "attachment": "সংযুক্তি",
        "no_preview": "এই ধরনের ফাইল ব্রাউজারে দেখানো যায় না। অনুগ্রহ করে ডাউনলোড করুন।",
        "file_blocked": "এই ধরনের ফাইল অনুমোদিত নয় (নিরাপত্তার জন্য প্রোগ্রাম ও স্ক্রিপ্ট বন্ধ)।",
        "file_big": "ফাইলটি অনেক বড় (সর্বোচ্চ ২৫০ MB)।",
    },
}

# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'reader',
  is_active INTEGER NOT NULL DEFAULT 1, failed_count INTEGER NOT NULL DEFAULT 0,
  locked_until TEXT, created_at TEXT NOT NULL, last_login TEXT);
CREATE TABLE IF NOT EXISTS documents(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, body TEXT NOT NULL,
  language TEXT NOT NULL DEFAULT 'en', visibility TEXT NOT NULL DEFAULT 'private',
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reads(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  doc_id INTEGER NOT NULL, read_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def init_db():
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
    cols = {r[1] for r in con.execute("PRAGMA table_info(documents)")}
    for c in ("file_name", "file_path", "file_ext"):   # add file columns to older databases
        if c not in cols:
            con.execute("ALTER TABLE documents ADD COLUMN %s TEXT" % c)
    con.commit()
    con.close()


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_setting(key):
    row = get_db().execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else DEFAULTS[key]


def set_setting(key, value):
    get_db().execute("INSERT INTO settings(key,value) VALUES(?,?) "
                     "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))
    get_db().commit()


def int_setting(key):
    try:
        return int(get_setting(key))
    except ValueError:
        return int(DEFAULTS[key])


# --------------------------------------------------------------------------
# Helpers: language, CSRF, auth
# --------------------------------------------------------------------------
def current_lang():
    return session.get("lang", "en") if session.get("lang") in T else "en"


def t(key, **kw):
    text = T[current_lang()].get(key) or T["en"].get(key) or key
    return text.format(**kw) if kw else text


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


def safe_next(url):
    return url if url and url.startswith("/") and not url.startswith("//") else None


def theme_css():
    theme = get_setting("theme")
    shade = get_setting("shade")
    p = THEMES.get(theme, THEMES["blue"]).get(shade, THEMES["blue"]["soft"])
    return Markup(";".join(f"--{k}:{v}" for k, v in p.items()))


@app.template_filter("paragraphs")
def paragraphs(text):
    parts = [p.strip() for p in re.split(r"\n\s*\n", text or "") if p.strip()]
    return Markup("".join("<p>%s</p>" % escape(p).replace("\n", Markup("<br>")) for p in parts))


@app.context_processor
def inject():
    return dict(t=t, lang=current_lang(), csrf_token=csrf_token, theme_css=theme_css(), user=g.get("user"))


@app.before_request
def before():
    if request.endpoint == "static":
        return
    db = get_db()
    # First run: no owner yet -> go to setup page
    if request.endpoint not in ("setup", "set_lang"):
        if db.execute("SELECT 1 FROM users WHERE role='owner'").fetchone() is None:
            return redirect(url_for("setup"))
    # Session length is an owner setting
    app.permanent_session_lifetime = timedelta(hours=int_setting("session_hours"))
    # Who is logged in?
    g.user = None
    uid = session.get("uid")
    if uid:
        u = db.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if u and u["is_active"]:
            g.user = u
        else:
            session.pop("uid", None)
    # CSRF protection for every POST
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        if not sent or not secrets.compare_digest(sent, session.get("csrf", "")):
            abort(400)


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if g.user is None:
            flash(t("login_needed"), "red")
            return redirect(url_for("login", next=request.path))
        return view(*a, **kw)
    return wrapped


def owner_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if g.user is None or g.user["role"] != "owner":
            abort(404)  # everyone else sees "not found" – the page stays hidden
        return view(*a, **kw)
    return wrapped


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html"), 404


@app.errorhandler(413)
def too_big(_e):
    return render_template("error.html", msg=t("file_big")), 413


@app.errorhandler(400)
def bad_request(_e):
    return render_template("error.html"), 400


# --------------------------------------------------------------------------
# Public pages
# --------------------------------------------------------------------------
@app.route("/")
def index():
    docs = get_db().execute("SELECT * FROM documents WHERE visibility='public' "
                            "ORDER BY created_at DESC LIMIT 6").fetchall()
    return render_template("index.html", docs=docs)


@app.route("/library")
def library():
    docs = get_db().execute("SELECT * FROM documents WHERE visibility='public' "
                            "ORDER BY created_at DESC").fetchall()
    return render_template("library.html", docs=docs)


@app.route("/lang/<code>")
def set_lang(code):
    if code in T:
        session["lang"] = code
    return redirect(safe_next(request.args.get("next")) or url_for("index"))


def get_readable_doc(doc_id):
    doc = get_db().execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if doc is None:
        abort(404)
    if doc["visibility"] != "public" and g.user["role"] != "owner":
        abort(404)  # private writings are invisible to readers
    return doc


def record_read(doc_id):
    """Log that a reader opened a writing (owner's own views are not logged)."""
    if g.user["role"] == "owner":
        return
    db = get_db()
    since = (datetime.now() - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
    recent = db.execute("SELECT 1 FROM reads WHERE user_id=? AND doc_id=? AND read_at>?",
                        (g.user["id"], doc_id, since)).fetchone()
    if not recent:  # a page refresh is not counted as a new read
        db.execute("INSERT INTO reads(user_id,doc_id,read_at) VALUES(?,?,?)",
                   (g.user["id"], doc_id, now()))
        db.commit()


@app.route("/read/<int:doc_id>")
@login_required
def read(doc_id):
    doc = get_readable_doc(doc_id)
    record_read(doc_id)
    return render_template("read.html", doc=doc)


INLINE_EXT = {"pdf", "png", "jpg", "jpeg", "gif", "webp"}   # shown in the browser; others download


@app.route("/file/<int:doc_id>")
@login_required
def file_view(doc_id):
    doc = get_readable_doc(doc_id)
    if not doc["file_path"]:
        abort(404)
    record_read(doc_id)
    inline = doc["file_ext"] in INLINE_EXT and request.args.get("dl") != "1"
    resp = send_from_directory(UPLOAD_DIR, doc["file_path"], as_attachment=not inline,
                               download_name=doc["file_name"] or doc["file_path"])
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


# --------------------------------------------------------------------------
# Accounts
# --------------------------------------------------------------------------
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@app.route("/setup", methods=["GET", "POST"])
def setup():
    db = get_db()
    if db.execute("SELECT 1 FROM users WHERE role='owner'").fetchone():
        return redirect(url_for("index"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        if not name:
            flash(t("name_required"), "red")
        elif not EMAIL_RE.match(email):
            flash(t("email_bad"), "red")
        elif len(pw) < 8:
            flash(t("pw_short", n=8), "red")
        else:
            db.execute("INSERT INTO users(name,email,password_hash,role,created_at,last_login) "
                       "VALUES(?,?,?,?,?,?)",
                       (name, email, generate_password_hash(pw), "owner", now(), now()))
            db.commit()
            session.clear()
            session["uid"] = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()["id"]
            session.permanent = True
            flash(t("setup_done"), "green")
            return redirect(url_for("admin"))
    return render_template("setup.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("library"))
    if request.method == "POST":
        db = get_db()
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        pw2 = request.form.get("confirm", "")
        minlen = int_setting("min_password")
        if get_setting("registration_open") != "1":
            flash(t("reg_closed"), "red")
        elif not name:
            flash(t("name_required"), "red")
        elif not EMAIL_RE.match(email):
            flash(t("email_bad"), "red")
        elif len(pw) < minlen:
            flash(t("pw_short", n=minlen), "red")
        elif pw != pw2:
            flash(t("pw_mismatch"), "red")
        elif db.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            flash(t("email_taken"), "red")
        else:
            db.execute("INSERT INTO users(name,email,password_hash,role,created_at,last_login) "
                       "VALUES(?,?,?,?,?,?)",
                       (name, email, generate_password_hash(pw), "reader", now(), now()))
            db.commit()
            uid = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()["id"]
            keep = session.get("lang")
            session.clear()
            session["lang"] = keep or "en"
            session["uid"] = uid
            session.permanent = True
            flash(t("welcome"), "green")
            return redirect(safe_next(request.args.get("next")) or url_for("library"))
    return render_template("register.html", registration_open=get_setting("registration_open") == "1")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("library"))
    if request.method == "POST":
        db = get_db()
        email = request.form.get("email", "").strip().lower()
        pw = request.form.get("password", "")
        u = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if u and u["locked_until"] and u["locked_until"] > now():
            flash(t("locked"), "red")
        elif u and check_password_hash(u["password_hash"], pw):
            if not u["is_active"]:
                flash(t("blocked"), "red")
            else:
                db.execute("UPDATE users SET failed_count=0, locked_until=NULL, last_login=? WHERE id=?",
                           (now(), u["id"]))
                db.commit()
                keep = session.get("lang")
                session.clear()
                session["lang"] = keep or "en"
                session["uid"] = u["id"]
                session.permanent = True
                if u["role"] == "owner":
                    return redirect(url_for("admin"))
                return redirect(safe_next(request.args.get("next")) or url_for("library"))
        else:
            if u:
                fails = u["failed_count"] + 1
                locked = None
                if fails >= int_setting("max_attempts"):
                    locked = (datetime.now() + timedelta(minutes=int_setting("lockout_minutes"))
                              ).strftime("%Y-%m-%d %H:%M:%S")
                    fails = 0
                db.execute("UPDATE users SET failed_count=?, locked_until=? WHERE id=?",
                           (fails, locked, u["id"]))
                db.commit()
            flash(t("bad_login"), "red")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    keep = session.get("lang")
    session.clear()
    if keep:
        session["lang"] = keep
    flash(t("logged_out"), "blue")
    return redirect(url_for("index"))


# --------------------------------------------------------------------------
# Owner area (everything below returns 404 to non-owners)
# --------------------------------------------------------------------------
@app.route("/admin")
@owner_required
def admin():
    db = get_db()
    stats = dict(
        total=db.execute("SELECT COUNT(*) c FROM documents").fetchone()["c"],
        public=db.execute("SELECT COUNT(*) c FROM documents WHERE visibility='public'").fetchone()["c"],
        private=db.execute("SELECT COUNT(*) c FROM documents WHERE visibility='private'").fetchone()["c"],
        readers=db.execute("SELECT COUNT(*) c FROM users WHERE role='reader'").fetchone()["c"],
        reads=db.execute("SELECT COUNT(*) c FROM reads").fetchone()["c"],
    )
    docs = db.execute("SELECT * FROM documents ORDER BY updated_at DESC").fetchall()
    return render_template("admin_dashboard.html", stats=stats, docs=docs)


# Any document type may be uploaded, except programs/scripts/web pages that could harm visitors.
BLOCKED_EXT = {"exe", "msi", "bat", "cmd", "com", "scr", "sh", "ps1", "vbs", "jar", "apk", "dmg",
               "js", "html", "htm", "xhtml", "svg", "php", "py", "pl", "rb", "dll", "so"}


def strip_tags(markup):
    markup = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", markup)
    markup = re.sub(r"(?i)</(p|div|h[1-6]|li|tr|br)\s*>|<br\s*/?>", "\n\n", markup)
    text = htmllib.unescape(re.sub(r"<[^>]+>", "", markup))
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()


def extract_text(path, ext):
    """Best-effort text extraction so readers can read in the page. Returns '' if not possible."""
    try:
        if ext in ("txt", "md", "csv", "log"):
            with open(path, "rb") as f:
                return f.read().decode("utf-8-sig", errors="replace").strip()
        if ext == "docx":
            with zipfile.ZipFile(path) as z:
                xml = z.read("word/document.xml").decode("utf-8", errors="replace")
            return strip_tags(xml.replace("</w:p>", "</p>"))
        if ext == "odt":
            with zipfile.ZipFile(path) as z:
                xml = z.read("content.xml").decode("utf-8", errors="replace")
            return strip_tags(re.sub(r"</text:(p|h)>", "</p>", xml))
        if ext == "epub":
            with zipfile.ZipFile(path) as z:
                container = ET.fromstring(z.read("META-INF/container.xml"))
                opf_path = container.find(".//{*}rootfile").attrib["full-path"]
                opf = ET.fromstring(z.read(opf_path))
                base = opf_path.rsplit("/", 1)[0] + "/" if "/" in opf_path else ""
                manifest = {i.attrib["id"]: i.attrib["href"] for i in opf.iterfind(".//{*}manifest/{*}item")}
                parts = []
                for ref in opf.iterfind(".//{*}spine/{*}itemref"):
                    href = manifest.get(ref.attrib["idref"])
                    if href:
                        raw = z.read(base + href.split("#")[0]).decode("utf-8", errors="replace")
                        parts.append(strip_tags(raw))
            return "\n\n".join(p for p in parts if p)
        if ext == "pdf":
            from pypdf import PdfReader
            reader = PdfReader(path)
            return "\n\n".join((p.extract_text() or "").strip() for p in reader.pages).strip()
    except Exception:
        return ""   # the original file is still stored and can be opened/downloaded
    return ""


def save_upload(up):
    original = os.path.basename(up.filename.replace("\\", "/"))
    ext = os.path.splitext(original)[1].lower().lstrip(".")
    if not ext or ext in BLOCKED_EXT or not re.fullmatch(r"[a-z0-9]{1,10}", ext):
        return None, "file_blocked"
    stored = uuid.uuid4().hex + "." + ext      # random name on disk; nobody can guess the path
    path = os.path.join(UPLOAD_DIR, stored)
    up.save(path)
    text = extract_text(path, ext) if os.path.getsize(path) <= 30 * 1024 * 1024 else ""
    return dict(name=original[:150], stored=stored, ext=ext, text=text), None


def remove_stored_file(stored):
    if stored:
        try:
            os.remove(os.path.join(UPLOAD_DIR, os.path.basename(stored)))
        except OSError:
            pass


@app.route("/admin/new", methods=["GET", "POST"])
@app.route("/admin/edit/<int:doc_id>", methods=["GET", "POST"])
@owner_required
def admin_edit(doc_id=None):
    db = get_db()
    doc = None
    if doc_id:
        doc = db.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
        if doc is None:
            abort(404)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        language = request.form.get("language", "en")
        language = language if language in T else "en"
        visibility = "public" if request.form.get("visibility") == "public" else "private"
        remove = request.form.get("remove_file") == "1"
        new_file, err = None, None
        up = request.files.get("file")
        if up and up.filename:
            new_file, err = save_upload(up)
        old_stored = doc["file_path"] if doc else None
        keeps_old = bool(old_stored) and not remove and not new_file
        if err:
            flash(t(err), "red")
        elif not title:
            flash(t("title_required"), "red")
        else:
            if new_file and not body:
                body = new_file["text"].strip()
            if not body and not new_file and not keeps_old:
                flash(t("body_required"), "red")
            else:
                if new_file:
                    fname, fpath, fext = new_file["name"], new_file["stored"], new_file["ext"]
                elif keeps_old:
                    fname, fpath, fext = doc["file_name"], doc["file_path"], doc["file_ext"]
                else:
                    fname = fpath = fext = None
                if doc:
                    db.execute("UPDATE documents SET title=?,body=?,language=?,visibility=?,updated_at=?,"
                               "file_name=?,file_path=?,file_ext=? WHERE id=?",
                               (title, body, language, visibility, now(), fname, fpath, fext, doc_id))
                    if old_stored and old_stored != fpath:
                        remove_stored_file(old_stored)
                else:
                    db.execute("INSERT INTO documents(title,body,language,visibility,created_at,updated_at,"
                               "file_name,file_path,file_ext) VALUES(?,?,?,?,?,?,?,?,?)",
                               (title, body, language, visibility, now(), now(), fname, fpath, fext))
                db.commit()
                flash(t("saved"), "green")
                return redirect(url_for("admin"))
        if new_file:
            remove_stored_file(new_file["stored"])   # validation failed: do not keep orphan file
        keep = dict(doc) if doc else {}
        keep.update(title=title, body=body, language=language, visibility=visibility, id=doc_id)
        doc = keep
    return render_template("admin_edit.html", doc=doc)


@app.route("/admin/toggle/<int:doc_id>", methods=["POST"])
@owner_required
def admin_toggle(doc_id):
    db = get_db()
    db.execute("UPDATE documents SET visibility=CASE visibility WHEN 'public' THEN 'private' ELSE 'public' END, "
               "updated_at=? WHERE id=?", (now(), doc_id))
    db.commit()
    return redirect(url_for("admin"))


@app.route("/admin/delete/<int:doc_id>", methods=["POST"])
@owner_required
def admin_delete(doc_id):
    db = get_db()
    row = db.execute("SELECT file_path FROM documents WHERE id=?", (doc_id,)).fetchone()
    if row:
        remove_stored_file(row["file_path"])
    db.execute("DELETE FROM reads WHERE doc_id=?", (doc_id,))
    db.execute("DELETE FROM documents WHERE id=?", (doc_id,))
    db.commit()
    flash(t("deleted"), "green")
    return redirect(url_for("admin"))


def readers_query():
    return get_db().execute(
        "SELECT u.*, (SELECT COUNT(*) FROM reads r WHERE r.user_id=u.id) AS read_count "
        "FROM users u WHERE u.role='reader' ORDER BY u.created_at DESC").fetchall()


@app.route("/admin/readers")
@owner_required
def admin_readers():
    return render_template("admin_readers.html", readers=readers_query())


@app.route("/admin/readers/export.csv")
@owner_required
def admin_readers_csv():
    out = io.StringIO()
    out.write("\ufeff")  # lets Excel show Bangla names correctly
    w = csv.writer(out)
    w.writerow(["Name", "Email", "Joined", "Last login", "Reads", "Status"])
    for r in readers_query():
        w.writerow([r["name"], r["email"], r["created_at"], r["last_login"] or "",
                    r["read_count"], "active" if r["is_active"] else "blocked"])
    return Response(out.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=readers.csv"})


@app.route("/admin/readers/<int:uid>/toggle", methods=["POST"])
@owner_required
def admin_reader_toggle(uid):
    db = get_db()
    db.execute("UPDATE users SET is_active=1-is_active WHERE id=? AND role='reader'", (uid,))
    db.commit()
    return redirect(url_for("admin_readers"))


@app.route("/admin/activity")
@owner_required
def admin_activity():
    db = get_db()
    summary = db.execute(
        "SELECT d.id, d.title, COUNT(r.id) AS total, COUNT(DISTINCT r.user_id) AS uniq "
        "FROM documents d LEFT JOIN reads r ON r.doc_id=d.id WHERE d.visibility='public' "
        "GROUP BY d.id ORDER BY total DESC").fetchall()
    recent = db.execute(
        "SELECT r.read_at, u.name, u.email, d.title FROM reads r "
        "JOIN users u ON u.id=r.user_id JOIN documents d ON d.id=r.doc_id "
        "ORDER BY r.id DESC LIMIT 300").fetchall()
    return render_template("admin_activity.html", summary=summary, recent=recent)


def security_checks():
    return [
        ("chk_key", os.path.exists(KEY_PATH)),
        ("chk_debug", not app.debug),
        ("chk_pw", int_setting("min_password") >= 8),
        ("chk_lock", int_setting("max_attempts") <= 10),
        ("chk_https", request.is_secure or request.host.startswith(("127.0.0.1", "localhost"))),
    ]


def clamp(raw, low, high, default):
    try:
        return max(low, min(high, int(raw)))
    except (TypeError, ValueError):
        return default


@app.route("/admin/settings", methods=["GET", "POST"])
@owner_required
def admin_settings():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "appearance":
            theme = request.form.get("theme")
            shade = request.form.get("shade")
            if theme in THEMES and shade in THEMES[theme]:
                set_setting("theme", theme)
                set_setting("shade", shade)
                flash(t("saved"), "green")
        elif action == "security":
            set_setting("registration_open", "1" if request.form.get("registration_open") else "0")
            set_setting("min_password", clamp(request.form.get("min_password"), 6, 64, 8))
            set_setting("max_attempts", clamp(request.form.get("max_attempts"), 3, 20, 5))
            set_setting("lockout_minutes", clamp(request.form.get("lockout_minutes"), 1, 1440, 15))
            set_setting("session_hours", clamp(request.form.get("session_hours"), 1, 720, 12))
            flash(t("saved"), "green")
        elif action == "password":
            cur = request.form.get("current", "")
            new = request.form.get("new", "")
            if not check_password_hash(g.user["password_hash"], cur):
                flash(t("wrong_current"), "red")
            elif len(new) < max(8, int_setting("min_password")):
                flash(t("pw_short", n=max(8, int_setting("min_password"))), "red")
            else:
                get_db().execute("UPDATE users SET password_hash=? WHERE id=?",
                                 (generate_password_hash(new), g.user["id"]))
                get_db().commit()
                flash(t("saved"), "green")
        return redirect(url_for("admin_settings"))
    checks = security_checks()
    return render_template(
        "admin_settings.html", themes=THEMES, checks=checks, all_ok=all(ok for _, ok in checks),
        cur=dict(theme=get_setting("theme"), shade=get_setting("shade"),
                 registration_open=get_setting("registration_open") == "1",
                 min_password=int_setting("min_password"), max_attempts=int_setting("max_attempts"),
                 lockout_minutes=int_setting("lockout_minutes"), session_hours=int_setting("session_hours")))


init_db()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=False)

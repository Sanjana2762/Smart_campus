"""SIGC Smart Campus: Automated Grievance and Issue Management System."""
import difflib
import json
import os
import re
import secrets
import sqlite3
import time
import uuid
from functools import wraps

from flask import (Flask, abort, jsonify, redirect, render_template, request,
                   send_from_directory, session, url_for)
from PIL import Image, ImageOps
from werkzeug.security import check_password_hash, generate_password_hash

import config
from database import close_db, db, init_db, now
from mailer import send_otp

app = Flask(__name__)
init_db()


def _secret_key():
    path = config.DATA_DIR / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text().strip()


app.config.update(
    SECRET_KEY=_secret_key(),
    MAX_CONTENT_LENGTH=8 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)
app.teardown_appcontext(close_db)

EMAIL_RE = re.compile(r"^[a-z0-9._+-]+@" + re.escape(config.ALLOWED_DOMAIN) + r"$")
DOMAIN_ERROR = (f"Access denied. Only college email IDs ending in @{config.ALLOWED_DOMAIN} "
                "can use SIGC Smart Campus.")
DUPLICATE_MESSAGE = "This complaint has already been raised. It will be sorted out soon."
# Each portal keeps its own login, so admin, worker and student can be open together.
PORTALS = {"user": ("student", "staff"), "worker": ("worker",), "admin": ("admin",)}


# ---------------------------------------------------------------- helpers
def fail(message, status=400, code="", **extra):
    return jsonify(error=message, code=code, **extra), status


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def text(data, key, limit=200):
    return str(data.get(key) or "").strip()[:limit]


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.before_request
def check_csrf():
    if request.method == "POST":
        sent = request.headers.get("X-CSRF-Token", "")
        if not sent or not secrets.compare_digest(sent.encode(), session.get("csrf", "").encode()):
            return fail("Your page has expired. Refresh and try again.", 403, "csrf")


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(413)
def too_large(_error):
    return fail("The photo is too large. Choose one smaller than 8 MB.", 413, "too_large")


@app.context_processor
def template_globals():
    return {
        "csrf_token": csrf_token,
        "domain": config.ALLOWED_DOMAIN,
        "catalog": {"sectors": config.SECTORS, "blocks": config.BLOCKS},
    }


def current(portal):
    uid = session.get(f"{portal}_id")
    if not uid:
        return None
    user = db().execute("SELECT * FROM users WHERE id=? AND active=1", (uid,)).fetchone()
    return user if user and user["role"] in PORTALS[portal] else None


def api(portal, allow_must_change=False):
    """Protects an API route and passes in the logged-in account."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current(portal)
            if not user:
                return fail("Please log in again.", 401, "login")
            if user["must_change"] and not allow_must_change:
                return fail("Change your temporary password first.", 403, "must_change")
            return view(user, *args, **kwargs)
        return wrapped
    return decorator


def password_problem(password):
    if len(password) < 8 or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Use at least 8 characters with both letters and numbers."
    return None


# Slows down password guessing: 5 wrong tries locks that login for 5 minutes.
FAILED = {}


def locked(key):
    recent = [t for t in FAILED.get(key, []) if time.time() - t < 300]
    FAILED[key] = recent
    return len(recent) >= 5


# ---------------------------------------------------------------- pages
@app.get("/")
def home():
    return render_template("index.html")


@app.get("/login/<portal>")
def login_page(portal):
    if portal not in PORTALS:
        abort(404)
    if current(portal):
        return redirect(url_for("dashboard", portal=portal))
    return render_template("login.html", portal=portal)


@app.get("/register")
def register_page():
    return render_template("register.html")


@app.get("/forgot")
def forgot_page():
    return render_template("forgot.html")


@app.get("/<portal>/dashboard")
def dashboard(portal):
    if portal not in PORTALS:
        abort(404)
    user = current(portal)
    if not user:
        return redirect(url_for("login_page", portal=portal))
    if user["must_change"]:
        return render_template("password.html", portal=portal, user=user)
    return render_template(f"{portal}.html", portal=portal, user=user)


# ---------------------------------------------------------------- accounts
def issue_otp(email, purpose, payload):
    row = db().execute("SELECT sent_at FROM otps WHERE email=? AND purpose=?",
                       (email, purpose)).fetchone()
    if row and time.time() - row["sent_at"] < 60:
        return fail("A code was just sent. Wait one minute before asking again.", 429)
    code = f"{secrets.randbelow(10**6):06d}"
    try:
        send_otp(email, code, purpose)
    except Exception:
        app.logger.exception("Could not send OTP email")
        return fail("The code could not be emailed. Ask the administrator to check the mail settings.", 502)
    with db():
        db().execute(
            "REPLACE INTO otps (email, purpose, code_hash, payload, expires, sent_at, attempts)"
            " VALUES (?,?,?,?,?,?,0)",
            (email, purpose, generate_password_hash(code), json.dumps(payload),
             time.time() + 600, time.time()))
    return None


def use_otp(email, purpose, code):
    """Returns (saved details, None) or (None, error response)."""
    row = db().execute("SELECT * FROM otps WHERE email=? AND purpose=?",
                       (email, purpose)).fetchone()
    if not row or row["expires"] < time.time() or row["attempts"] >= 5:
        return None, fail("That code has expired. Request a new one.")
    if not check_password_hash(row["code_hash"], code):
        with db():
            db().execute("UPDATE otps SET attempts=attempts+1 WHERE email=? AND purpose=?",
                         (email, purpose))
        return None, fail("Wrong code. Check it and try again.")
    with db():
        db().execute("DELETE FROM otps WHERE email=? AND purpose=?", (email, purpose))
    return json.loads(row["payload"]), None


@app.post("/api/register")
def register():
    data = body()
    email = text(data, "email").lower()
    if not EMAIL_RE.match(email):
        return fail(DOMAIN_ERROR, 403, "domain")
    name = text(data, "name", 80)
    role = text(data, "role")
    password = str(data.get("password") or "")
    if not name or role not in ("student", "staff"):
        return fail("Enter your name and choose student or staff.")
    if password_problem(password):
        return fail(password_problem(password))
    if db().execute("SELECT 1 FROM users WHERE login_id=?", (email,)).fetchone():
        return fail("An account already exists for this email. Log in instead.", 409)
    error = issue_otp(email, "register", {
        "name": name, "role": role, "password_hash": generate_password_hash(password),
        "reg_no": text(data, "reg_no", 30), "department": text(data, "department", 80),
        "phone": text(data, "phone", 15),
    })
    return error or jsonify(ok=True, demo=not config.SMTP_HOST)


@app.post("/api/register/verify")
def register_verify():
    data = body()
    email = text(data, "email").lower()
    if not EMAIL_RE.match(email):
        return fail(DOMAIN_ERROR, 403, "domain")
    details, error = use_otp(email, "register", text(data, "code", 6))
    if error:
        return error
    try:
        with db():
            cursor = db().execute(
                "INSERT INTO users (name, login_id, password_hash, role, reg_no, department, phone, created_at)"
                " VALUES (?,?,?,?,?,?,?,?)",
                (details["name"], email, details["password_hash"], details["role"],
                 details["reg_no"], details["department"], details["phone"], now()))
    except sqlite3.IntegrityError:
        return fail("An account already exists for this email. Log in instead.", 409)
    session["user_id"] = cursor.lastrowid
    return jsonify(ok=True, next=url_for("dashboard", portal="user"))


@app.post("/api/forgot")
def forgot():
    email = text(body(), "email").lower()
    if not EMAIL_RE.match(email):
        return fail(DOMAIN_ERROR, 403, "domain")
    user = db().execute("SELECT 1 FROM users WHERE login_id=? AND role IN ('student','staff')",
                        (email,)).fetchone()
    if user:
        error = issue_otp(email, "reset", {})
        if error:
            return error
    return jsonify(ok=True, demo=not config.SMTP_HOST)


@app.post("/api/forgot/reset")
def forgot_reset():
    data = body()
    email = text(data, "email").lower()
    password = str(data.get("password") or "")
    if password_problem(password):
        return fail(password_problem(password))
    _, error = use_otp(email, "reset", text(data, "code", 6))
    if error:
        return error
    with db():
        db().execute("UPDATE users SET password_hash=?, must_change=0 WHERE login_id=?",
                     (generate_password_hash(password), email))
    return jsonify(ok=True, next=url_for("login_page", portal="user"))


@app.post("/api/login/<portal>")
def login(portal):
    if portal not in PORTALS:
        abort(404)
    data = body()
    login_id = text(data, "login_id").lower()
    if portal != "worker" and not EMAIL_RE.match(login_id):
        return fail(DOMAIN_ERROR, 403, "domain")
    key = f"{portal}:{login_id}:{request.remote_addr}"
    if locked(key):
        return fail("Too many wrong attempts. Try again in 5 minutes.", 429, "locked")
    user = db().execute("SELECT * FROM users WHERE login_id=?", (login_id,)).fetchone()
    if (not user or user["role"] not in PORTALS[portal]
            or not check_password_hash(user["password_hash"], str(data.get("password") or ""))):
        FAILED.setdefault(key, []).append(time.time())
        return fail("Wrong login ID or password.", 401, "bad_login")
    if not user["active"]:
        return fail("This account is blocked. Contact the administrator.", 403, "blocked")
    FAILED.pop(key, None)
    session[f"{portal}_id"] = user["id"]
    if portal == "worker" and data.get("lang") in ("en", "ta"):
        with db():
            db().execute("UPDATE users SET lang=? WHERE id=?", (data["lang"], user["id"]))
    return jsonify(ok=True, next=url_for("dashboard", portal=portal))


@app.post("/api/<portal>/logout")
def logout(portal):
    if portal in PORTALS:
        session.pop(f"{portal}_id", None)
    return jsonify(ok=True, next=url_for("home"))


@app.post("/api/<portal>/password")
def change_password(portal):
    if portal not in PORTALS:
        abort(404)
    user = current(portal)
    if not user:
        return fail("Please log in again.", 401, "login")
    data = body()
    new = str(data.get("new") or "")
    if not check_password_hash(user["password_hash"], str(data.get("old") or "")):
        return fail("The current password is wrong.", 400, "old_wrong")
    if password_problem(new):
        return fail(password_problem(new), 400, "weak")
    if check_password_hash(user["password_hash"], new):
        return fail("Choose a password different from the current one.", 400, "same")
    with db():
        db().execute("UPDATE users SET password_hash=?, must_change=0 WHERE id=?",
                     (generate_password_hash(new), user["id"]))
    return jsonify(ok=True, next=url_for("dashboard", portal=portal))


# ---------------------------------------------------------------- complaints
def room_key(room):
    """'Room No. 101', 'room-101' and '101' all mean the same place."""
    words = re.findall(r"[^\W_]+", room.lower())
    words = [w for w in words if w not in ("room", "class", "classroom", "hall", "no", "number")]
    return "".join(w.lstrip("0") or "0" for w in words) or room.lower()


def similar(a, b):
    a, b = a.lower(), b.lower()
    words_a, words_b = set(re.findall(r"\w{3,}", a)), set(re.findall(r"\w{3,}", b))
    overlap = len(words_a & words_b) / len(words_a | words_b) if words_a | words_b else 0
    return overlap >= 0.5 or difflib.SequenceMatcher(None, a, b).ratio() >= 0.7


def find_duplicate(sector, issue_type, block, key, description="", skip_id=0):
    rows = db().execute(
        "SELECT * FROM issues WHERE sector=? AND issue_type=? AND block=? AND room_key=?"
        " AND status NOT IN ('Resolved','Rejected') AND id<>?",
        (sector, issue_type, block, key, skip_id)).fetchall()
    for row in rows:
        # "Other" covers many problems, so the wording has to match as well.
        if issue_type != "other" or (description and similar(description, row["description"])):
            return row
    return None


def dup_key_for(sector, issue_type, block, key):
    return None if issue_type == "other" else f"{sector}|{issue_type}|{block}|{key}"


def route(sector, issue_type, description):
    """Sends a 'Something else' complaint to the right team using its words."""
    if sector == "general" and issue_type == "other":
        words = description.lower()
        for name, info in config.SECTORS.items():
            if any(re.search(rf"\b{re.escape(k)}s?\b", words) for k in info["keywords"]):
                return name
    return sector


def least_busy_worker(sector):
    row = db().execute(
        "SELECT u.id FROM users u LEFT JOIN issues i ON i.assigned_to=u.id"
        " AND i.status IN ('Submitted','In Progress')"
        " WHERE u.role='worker' AND u.active=1 AND u.sector=?"
        " GROUP BY u.id ORDER BY COUNT(i.id), u.id LIMIT 1", (sector,)).fetchone()
    return row["id"] if row else None


def assign_waiting(sector):
    rows = db().execute(
        "SELECT id FROM issues WHERE sector=? AND assigned_to IS NULL"
        " AND status IN ('Submitted','In Progress') ORDER BY id", (sector,)).fetchall()
    for row in rows:
        db().execute("UPDATE issues SET assigned_to=? WHERE id=?",
                     (least_busy_worker(sector), row["id"]))


def add_history(issue_id, event, status, actor, note=""):
    db().execute("INSERT INTO history (issue_id, event, status, note, actor, created_at)"
                 " VALUES (?,?,?,?,?,?)", (issue_id, event, status, note, actor, now()))


def ticket(issue_id):
    return f"SIGC-{issue_id:04d}"


def issue_list(where="1=1", args=(), private=False):
    """Complaints with their timeline. private=True hides who reported them."""
    rows = db().execute(
        "SELECT i.*, r.name AS reporter_name, r.role AS reporter_role, r.login_id AS reporter_email,"
        " r.phone AS reporter_phone, w.name AS worker_name,"
        " (SELECT COUNT(*) FROM supporters s WHERE s.issue_id=i.id) AS supporters"
        " FROM issues i JOIN users r ON r.id=i.reporter_id"
        " LEFT JOIN users w ON w.id=i.assigned_to"
        f" WHERE {where} ORDER BY i.id DESC", args).fetchall()
    timeline = {}
    for h in db().execute(
            "SELECT h.* FROM history h JOIN issues i ON i.id=h.issue_id"
            f" WHERE {where} ORDER BY h.id", args):
        item = dict(h)
        if private and item["event"] == "created":
            item["actor"] = ""
        timeline.setdefault(h["issue_id"], []).append(item)
    result = []
    for row in rows:
        item = dict(row)
        item.pop("dup_key")
        item.pop("room_key")
        item["ticket"] = ticket(row["id"])
        item["image_url"] = url_for("upload", name=row["image"])
        item["history"] = timeline.get(row["id"], [])
        if private:
            for field in ("reporter_name", "reporter_email", "reporter_phone", "reporter_id"):
                item.pop(field)
        result.append(item)
    return result


def valid_location(sector, issue_type, block, room):
    return (sector in config.SECTORS and issue_type in config.SECTORS[sector]["types"]
            and block in config.BLOCKS and bool(room))


def duplicate_reply(row, user):
    """Records that another person has the same problem, without a new complaint."""
    if row["reporter_id"] != user["id"]:
        with db():
            db().execute("INSERT OR IGNORE INTO supporters (issue_id, user_id) VALUES (?,?)",
                         (row["id"], user["id"]))
    return jsonify(duplicate=True, message=DUPLICATE_MESSAGE, ticket=ticket(row["id"]),
                   status=row["status"], id=row["id"])


def save_photo(file):
    """Checks that the upload is a real picture and re-saves it (removes hidden data)."""
    try:
        image = Image.open(file.stream)
        if image.format not in ("JPEG", "PNG", "WEBP"):
            return None
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail((1600, 1600))
    except Exception:
        return None
    name = f"{uuid.uuid4().hex}.jpg"
    image.save(config.UPLOAD_DIR / name, "JPEG", quality=85)
    return name


@app.get("/api/user/issues")
@api("user")
def user_issues(user):
    mine = issue_list("i.reporter_id=?", (user["id"],), private=True)
    joined = issue_list("i.id IN (SELECT issue_id FROM supporters WHERE user_id=?)",
                        (user["id"],), private=True)
    for item in joined:
        item["joined"] = True
    return jsonify(issues=sorted(mine + joined, key=lambda i: -i["id"]))


@app.get("/api/user/check")
@api("user")
def check_duplicate(user):
    a = request.args
    sector, issue_type, block = a.get("sector", ""), a.get("issue_type", ""), a.get("block", "")
    room = a.get("room", "").strip()[:40]
    if not valid_location(sector, issue_type, block, room):
        return jsonify(duplicate=False)
    row = find_duplicate(route(sector, issue_type, a.get("description", "")), issue_type,
                         block, room_key(room), a.get("description", "")[:600])
    if not row:
        return jsonify(duplicate=False)
    return jsonify(duplicate=True, message=DUPLICATE_MESSAGE,
                   ticket=ticket(row["id"]), status=row["status"])


@app.post("/api/user/issues")
@api("user")
def create_issue(user):
    form = request.form
    sector, issue_type, block = form.get("sector", ""), form.get("issue_type", ""), form.get("block", "")
    room = form.get("room", "").strip()[:40]
    description = form.get("description", "").strip()[:600]
    priority = form.get("priority", "Normal")
    if not valid_location(sector, issue_type, block, room):
        return fail("Choose the team, problem, block and room.")
    if len(description) < 5:
        return fail("Describe the problem in a few words.")
    if priority not in config.PRIORITIES:
        priority = "Normal"
    sector = route(sector, issue_type, description)
    key = room_key(room)
    existing = find_duplicate(sector, issue_type, block, key, description)
    if existing:
        return duplicate_reply(existing, user)
    photo = request.files.get("photo")
    if not photo or not photo.filename:
        return fail("Add a photo of the problem.")
    name = save_photo(photo)
    if not name:
        return fail("That file is not a usable picture. Upload a JPG, PNG or WEBP photo.")
    try:
        with db():
            db().execute("BEGIN IMMEDIATE")  # one complaint at a time, so duplicates can't slip in
            existing = find_duplicate(sector, issue_type, block, key, description)
            if not existing:
                stamp = now()
                issue_id = db().execute(
                    "INSERT INTO issues (reporter_id, sector, issue_type, block, room, room_key,"
                    " description, priority, image, assigned_to, dup_key, created_at, updated_at)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (user["id"], sector, issue_type, block, room, key, description, priority, name,
                     least_busy_worker(sector), dup_key_for(sector, issue_type, block, key),
                     stamp, stamp)).lastrowid
                add_history(issue_id, "created", "Submitted", user["name"])
    except sqlite3.Error:
        (config.UPLOAD_DIR / name).unlink(missing_ok=True)
        raise
    if existing:
        (config.UPLOAD_DIR / name).unlink(missing_ok=True)
        return duplicate_reply(existing, user)
    return jsonify(ok=True, ticket=ticket(issue_id), sector=sector, id=issue_id), 201


@app.get("/uploads/<name>")
def upload(name):
    issue = db().execute("SELECT * FROM issues WHERE image=?", (name,)).fetchone()
    if not issue:
        abort(404)
    admin, worker, user = current("admin"), current("worker"), current("user")
    allowed = bool(admin) or bool(worker and worker["sector"] == issue["sector"])
    if not allowed and user:
        allowed = issue["reporter_id"] == user["id"] or bool(db().execute(
            "SELECT 1 FROM supporters WHERE issue_id=? AND user_id=?",
            (issue["id"], user["id"])).fetchone())
    if not allowed:
        abort(403)
    return send_from_directory(config.UPLOAD_DIR, name, max_age=0)


# ---------------------------------------------------------------- worker
@app.get("/api/worker/issues")
@api("worker")
def worker_issues(worker):
    return jsonify(issues=issue_list("i.sector=?", (worker["sector"],)), me=worker["id"])


@app.post("/api/worker/issues/<int:issue_id>")
@api("worker")
def worker_update(worker, issue_id):
    data = body()
    status, note = text(data, "status"), text(data, "note", 500)
    moves = {"In Progress": ("Submitted",), "Work Done": ("In Progress",)}
    if status not in moves:
        return fail("That status change is not allowed.", 400, "not_allowed")
    if status == "Work Done" and not note:
        return fail("Write what you fixed.", 400, "need_note")
    with db():
        db().execute("BEGIN IMMEDIATE")
        issue = db().execute("SELECT * FROM issues WHERE id=? AND sector=?",
                             (issue_id, worker["sector"])).fetchone()
        if not issue:
            return fail("Complaint not found.", 404, "not_found")
        if issue["status"] not in moves[status]:
            return fail("This complaint was already updated.", 409, "stale")
        db().execute("UPDATE issues SET status=?, assigned_to=?, updated_at=? WHERE id=?",
                     (status, worker["id"], now(), issue_id))
        add_history(issue_id, "status", status, worker["name"], note)
    return jsonify(ok=True)


@app.post("/api/worker/language")
@api("worker", allow_must_change=True)
def worker_language(worker):
    lang = text(body(), "lang")
    if lang not in ("en", "ta"):
        return fail("Unknown language.")
    with db():
        db().execute("UPDATE users SET lang=? WHERE id=?", (lang, worker["id"]))
    return jsonify(ok=True)


# ---------------------------------------------------------------- admin
@app.get("/api/admin/overview")
@api("admin")
def admin_overview(_admin):
    workers = db().execute(
        "SELECT u.id, u.name, u.login_id, u.sector, u.phone, u.active,"
        " COUNT(i.id) AS open_jobs FROM users u LEFT JOIN issues i ON i.assigned_to=u.id"
        " AND i.status IN ('Submitted','In Progress') WHERE u.role='worker'"
        " GROUP BY u.id ORDER BY u.sector, u.name").fetchall()
    users = db().execute(
        "SELECT u.id, u.name, u.login_id, u.role, u.department, u.reg_no, u.phone, u.active,"
        " (SELECT COUNT(*) FROM issues i WHERE i.reporter_id=u.id) AS complaints"
        " FROM users u WHERE u.role IN ('student','staff') ORDER BY u.id DESC").fetchall()
    return jsonify(issues=issue_list(), workers=[dict(w) for w in workers],
                   users=[dict(u) for u in users])


@app.post("/api/admin/issues/<int:issue_id>")
@api("admin")
def admin_update(admin, issue_id):
    data = body()
    note = text(data, "note", 500)
    try:
        with db():
            db().execute("BEGIN IMMEDIATE")
            issue = db().execute("SELECT * FROM issues WHERE id=?", (issue_id,)).fetchone()
            if not issue:
                return fail("Complaint not found.", 404)
            status = text(data, "status") or issue["status"]
            sector = text(data, "sector") or issue["sector"]
            if status not in config.STATUSES or sector not in config.SECTORS:
                return fail("Choose a valid status and team.")
            if status == "Rejected" and not note:
                return fail("Write why the complaint is rejected.")
            issue_type, assigned = issue["issue_type"], issue["assigned_to"]
            moved = sector != issue["sector"]
            if moved:  # sent to the wrong team, so move it
                issue_type, assigned = "other", least_busy_worker(sector)
            elif "assigned_to" in data:
                assigned = None
                if data["assigned_to"]:
                    worker = db().execute(
                        "SELECT id FROM users WHERE id=? AND role='worker' AND active=1 AND sector=?",
                        (data["assigned_to"], sector)).fetchone()
                    if not worker:
                        return fail("Choose an active worker from this team.")
                    assigned = worker["id"]
            closed = status in config.CLOSED
            if not closed and issue["status"] in config.CLOSED and find_duplicate(
                    sector, issue_type, issue["block"], issue["room_key"],
                    issue["description"], skip_id=issue_id):
                return fail("Another open complaint already covers this problem.", 409)
            db().execute(
                "UPDATE issues SET status=?, sector=?, issue_type=?, assigned_to=?, dup_key=?,"
                " updated_at=? WHERE id=?",
                (status, sector, issue_type, assigned,
                 dup_key_for(sector, issue_type, issue["block"], issue["room_key"]), now(), issue_id))
            if moved:
                add_history(issue_id, "moved", status, admin["name"], note)
            elif status != issue["status"] or note:
                add_history(issue_id, "status", status, admin["name"], note)
    except sqlite3.IntegrityError:
        return fail("That team already has an open complaint for this problem.", 409)
    return jsonify(ok=True)


@app.post("/api/admin/workers")
@api("admin")
def create_worker(_admin):
    data = body()
    name, login_id = text(data, "name", 80), text(data, "login_id", 60).lower()
    sector, password = text(data, "sector"), str(data.get("password") or "")
    if not name or sector not in config.SECTORS:
        return fail("Enter the worker's name and team.")
    if not re.match(r"^[a-z0-9._@-]{3,60}$", login_id):
        return fail("Login ID needs 3 or more letters, numbers, dots or dashes.")
    if password_problem(password):
        return fail(password_problem(password))
    try:
        with db():
            db().execute(
                "INSERT INTO users (name, login_id, password_hash, role, sector, phone, must_change, created_at)"
                " VALUES (?,?,?,'worker',?,?,1,?)",
                (name, login_id, generate_password_hash(password), sector,
                 text(data, "phone", 15), now()))
            assign_waiting(sector)
    except sqlite3.IntegrityError:
        return fail("That login ID is already used.", 409)
    return jsonify(ok=True), 201


@app.post("/api/admin/accounts/<int:user_id>/active")
@api("admin")
def set_active(_admin, user_id):
    active = 1 if body().get("active") else 0
    user = db().execute("SELECT * FROM users WHERE id=? AND role<>'admin'", (user_id,)).fetchone()
    if not user:
        return fail("Account not found.", 404)
    with db():
        db().execute("UPDATE users SET active=? WHERE id=?", (active, user_id))
        if user["role"] == "worker":
            if not active:
                db().execute("UPDATE issues SET assigned_to=NULL WHERE assigned_to=?"
                             " AND status IN ('Submitted','In Progress')", (user_id,))
            assign_waiting(user["sector"])
    return jsonify(ok=True)


@app.post("/api/admin/workers/<int:user_id>/password")
@api("admin")
def reset_worker_password(_admin, user_id):
    password = str(body().get("password") or "")
    if password_problem(password):
        return fail(password_problem(password))
    with db():
        changed = db().execute(
            "UPDATE users SET password_hash=?, must_change=1 WHERE id=? AND role='worker'",
            (generate_password_hash(password), user_id)).rowcount
    return jsonify(ok=True) if changed else fail("Worker not found.", 404)


if __name__ == "__main__":
    host, port = os.environ.get("HOST", "127.0.0.1"), int(os.environ.get("PORT", 5000))
    print(f"\n  SIGC Smart Campus is running at http://{'127.0.0.1' if host == '0.0.0.0' else host}:{port}")
    if not config.SMTP_HOST:
        print("  Email is not set up: OTP codes will be printed here.")
    print()
    app.run(host=host, port=port, threaded=True)

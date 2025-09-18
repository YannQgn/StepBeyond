import os
import json
import base64
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from flask import Flask, request, jsonify, redirect
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request as GoogleRequest
from dotenv import load_dotenv
import smtplib
import re
from assistant.ChatBot import generate_response
from assistant.video import search_youtube_videos
from assistant.fill_video import fill_videos
from assistant.intent import is_exercise_intent, build_video_query
from flask import Response
from cv import gen_lateral_raise_stream, gen_dribble_stream, stop_stream


# -----------------------------------------------------------------------------
# Config & setup
# -----------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "db" / "stepbeyond.sqlite"
SCHEMA = ROOT / "db" / "schema.sql"

load_dotenv(ROOT / ".env")  # charge .env dans backend/.env si présent

APP_SECRET = os.getenv("APP_SECRET", "change-me-in-.env")
FRONTEND_BASE = os.getenv(
    "FRONTEND_BASE", "http://127.0.0.1:5000"
)  # pour la redirection après verify

# Gmail OAuth2 (XOAUTH2)
SMTP_USER = os.getenv("SMTP_USER")  # ex: ton.email@gmail.com
SMTP_CLIENT_ID = os.getenv("SMTP_CLIENT_ID")
SMTP_CLIENT_SECRET = os.getenv("SMTP_CLIENT_SECRET")
SMTP_REFRESH_TOKEN = os.getenv("SMTP_REFRESH_TOKEN")
SMTP_TOKEN_URI = os.getenv(
    "SMTP_ACCESS_TOKEN_URL", "https://oauth2.googleapis.com/token"
)

# Token email
VERIFY_SALT = os.getenv("VERIFY_SALT", "email-verify")
VERIFY_EXPIRES_SECONDS = int(
    os.getenv("VERIFY_EXPIRES_SECONDS", str(60 * 60 * 24))
)  # 24h

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=APP_SECRET,
    JSON_SORT_KEYS=False,
)


# -----------------------------------------------------------------------------
# DB helpers
# -----------------------------------------------------------------------------
def db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


# Initialize DB on boot
with db() as con:
    con.executescript(SCHEMA.read_text(encoding="utf-8"))


# -----------------------------------------------------------------------------
# Small domain helpers
# -----------------------------------------------------------------------------
def bmi_cm_kg(height_cm: int, weight_kg: float) -> float:
    h = height_cm / 100.0
    return round(weight_kg / (h * h), 1)


def session_target(level: str, mobility_mode: str) -> int:
    base = 12 if level == "beginner" else 18 if level == "intermediate" else 22
    if mobility_mode.startswith("wheelchair"):
        base += 2
    if mobility_mode == "crutches":
        base -= 1
    return max(8, min(30, base))


def make_token(email: str) -> str:
    s = URLSafeTimedSerializer(app.config["SECRET_KEY"], salt=VERIFY_SALT)
    return s.dumps({"email": email})


def load_token(token: str):
    s = URLSafeTimedSerializer(app.config["SECRET_KEY"], salt=VERIFY_SALT)
    return s.loads(token, max_age=VERIFY_EXPIRES_SECONDS)


def get_goals_from_request(req) -> list:
    # support form (checkbox) & JSON
    goals = []
    if req.is_json:
        payload = req.get_json(silent=True) or {}
        g = payload.get("goals", [])
        if isinstance(g, list):
            goals = g
    else:
        goals = request.form.getlist("goals")
    return goals


# -----------------------------------------------------------------------------
# Gmail XOAUTH2 sender (like your e.py pattern)
# -----------------------------------------------------------------------------
def gmail_send_html(to_email: str, subject: str, html_body: str):
    """
    Send HTML email via Gmail SMTP using OAuth2 (XOAUTH2).
    Requires refresh token (SMTP_REFRESH_TOKEN) etc. in env.
    """
    if not all([SMTP_USER, SMTP_CLIENT_ID, SMTP_CLIENT_SECRET, SMTP_REFRESH_TOKEN]):
        raise RuntimeError("Gmail OAuth2 env vars missing (SMTP_*)")

    creds = Credentials(
        token=None,
        refresh_token=SMTP_REFRESH_TOKEN,
        client_id=SMTP_CLIENT_ID,
        client_secret=SMTP_CLIENT_SECRET,
        token_uri=SMTP_TOKEN_URI,
        scopes=["https://mail.google.com/"],
    )
    creds.refresh(GoogleRequest())  # exchange refresh -> access token

    # XOAUTH2 string (RFC 7628) — nul-separated (\1)
    auth_str = f"user={SMTP_USER}\1auth=Bearer {creds.token}\1\1"
    auth_b64 = base64.b64encode(auth_str.encode()).decode()

    msg = MIMEText(html_body, "html", "utf-8")
    msg["Subject"] = subject
    msg["From"] = SMTP_USER
    msg["To"] = to_email

    with smtplib.SMTP("smtp.gmail.com", 587) as s:
        s.starttls()
        code, resp = s.docmd("AUTH", "XOAUTH2 " + auth_b64)
        if code != 235:
            raise RuntimeError(f"XOAUTH2 auth failed: {code} {resp}")
        s.sendmail(SMTP_USER, [to_email], msg.as_string())


# -----------------------------------------------------------------------------
# Routes
# -----------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return jsonify(ok=True, service="backend", db=str(DB_PATH.exists()))


@app.post("/api/auth/register")
def register():
    """
    Create user (is_verified=0), store profile, send verification email.
    Accepts form-url-encoded (from your Flask front) or JSON.
    """
    if request.is_json:
        f = request.get_json(silent=True) or {}
        get = lambda k, default="": str(f.get(k, default))
    else:
        f = request.form
        get = lambda k, default="": f.get(k, default)

    email = get("email", "").strip().lower()
    password = get("password", "")
    mobility_mode = get("mobility_mode", "wheelchair_manual")
    level = get("level", "beginner")
    shoulder_pain = 1 if (get("shoulder_pain", "") in ("on", "true", "1")) else 0
    consent = get("consent", "") in ("on", "true", "1")

    try:
        height_cm = int(float(get("height_cm", "0") or 0))
        weight_kg = float(get("weight_kg", "0") or 0.0)
    except ValueError:
        height_cm, weight_kg = 0, 0.0

    goals = get_goals_from_request(request)

    # Validations
    errors = []
    if not EMAIL_RE.match(email):
        errors.append("bad_email")
    if len(password) < 6:
        errors.append("short_pwd")
    if not (100 <= height_cm <= 250):
        errors.append("bad_height")
    if not (20 <= weight_kg <= 400):
        errors.append("bad_weight")
    if not goals:
        errors.append("no_goals")
    if not consent:
        errors.append("no_consent")
    if errors:
        return jsonify(ok=False, errors=errors), 400
    
    PSEUDO_RE = re.compile(r"^[A-Za-z0-9_\-\. ]{3,24}$")

    display_name = (get("display_name","") or "").strip()
    first_name   = (get("first_name","") or "").strip()
    last_name    = (get("last_name","") or "").strip()
    birth_year_s = (get("birth_year","") or "").strip()

    birth_year = None
    if birth_year_s:
        try:
            birth_year = int(birth_year_s)
        except ValueError:
            pass

    # validations
    if not PSEUDO_RE.match(display_name): errors.append("bad_display_name")
    if birth_year is not None:
        year = datetime.utcnow().year
        if not (1900 <= birth_year <= year - 6):  # on suppose 6+ ans
            errors.append("bad_birth_year")

    pwd_hash = generate_password_hash(password)
    bmi = bmi_cm_kg(height_cm, weight_kg)
    target = session_target(level, mobility_mode)

    # Insert user + profile
    try:
        with db() as con:
            cur = con.cursor()
            consent_ts = datetime.utcnow().isoformat(timespec="seconds") if consent else None
            cur.execute(
                """INSERT INTO users(email, password_hash, display_name, first_name, last_name, birth_year, consent_ts)
                VALUES (?,?,?,?,?,?,?)""",
                (email, pwd_hash, display_name, first_name, last_name, birth_year, consent_ts)
            )
            user_id = cur.lastrowid

           
            cur.execute(
                """INSERT INTO profiles(user_id,height_cm,weight_kg,mobility_mode,level,goals_json,
                   shoulder_pain,bmi,session_target_minutes)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (
                    user_id,
                    height_cm,
                    weight_kg,
                    mobility_mode,
                    level,
                    json.dumps(goals, ensure_ascii=False),
                    shoulder_pain,
                    bmi,
                    target,
                ),
            )
            con.commit()
    except sqlite3.IntegrityError:
        return jsonify(ok=False, errors=["email_exists"]), 409

    # Build verification link
    token = make_token(email)
    verify_link = f"{FRONTEND_BASE}/verify?token={token}"

    html = f"""
    <div style="font-family:system-ui;line-height:1.5">
      <h2>Bienvenue sur StepBeyond</h2>
      <p>Confirme ton adresse pour activer ton compte.</p>
      <p>
        <a href="{verify_link}" style="background:#111827;color:#fff;padding:10px 14px;border-radius:8px;text-decoration:none">
          Activer mon compte
        </a>
      </p>
      <p>Ou copie ce lien :<br>{verify_link}</p>
      <p style="color:#6b7280;font-size:12px">Lien valable {int(VERIFY_EXPIRES_SECONDS/3600)}h.</p>
    </div>
    """

    try:
        gmail_send_html(email, "StepBeyond — Active ton compte", html)
    except Exception as e:
        # rollback: supprime l'utilisateur pour éviter "email_exists" au prochain essai
        with db() as con:
            con.execute("DELETE FROM profiles WHERE user_id=?", (user_id,))
            con.execute("DELETE FROM users WHERE id=?", (user_id,))
            con.commit()
        return jsonify(ok=False, errors=["email_send_failed", str(e)]), 500

    return jsonify(
        ok=True, user_id=user_id, profile={"bmi": bmi, "session_target": target}
    )


@app.get("/api/auth/verify")
def verify():
    """
    GET /api/auth/verify?token=...
    Confirme l'email, active l'utilisateur et redirige vers le frontend.
    """
    token = request.args.get("token", "")
    if not token:
        return jsonify(ok=False, error="missing_token"), 400

    try:
        data = load_token(token)
        email = data.get("email")
        if not email:
            raise BadSignature("no email")
    except SignatureExpired:
        return jsonify(ok=False, error="expired"), 400
    except BadSignature:
        return jsonify(ok=False, error="invalid"), 400

    with db() as con:
        cur = con.execute("UPDATE users SET is_verified=1 WHERE email=?", (email,))
        if cur.rowcount == 0:
            return jsonify(ok=False, error="user_not_found"), 404

    # Redirection propre vers le frontend (jolie page)
    return redirect(f"{FRONTEND_BASE}/verify?status=ok")


# (Optionnel) petit login si tu veux tester la suite
@app.post("/api/auth/login")
def login():
    email = (request.form.get("email") or "").strip().lower()
    password = request.form.get("password") or ""
    with db() as con:
        row = con.execute(
            "SELECT id, password_hash, is_verified FROM users WHERE email=?", (email,)
        ).fetchone()
    if not row or not check_password_hash(row["password_hash"], password):
        return jsonify(ok=False, error="invalid_credentials"), 401
    if not row["is_verified"]:
        return jsonify(ok=False, error="not_verified"), 403
    return jsonify(ok=True, user_id=row["id"])

@app.post("/api/chat")
def api_chat():
    data = request.get_json(silent=True) or {}
    msg = (data.get("message") or "").strip()
    if not msg:
        return jsonify(ok=False, error="empty_message"), 400

    raw = generate_response(msg, temperature=float(data.get("temperature", 0.7)), model=data.get("model"))

    # NEW: meilleurs déclencheurs
    m = msg.lower()
    wants_video = ("video" in m) or ("vidéo" in m) or ("youtube" in m)
    placeholders = ("{vid1}" in raw) or ("{vid2}" in raw) or ("{vid3}" in raw)

    need_videos = wants_video or placeholders or is_exercise_intent(msg)

    videos = []
    if need_videos:
        # NEW: meilleure requête "douce" par défaut si le msg ne contient pas de mots-clés
        q = build_video_query(msg)
        if not q.strip():
            q = "respiration assise étirements doux fauteuil"
        videos = search_youtube_videos(q, max_results=3)

    final = fill_videos(raw, videos)

    # Sécurité UX: si le modèle a laissé des placeholders et qu'on n'a pas de liens,
    # on les retire proprement pour éviter d'afficher {vid1} à l'écran.
    for ph in ("{vid1}", "{vid2}", "{vid3}"):
        final = final.replace(ph, "")

    return jsonify(ok=True, reply=final.strip(), videos=videos)

@app.get("/cv/lateral-raise/stream")
def cv_lateral_stream():
    return Response(gen_lateral_raise_stream(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app.post("/cv/lateral-raise/stop")
def cv_lateral_stop():
    stop_stream("lateral")
    return jsonify(ok=True)

@app.get("/cv/dribble/stream")
def cv_dribble_stream():
    return Response(gen_dribble_stream(), mimetype="multipart/x-mixed-replace; boundary=frame")

@app.post("/cv/dribble/stop")
def cv_dribble_stop():
    stop_stream("dribble")
    return jsonify(ok=True)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8000, debug=True)
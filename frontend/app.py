from functools import wraps
from flask import (
    Flask,
    jsonify,
    render_template,
    redirect,
    request,
    url_for,
    flash,
    session,
)
import requests

BACKEND = "http://127.0.0.1:8000"

app = Flask(
    __name__,
    template_folder="pages",
    static_folder="assets",
)
app.secret_key = "change-me"  # à changer

# --- ROUTES PAGES ---

def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Connecte-toi pour accéder à cette page.", "error")
            return redirect(url_for("connect_get"))
        return view(*args, **kwargs)
    return wrapper

@app.route("/")
def home():
    return redirect(url_for("dashboard"))


@app.get("/connect")
def connect_get():
    return render_template("connect.html")


@app.post("/login")
def login():
    # TODO: vérifier en BDD + set session
    # pour l’instant, démo :
    session["user_id"] = 1
    flash("Connexion réussie.", "success")
    return redirect(url_for("dashboard"))


@app.post("/register")
def register():
    r = requests.post(f"{BACKEND}/api/auth/register", data=request.form)
    try:
        j = r.json()
    except Exception:
        j = {}
    if r.ok and j.get("ok"):
        flash(
            "Inscription réussie. Vérifie tes emails pour activer ton compte.",
            "success",
        )
        return redirect(url_for("dashboard"))
    else:
        msg = " / ".join(j.get("errors", ["Erreur inconnue"]))
        flash(f"Erreur inscription : {msg}", "error")
        return redirect(url_for("connect_get"))


@app.get("/verify")
def verify_page():
    token = request.args.get("token")
    status = request.args.get("status")
    if token:
        # délègue l'activation au backend (il redirigera vers /verify?status=ok)
        return redirect(f"{BACKEND}/api/auth/verify?token={token}")
    # arrive ici après redirection du backend
    return render_template("verify.html", status=status or "ok")


# Demo profile (en attendant l’appel backend)
def demo_profile():
    return {
        "display_name": session.get("display_name", "Ybelis"),
        "bmi": 23.8,
        "session_target": 18,
        "mobility_mode": "wheelchair_manual",
        "level": "beginner",
        "goals": ["endurance", "upper_body_strength"],
        "last_activity": "Fauteuil manuel (12 min)"
    }

import datetime as dt

@app.get("/dashboard")
@login_required
def dashboard():
    prof = demo_profile()
    # 3 recommandations rapides “mock”
    recos = [
        {"title":"Poussées assises (élastique)", "duration":8, "intensity":2, "tag":"Haut du corps"},
        {"title":"Respiration guidée 4-4-6", "duration":5, "intensity":1, "tag":"Récup"},
        {"title":"Étirements cou/épaules", "duration":6, "intensity":1, "tag":"Souplesse"},
    ]
    return render_template("dashboard.html", p=prof, recos=recos, today=dt.date.today())


@app.route("/track")
@login_required
def track():
    return render_template("track.html")


@app.get("/exercises")
@login_required
def exercises():
    # catalogue “mock” : tu pourras remplacer par un GET backend plus tard
    items = [
        {"title":"Élévations latérales assis", "duration":8, "intensity":2, "target":"Épaules/bras"},
        {"title":"Rowing élastique", "duration":10, "intensity":2, "target":"Dos"},
        {"title":"Respiration 4-4-6", "duration":5, "intensity":1, "target":"Récupération"},
        {"title":"Étirements trapèzes", "duration":6, "intensity":1, "target":"Souplesse"},
        {"title":"Gainage assis (léger)", "duration":8, "intensity":2, "target":"Tronc"},
        {"title":"Mobilité poignets", "duration":4, "intensity":1, "target":"Articulations"},
    ]
    return render_template("exercices.html", items=items)


@app.route("/journal")
@login_required
def journal():
    return render_template("journal.html")

@app.get("/privacy")
@login_required
def privacy():
    return render_template("privacy.html")

@app.get("/terms")
@login_required
def terms():
    return render_template("terms.html")

# --- page du chatbot ---
@app.get("/assistant")
@login_required
def assistant():
    return render_template("chat.html")


@app.post("/chat")
@login_required
def chat_proxy():
    payload = request.get_json(silent=True) or {}
    try:
        r = requests.post(f"{BACKEND}/api/chat", json=payload, timeout=60)
        return (r.text, r.status_code, {"Content-Type": "application/json"})
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 500


@app.get("/coach-video")
@login_required
def coach_video():
    return render_template("cv.html")


@app.post("/logout")
@login_required
def logout_post():
    session.clear()
    flash("Déconnecté.", "success")
    return redirect(url_for("connect_get"))

@app.get("/logout")
@login_required
def logout_get():
    return logout_post()

# --- ERREURS ---


@app.errorhandler(404)
def not_found(e):
    return (
        render_template("base.html", content="<h2>404</h2><p>Page introuvable.</p>"),
        404,
    )


if __name__ == "__main__":
    app.run(debug=True)

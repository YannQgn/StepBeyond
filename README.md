
# StepBeyond — MVP 🚀

StepBeyond est un MVP d’application d’accompagnement sportif inclusif pour personnes à mobilité réduite.

## Fonctions clés

- 🔐 Inscription + email de confirmation (Gmail OAuth2 via SMTP XOAUTH2)
- 🧠 Assistant (LLM local via Ollama) avec suggestions adaptées + YouTube filtré
- 🎥 Coach vidéo (OpenCV + MediaPipe) : flux MJPEG, compteur de répétitions, alerte sécurité
- 🧭 Pages : Dashboard, Exercices, Journal, Suivi (CSV), Conditions, Confidentialité

⚠️ Prototype éducatif — ne remplace pas un avis médical.

## 🎬 Demo flow

1. Inscription → Email “Activer mon compte” → clic → compte activé
2. Assistant → “Propose 3 exercices assis (8–10 min) adaptés fauteuil manuel.”
 - Réponse courte, sans URL brute, + section Ressources vidéo pertinente
3. Coach vidéo → Élévations latérales assis : compteur + alerte rouge si amplitude trop haute
4. Dashboard/Exercices/Journal → navigation simple et utile

## 🏗️ Architecture

```
StepBeyond/
├─ backend/
│  ├─ app.py                 # API Flask (auth, verify, chat, cv)
│  ├─ cv.py                  # Flux MJPEG + compteurs (OpenCV/MediaPipe)
│  ├─ assistant/
│  │  ├─ main.py
│  │  ├─ ChatBot.py          # Appel LLM (Ollama), prompt sécurisé (pas d’URL)
│  │  ├─ video.py            # Recherche YouTube (clé API + filtres stricts)
│  │  ├─ intent.py           # Détection d’intent + requêtes “safe”
│  │  └─ fill_video.py       # Nettoyage d’URLs + remplissage {vid1..3}
│  ├─ db/
│  │  ├─ schema.sql
│  │  └─ stepbeyond.sqlite   # (généré au run)
│  └─ .env                   # secrets backend (pas commit)
│
├─ frontend/
│  ├─ app.py                 # Flask (pages + proxy /chat)
│  ├─ assets/
│  │  ├─ css/base.css
│  │  └─ media/StepBeyond-*.png
│  └─ pages/
│     ├─ base.html, _header.html, _footer.html
│     ├─ connect.html, verify.html
│     ├─ dashboard.html, exercices.html, journal.html, track.html
│     ├─ chat.html, cv.html
│     ├─ privacy.html, terms.html
│
├─ rq.txt
└─ README.md
```

## ⚙️ Prérequis

- Python 3.10+
- Ollama pour le LLM local → https://ollama.com/download
- (Optionnel) YouTube Data API v3 (clé API)
- Gmail API → OAuth Playground pour le refresh token SMTP

## 🚀 Installation (local)

Créer un seul venv à la racine.

### Windows (PowerShell)

```
cd StepBeyond
python -m venv .venv
.\.venv\Scripts\activate
pip install -r rq.txt
```

### macOS / Linux
```
cd StepBeyond
python3 -m venv .venv
source .venv/bin/activate
pip install -r rq.txt
```

## 🔐 Configuration — backend/.env

Crée un fichier backend/.env :

### Flask / tokens
```
APP_SECRET=remplace_par_une_grosse_chaine_random
FRONTEND_BASE=http://127.0.0.1:5000
```

### Gmail SMTP OAuth2 (XOAUTH2)
```
SMTP_USER=ton.email@gmail.com
SMTP_CLIENT_ID=xxxxxxxxxxxx.apps.googleusercontent.com
SMTP_CLIENT_SECRET=xxxxxxxxxxxxxxxx
SMTP_REFRESH_TOKEN=1//0gXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXXX
SMTP_ACCESS_TOKEN_URL=https://oauth2.googleapis.com/token
```

### Email verify
```
VERIFY_SALT=email-verify
VERIFY_EXPIRES_SECONDS=86400
```

### LLM (Ollama)
```
OLLAMA_URL=http://127.0.0.1:11434/api/generate
OLLAMA_MODEL=llama3
```
### YouTube
```
YT_API_KEY=AIzaSyXXXXXXXXXXXXXXXXXXXXXXXX
```

### Obtenir le SMTP_REFRESH_TOKEN (méthode rapide via OAuth Playground)

1. Google Cloud → activer Gmail API → créer Client OAuth (Web)
URI de redirection autorisée : https://developers.google.com/oauthplayground
(si Consent Screen en mode Testing → ajouter votre compte en Test User)

2. OAuth 2.0 Playground (⚙️) : cocher Use your own credentials (coller Client ID/Secret)
- Access type: Offline
- Force prompt: Consent Screen

3. Scope : https://mail.google.com/ → Authorize → Exchange → copier le Refresh Token
ℹ️ gmail.send ne fonctionne pas pour SMTP XOAUTH2 ; il faut https://mail.google.com/.

## 🗄️ Base de données (SQLite)

backend/db/schema.sql :

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email TEXT UNIQUE NOT NULL,
  password_hash TEXT NOT NULL,
  is_verified INTEGER NOT NULL DEFAULT 0,
  display_name TEXT UNIQUE,
  first_name TEXT,
  last_name TEXT,
  birth_year INTEGER,
  consent_ts DATETIME,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS profiles (
  user_id INTEGER PRIMARY KEY,
  height_cm INTEGER NOT NULL,
  weight_kg REAL NOT NULL,
  mobility_mode TEXT NOT NULL,
  level TEXT NOT NULL,
  goals_json TEXT NOT NULL,
  shoulder_pain INTEGER NOT NULL,
  bmi REAL NOT NULL,
  session_target_minutes INTEGER NOT NULL,
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

```

## ▶️ Lancer

Backend (port 8000)

```
python backend/app.py
# Health check : http://127.0.0.1:8000/api/health
```

Frontend (port 5000) — dans un autre terminal :
```
python frontend/app.py
# Ouvrir http://127.0.0.1:5000/connect
```

## 🤖 Assistant (LLM) & YouTube

Ollama

```
ollama serve
ollama pull llama3
# test API:
curl http://127.0.0.1:11434/api/generate -d "{\"model\":\"llama3\",\"prompt\":\"Bonjour\"}"
```

YouTube

- Mettre YT_API_KEY dans backend/.env
- Le backend filtre strictement les titres (exclut “ergonomique/bureau/music…”)
- Le texte du modèle est nettoyé (suppression d’URL brutes) et enrichi via {vid1..3}

🎥 Coach vidéo (OpenCV + MediaPipe)

- Windows → Paramètres → Confidentialité & sécurité → Caméra
    - “Autoriser les applications de bureau…” = Activé
    - Fermer Zoom/Teams/OBS qui peuvent verrouiller la webcam
- Page : /coach-video → Démarrer
- Choix caméra : menu Caméra (Auto / 0 / 1 / 2 / 3)
- Flux MJPEG : /cv/lateral-raise/stream?cam=1, /cv/dribble/stream?cam=1

## 🔌 API (backend)

- POST /api/auth/register → crée user (non vérifié), stocke profil, envoie email
    - champs : email, password, display_name, first_name?, last_name?, birth_year?, height_cm, weight_kg, mobility_mode, level, goals[], shoulder_pain, consent
- GET /api/auth/verify?token=… → active le compte → redirige vers Frontend /verify?status=ok
- POST /api/auth/login → (optionnel) email+mdp → {ok, user_id}
- POST /api/chat → {message, temperature?, model?} → {ok, reply, videos[]}
- GET /cv/lateral-raise/stream?cam= → MJPEG
- POST /cv/lateral-raise/stop
- GET /cv/dribble/stream?cam= → MJPEG
- POST /cv/dribble/stop
- GET /api/health → ping
| Côté front, un proxy /chat relaie vers le backend (évite le CORS).

## 🧩 Pages (frontend)

- /connect : Connexion / Inscription + questionnaire (IMC/objectif calculés en live)
- /dashboard : indicateurs + suggestions du jour
- /exercises : petit catalogue (mock) + feedback local
- /journal : fatigue/douleur/notes (localStorage pour MVP)
- /track : import CSV capteurs (prévisualisation)
- /assistant : UI chat
- /coach-video : flux caméra + compteur
- /privacy, /terms : mentions courtes

## 🧪 Tests rapides

- Inscription → email reçu → activation OK → connexion possible
- Assistant → “Propose 3 exercices assis (8–10 min)…” → réponse + Ressources vidéo pertinentes
- Coach vidéo → compteur “Élévations latérales” + alerte rouge si amplitude trop haute
- Journal → saisir 2–3 entrées → historique visible

## 🗒️ Licence & mentions

- Prototype académique — contenu “tel quel”, sans garantie ; ne remplace pas un avis médical.
- Données : email/pseudo & paramètres physiques utilisés uniquement pour personnalisation.
- Vous pouvez demander la suppression des données à tout moment.
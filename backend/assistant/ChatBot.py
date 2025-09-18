import os, requests

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3")

def generate_response(user_message: str, temperature: float = 0.7, model: str = None) -> str:
    model = model or OLLAMA_MODEL
    system = (
        "Tu es un coach sportif inclusif et empathique. "
        "Tu aides des personnes en situation de handicap (fauteuil, béquilles, amputations, etc.) "
        "à bouger en sécurité. Rappelle de consulter un médecin si nécessaire. "
        "Réponds en français, clair et concis.\n"
        "CONTRAINTES LOURDES:\n"
        "- N'AJOUTE AUCUNE URL (http/https) dans tes réponses.\n"
        "- Si tu veux suggérer des vidéos, insère UNIQUEMENT les placeholders {vid1}, {vid2}, {vid3} "
        "(zéro autre lien).\n"
        "- Si la demande n'est pas liée à l'activité/respiration/étirements/santé, réponds brièvement et propose une suggestion utile (ex: \"Souhaites-tu un échauffement assis de 5 minutes ?\")."
    )

    prompt = (
f"""{system}

Question utilisateur:
\"\"\"{user_message}\"\"\"

Réponse attendue:
- 2 à 6 phrases maximum.
- Conseils sûrs et adaptés.
- AUCUN lien; placeholders {{vid1}}, {{vid2}}, {{vid3}} uniquement si pertinent.
"""
    )

    payload = {"model": model, "prompt": prompt, "temperature": float(temperature), "stream": False}
    try:
        r = requests.post(OLLAMA_URL, json=payload, timeout=60)
        r.raise_for_status()
        data = r.json()
        return (data.get("response") or "").strip()
    except Exception as e:
        return f"Désolé, je n’ai pas pu générer de réponse ({e})."

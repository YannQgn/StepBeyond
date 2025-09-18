import re

URL_RE = re.compile(r"https?://\S+")

def strip_urls(text: str) -> str:
    return URL_RE.sub("", text or "").strip()

def fill_videos(text: str, links: list[str]) -> str:
    """
    - Supprime toutes les URLs brutes.
    - Remplace {vid1..3} si présents.
    - Sinon, ajoute un bloc 'Ressources vidéo' si links non vides.
    """
    t = strip_urls(text)
    placeholders = ["{vid1}", "{vid2}", "{vid3}"]
    if any(ph in t for ph in placeholders) and links:
        for i, ph in enumerate(placeholders):
            if ph in t and i < len(links):
                t = t.replace(ph, links[i])
        # retire placeholders restants si moins de liens
        for ph in placeholders:
            t = t.replace(ph, "")
        return t.strip()

    if links:
        bullets = "\n".join([f"- {u}" for u in links])
        return f"{t}\n\nRessources vidéo :\n{bullets}".strip()
    return t

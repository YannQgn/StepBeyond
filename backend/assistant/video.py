import os, requests, re

YT_API_KEY = os.getenv("YT_API_KEY", "")

# doit contenir au moins un mot "exercice"
ALLOW_EXER = re.compile(
    r"(exercice|exercices|workout|entrainement|entraînement|étirement|etirement|"
    r"mobilit[eé]|souplesse|yoga|pilates|physio|r[eé]e?ducation|rehab|kin[eé]sio)",
    re.IGNORECASE,
)
# ET au moins un mot de contexte assis/fauteuil/wheelchair
ALLOW_CTX = re.compile(
    r"(assis|fauteuil roulant|wheelchair|seated|chair|upper body|haut du corps|bras|épaules|shoulder|arms|dos|neck|cou)",
    re.IGNORECASE,
)
# bloquer les faux positifs
BLOCK = re.compile(
    r"(ergonomique|bureau|office chair|gaming chair|chaise|setup|unboxing|review|music|lyrics|chanson|parodie|prank|asmr|kids)",
    re.IGNORECASE,
)

def _ok(title: str, desc: str) -> bool:
    text = f"{title}\n{desc}"
    if BLOCK.search(text): return False
    if not ALLOW_EXER.search(text): return False
    if not ALLOW_CTX.search(text): return False
    return True

def search_youtube_videos(query: str, max_results: int = 3):
    if not YT_API_KEY:
        return []
    url = "https://www.googleapis.com/youtube/v3/search"
    # on sur-échantillonne puis on filtre
    params = {
        "part": "snippet",
        "q": query,
        "key": YT_API_KEY,
        "maxResults": max_results * 5,
        "type": "video",
        "safeSearch": "strict",
        "regionCode": "FR",
        "relevanceLanguage": "fr",
        "order": "relevance",
        "videoDuration": "medium"  # cible 4–20 min (8–10 min visé)
    }
    try:
        res = requests.get(url, params=params, timeout=20)
        res.raise_for_status()
        data = res.json()
    except Exception:
        return []

    links = []
    for item in data.get("items", []):
        snippet = item.get("snippet", {}) or {}
        title = snippet.get("title") or ""
        desc = snippet.get("description") or ""
        if not _ok(title, desc):
            continue
        vid = item.get("id", {}).get("videoId")
        if vid:
            links.append(f"https://www.youtube.com/watch?v={vid}")
        if len(links) >= max_results:
            break

    # Fallback FR->EN si rien (toujours filtré)
    if not links:
        params["relevanceLanguage"] = "en"
        params["q"] = query + " seated wheelchair exercises"
        try:
            res = requests.get(url, params=params, timeout=20)
            res.raise_for_status()
            data = res.json()
            # après res.json()
            for item in data.get("items", []):
                title = (item.get("snippet", {}) or {}).get("title") or ""
                # print("CAND:", title)  # <-- décommenter 5 min pour voir

            for item in data.get("items", []):
                snippet = item.get("snippet", {}) or {}
                title = snippet.get("title") or ""
                desc = snippet.get("description") or ""
                if not _ok(title, desc):
                    continue
                vid = item.get("id", {}).get("videoId")
                if vid:
                    links.append(f"https://www.youtube.com/watch?v={vid}")
                if len(links) >= max_results:
                    break
        except Exception:
            pass

    return links

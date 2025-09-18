import re

# mots "exercice"
EX_EXER = re.compile(
    r"(exercice|exercices|workout|entrainement|entraînement|étirement|etirement|"
    r"mobilit[eé]|souplesse|yoga|pilates|physio|r[eé]e?ducation|rehab|kin[eé]sio)",
    re.IGNORECASE,
)
# contexte "assis / fauteuil roulant"
EX_CTX = re.compile(
    r"(assis|fauteuil roulant|wheelchair|seated|chair|haut du corps|upper body|bras|épaules|shoulder|arms|dos|neck|cou)",
    re.IGNORECASE,
)
SYMPTOMS = re.compile(r"(douleur|fatigue|fatigu[eé]|douce|doux)", re.IGNORECASE)

def is_exercise_intent(text: str) -> bool:
    t = text or ""
    return bool(EX_EXER.search(t)) or bool(EX_CTX.search(t)) or bool(SYMPTOMS.search(t))

def build_video_query(user_msg: str) -> str:
    """
    Construit une requête FR safe. On pousse 'exercices assis fauteuil roulant' par défaut,
    puis on ajoute des mots-clés repérés dans la question.
    """
    base = ["exercices", "assis", "fauteuil roulant"]
    if not user_msg:
        return " ".join(base)

    q = user_msg.lower()
    if "respir" in q: base.append("respiration")
    if "étire" in q or "etire" in q: base.append("étirements")
    if "échauff" in q or "echauff" in q: base.append("échauffement")
    if "bras" in q: base.append("bras")
    if "épaule" in q: base.append("épaules")
    if "dos" in q: base.append("dos")
    if "doux" in q or "douce" in q or "fatigue" in q or "douleur" in q: base.append("doux")

    # dédoublonne (préserve l’ordre)
    seen, parts = set(), []
    for w in base:
        if w not in seen:
            seen.add(w); parts.append(w)
    return " ".join(parts)

"""
Score expert : grille de notation pondérée reconstruite à partir de la logique métier
observée (approximation, pas les règles exactes de la banque).
"""

# Poids par critère (somme = 100)
POIDS = {
    "rentabilite": 15,
    "endettement": 15,
    "liquidite": 10,
    "evolution_ca": 10,
    "solvabilite": 15,
    "anciennete": 5,
    "garanties": 10,
    "incidents": 10,
    "secteur": 5,
    "engagements_externes": 5,
}

SECTEUR_RISQUE = {
    "BTP / Promotion immobilière": 0.6,
    "Commerce": 0.75,
    "Industrie": 0.8,
    "Services": 0.85,
    "Agroalimentaire": 0.75,
    "Transport": 0.65,
}


def _note(v, seuils_bas, seuils_haut):
    """Normalise une valeur entre 0 (mauvais) et 1 (excellent) selon des seuils."""
    if v <= seuils_bas:
        return 0.0
    if v >= seuils_haut:
        return 1.0
    return (v - seuils_bas) / (seuils_haut - seuils_bas)


def calculer_score_expert(dossier: dict, indicateurs: dict) -> dict:
    sous_notes = {}

    sous_notes["rentabilite"] = _note(indicateurs["rentabilite_nette"], -0.05, 0.15)
    sous_notes["endettement"] = 1 - _note(indicateurs["endettement"], 0.2, 0.9)
    sous_notes["liquidite"] = _note(indicateurs["liquidite"], 0.6, 2.0)
    sous_notes["evolution_ca"] = _note(indicateurs["croissance_ca_moyenne"], -0.10, 0.20)
    sous_notes["solvabilite"] = 1 - _note(indicateurs["endettement"], 0.3, 0.85)
    sous_notes["anciennete"] = _note(dossier["anciennete_relation"], 0, 15)
    sous_notes["garanties"] = _note(dossier["qualite_garanties"], 0.2, 1.0)
    sous_notes["incidents"] = 1 - _note(dossier["incidents"], 0, 3)
    sous_notes["secteur"] = SECTEUR_RISQUE.get(dossier["secteur"], 0.7)
    sous_notes["engagements_externes"] = 1 - _note(dossier["engagements_autres_banques"], 0, 15)

    score_100 = sum(sous_notes[c] * POIDS[c] for c in POIDS)

    if score_100 >= 75:
        classe, emoji = "Risque faible", "🟢"
    elif score_100 >= 55:
        classe, emoji = "Risque modéré", "🟡"
    elif score_100 >= 35:
        classe, emoji = "Risque élevé", "🟠"
    else:
        classe, emoji = "Risque très élevé", "🔴"

    return {
        "score": round(score_100, 1),
        "classe_risque": classe,
        "emoji": emoji,
        "detail_sous_notes": {k: round(v, 2) for k, v in sous_notes.items()},
        "poids": POIDS,
    }

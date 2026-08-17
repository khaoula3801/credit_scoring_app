"""
Score hybride = alpha * Score_Expert + (1 - alpha) * Score_ML
"""


def calculer_score_hybride(score_expert: float, score_ml, alpha: float = 0.5) -> dict:
    if score_ml is None:
        score_final = score_expert
        note = "Basé uniquement sur le score expert (ML indisponible)"
    else:
        score_final = alpha * score_expert + (1 - alpha) * score_ml
        note = f"{int(alpha*100)}% expert + {int((1-alpha)*100)}% ML"

    score_final = round(score_final, 1)

    if score_final >= 75:
        classe, emoji, niveau = "Risque faible", "🟢", "FAIBLE"
    elif score_final >= 55:
        classe, emoji, niveau = "Risque modéré", "🟡", "MODÉRÉ"
    elif score_final >= 35:
        classe, emoji, niveau = "Risque élevé", "🟠", "ÉLEVÉ"
    else:
        classe, emoji, niveau = "Risque très élevé", "🔴", "TRÈS ÉLEVÉ"

    return {
        "score": score_final,
        "classe_risque": classe,
        "niveau": niveau,
        "emoji": emoji,
        "alpha": alpha,
        "note_pondération": note,
    }


def score_to_notation(score_100: float) -> str:
    """Convertit un score hybride 0-100 en notation lettre A-E (pour comparaison avec la banque)."""
    if score_100 >= 80:
        return "A"
    elif score_100 >= 65:
        return "B"
    elif score_100 >= 50:
        return "C"
    elif score_100 >= 35:
        return "D"
    else:
        return "E"


def recommandation_texte(hybride: dict, indicateurs: dict) -> str:
    points_forts = indicateurs.get("points_forts", [])
    alertes = indicateurs.get("alertes", [])

    txt = f"Le dossier obtient un score hybride de {hybride['score']}/100, correspondant à un niveau de risque {hybride['niveau'].lower()}. "
    if points_forts:
        txt += "Éléments favorables : " + "; ".join(points_forts) + ". "
    if alertes:
        txt += "Points de vigilance : " + "; ".join(alertes) + ". "
    txt += ("Cette analyse constitue une aide à la décision et ne se substitue pas "
            "à la décision finale de la Direction Générale.")
    return txt

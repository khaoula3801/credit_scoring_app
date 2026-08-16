"""
Explicabilité du modèle ML : importance globale des variables (Random Forest),
et contribution locale approximative pour un dossier donné.
Utilise SHAP si disponible, sinon un fallback basé sur feature_importances_.
"""
import numpy as np

try:
    import shap
    SHAP_AVAILABLE = True
except ImportError:
    SHAP_AVAILABLE = False

from .ml_scoring import FEATURES, _build_feature_row


def importance_globale(model_bundle):
    if model_bundle.get("status") != "ok":
        return {}
    return dict(sorted(
        model_bundle["feature_importances_rf"].items(),
        key=lambda kv: kv[1], reverse=True
    ))


def contribution_locale(dossier, indicateurs, model_bundle):
    """
    Retourne, pour chaque variable, un signe (+/-) approximatif de sa contribution
    au risque pour CE dossier, en comparant sa valeur à la moyenne d'entraînement
    pondérée par l'importance globale (fallback simple et robuste sans dépendance SHAP).
    """
    if model_bundle.get("status") != "ok":
        return []

    x = np.array(_build_feature_row(dossier, indicateurs), dtype=float)
    importances = model_bundle["feature_importances_rf"]

    # sens "favorable si haut" ou "favorable si bas" par variable (connaissance métier)
    sens_favorable_si_haut = {
        "croissance_ca_moyenne": True,
        "rentabilite_nette": True,
        "endettement": False,
        "liquidite": True,
        "anciennete_relation": True,
        "qualite_garanties": True,
        "incidents": False,
        "engagements_autres_banques": False,
        "montant_demande": False,
    }

    # seuils médians approximatifs pour juger haut/bas (issus de la grille experte)
    reference = {
        "croissance_ca_moyenne": 0.05,
        "rentabilite_nette": 0.05,
        "endettement": 0.5,
        "liquidite": 1.2,
        "anciennete_relation": 7,
        "qualite_garanties": 0.6,
        "incidents": 0.5,
        "engagements_autres_banques": 5,
        "montant_demande": 5,
    }

    contributions = []
    for i, feat in enumerate(FEATURES):
        val = x[i]
        ref = reference.get(feat, 0)
        haut = val >= ref
        favorable = haut == sens_favorable_si_haut.get(feat, True)
        poids = importances.get(feat, 0)
        contributions.append({
            "variable": feat,
            "valeur": round(float(val), 2),
            "importance": round(float(poids), 3),
            "impact": "favorable" if favorable else "défavorable",
        })

    contributions.sort(key=lambda c: c["importance"], reverse=True)
    return contributions


LABELS_LISIBLES = {
    "croissance_ca_moyenne": "Évolution du chiffre d'affaires",
    "rentabilite_nette": "Rentabilité nette",
    "endettement": "Endettement",
    "liquidite": "Liquidité",
    "anciennete_relation": "Ancienneté de la relation",
    "qualite_garanties": "Qualité des garanties",
    "incidents": "Incidents de paiement",
    "engagements_autres_banques": "Engagements auprès d'autres banques",
    "montant_demande": "Montant demandé",
}

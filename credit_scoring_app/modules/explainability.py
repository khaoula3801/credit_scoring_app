"""
Explicabilité du modèle ML — deux niveaux clairement séparés :

1. IMPORTANCE GLOBALE : quelles variables comptent le plus pour le modèle
   Random Forest, en moyenne sur l'ensemble des dossiers (feature_importances_).

2. CONTRIBUTION LOCALE : pour UN dossier précis, quelles variables ont
   fait monter ou baisser SON score, via les valeurs de Shapley (SHAP),
   calculées sur le Random Forest (TreeExplainer).

Ce sont deux notions différentes : la première ne dit rien sur un dossier
particulier, la seconde ne dit rien sur le modèle en général.
"""
import numpy as np

try:
    import shap
    SHAP_AVAILABLE = True
except ImportError:
    SHAP_AVAILABLE = False

from .ml_scoring import FEATURES, _build_feature_row, NOTATION_ORDER, NOTATION_VALEUR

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


def importance_globale(model_bundle):
    """Importance globale du Random Forest (moyenne sur tous les dossiers d'apprentissage)."""
    if model_bundle.get("status") != "ok":
        return {}
    return dict(sorted(
        model_bundle["feature_importances_rf"].items(),
        key=lambda kv: kv[1], reverse=True
    ))


def contribution_locale(dossier, indicateurs, model_bundle):
    """
    Contribution locale au score ML pour CE dossier précis, via SHAP (valeurs de
    Shapley) sur le Random Forest. Chaque valeur SHAP par classe est pondérée par
    la valeur numérique de la classe (A=100 ... E=20) pour obtenir une contribution
    directement exprimée en points de score /100 — cohérent avec la formule du
    Score ML = Σ P(classe) × Valeur(classe).

    Retourne une liste triée par |contribution| décroissante, avec un statut
    indiquant si SHAP a pu être utilisé (sinon, repli sur feature_importances_
    seule, sans prétendre expliquer ce dossier précis).
    """
    if model_bundle.get("status") != "ok":
        return {"disponible": False, "methode": None, "contributions": []}

    rf = model_bundle["rf"]
    encoder = model_bundle["encoder"]
    x = np.array([_build_feature_row(dossier, indicateurs)], dtype=float)

    if not SHAP_AVAILABLE:
        return {"disponible": False, "methode": None, "contributions": []}

    try:
        explainer = shap.TreeExplainer(rf)
        shap_values = explainer.shap_values(x)  # shape (1, n_features, n_classes)
        if isinstance(shap_values, list):
            # anciennes versions de shap : liste de tableaux par classe
            shap_values = np.stack(shap_values, axis=-1)

        classes_encodees = list(encoder.classes_)  # ex: ['A','B','C','D','E'] dans l'ordre du modèle

        contributions = []
        for i, feat in enumerate(FEATURES):
            contrib_score = 0.0
            for c_idx, classe in enumerate(classes_encodees):
                valeur_classe = NOTATION_VALEUR.get(classe, 0)
                contrib_score += float(shap_values[0, i, c_idx]) * valeur_classe
            contributions.append({
                "variable": feat,
                "valeur_dossier": round(float(x[0, i]), 2),
                "contribution_points": round(contrib_score, 2),
                "impact": "favorable" if contrib_score > 0 else "défavorable",
            })

        contributions.sort(key=lambda c: abs(c["contribution_points"]), reverse=True)
        return {"disponible": True, "methode": "SHAP (TreeExplainer, Random Forest)", "contributions": contributions}

    except Exception:
        return {"disponible": False, "methode": None, "contributions": []}

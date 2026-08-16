"""
Score ML : Régression Logistique (référence interprétable) + Random Forest
(relations non linéaires), entraînés sur les dossiers disponibles en base.
La cible est dérivée de la notation bancaire (A..E -> risque continu 0..1).
"""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import cross_val_score, LeaveOneOut

NOTATION_TO_RISK_CLASS = {"A": 0, "B": 0, "C": 1, "D": 1, "E": 1}  # 0 = sain, 1 = à risque
FEATURES = [
    "croissance_ca_moyenne", "rentabilite_nette", "endettement", "liquidite",
    "anciennete_relation", "qualite_garanties", "incidents", "engagements_autres_banques",
    "montant_demande",
]


def _build_feature_row(dossier, indicateurs):
    return [
        indicateurs["croissance_ca_moyenne"],
        indicateurs["rentabilite_nette"],
        indicateurs["endettement"],
        indicateurs["liquidite"],
        dossier["anciennete_relation"],
        dossier["qualite_garanties"],
        dossier["incidents"],
        dossier["engagements_autres_banques"],
        dossier["montant_demande"],
    ]


def build_training_set(dossiers, analyser_dossier_fn):
    X, y = [], []
    for d in dossiers:
        if not d.get("notation_bancaire"):
            continue
        ind = analyser_dossier_fn(d)
        X.append(_build_feature_row(d, ind))
        y.append(NOTATION_TO_RISK_CLASS.get(d["notation_bancaire"], 1))
    return np.array(X, dtype=float), np.array(y, dtype=int)


def train_models(dossiers, analyser_dossier_fn):
    X, y = build_training_set(dossiers, analyser_dossier_fn)

    result = {"n_samples": len(y), "features": FEATURES}

    if len(y) < 4 or len(set(y)) < 2:
        result["status"] = "insufficient_data"
        return result

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    logreg = LogisticRegression(max_iter=1000)
    rf = RandomForestClassifier(n_estimators=200, max_depth=4, random_state=42)

    logreg.fit(X_scaled, y)
    rf.fit(X, y)

    # Leave-One-Out Cross-Validation (adapté au faible nombre de dossiers)
    loo = LeaveOneOut()
    try:
        acc_logreg = cross_val_score(LogisticRegression(max_iter=1000), X_scaled, y, cv=loo, error_score=np.nan).mean()
        acc_rf = cross_val_score(RandomForestClassifier(n_estimators=200, max_depth=4, random_state=42), X, y, cv=loo, error_score=np.nan).mean()
        if np.isnan(acc_logreg):
            acc_logreg = None
        if np.isnan(acc_rf):
            acc_rf = None
    except Exception:
        acc_logreg, acc_rf = None, None

    result.update({
        "status": "ok",
        "scaler": scaler,
        "logreg": logreg,
        "rf": rf,
        "loocv_accuracy_logreg": acc_logreg,
        "loocv_accuracy_rf": acc_rf,
        "feature_importances_rf": dict(zip(FEATURES, rf.feature_importances_)),
    })
    return result


def calculer_score_ml(dossier, indicateurs, model_bundle) -> dict:
    if model_bundle.get("status") != "ok":
        return {
            "score": None,
            "classe_risque": "Modèle indisponible (pas assez de dossiers historiques)",
            "proba_risque": None,
            "detail": {},
        }

    x = np.array([_build_feature_row(dossier, indicateurs)], dtype=float)
    x_scaled = model_bundle["scaler"].transform(x)

    proba_logreg = model_bundle["logreg"].predict_proba(x_scaled)[0][1]
    proba_rf = model_bundle["rf"].predict_proba(x)[0][1]
    proba_risque = (proba_logreg + proba_rf) / 2

    score_100 = round((1 - proba_risque) * 100, 1)  # score de "santé", 100 = sain

    if score_100 >= 75:
        classe, emoji = "Risque faible", "🟢"
    elif score_100 >= 55:
        classe, emoji = "Risque modéré", "🟡"
    elif score_100 >= 35:
        classe, emoji = "Risque élevé", "🟠"
    else:
        classe, emoji = "Risque très élevé", "🔴"

    return {
        "score": score_100,
        "classe_risque": classe,
        "emoji": emoji,
        "proba_risque_logreg": round(float(proba_logreg), 3),
        "proba_risque_rf": round(float(proba_rf), 3),
        "proba_risque_moyenne": round(float(proba_risque), 3),
    }

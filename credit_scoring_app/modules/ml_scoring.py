"""
Score ML : Régression Logistique + Random Forest, entraînés en MULTICLASSE
pour prédire directement la notation bancaire observée (A/B/C/D/E).

Le "Score ML /100" n'est pas une probabilité de risque brute : c'est une
transformation explicite et documentée des probabilités par classe :

    Score_ML = Σ_c  P(classe=c) × Valeur(c)

avec Valeur(A)=100, Valeur(B)=80, Valeur(C)=60, Valeur(D)=40, Valeur(E)=20.

Cela rend le score reproductible et justifiable (cf. rapport méthodologique).
"""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import cross_val_predict, LeaveOneOut
from sklearn.metrics import accuracy_score, f1_score, balanced_accuracy_score, confusion_matrix

NOTATION_ORDER = ["A", "B", "C", "D", "E"]
NOTATION_VALEUR = {"A": 100, "B": 80, "C": 60, "D": 40, "E": 20}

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
        y.append(d["notation_bancaire"])
    return np.array(X, dtype=float), np.array(y)


def train_models(dossiers, analyser_dossier_fn):
    X, y = build_training_set(dossiers, analyser_dossier_fn)
    result = {"n_samples": len(y), "features": FEATURES}

    classes_presentes = sorted(set(y), key=lambda c: NOTATION_ORDER.index(c) if c in NOTATION_ORDER else 99)
    result["classes_presentes"] = classes_presentes

    if len(y) < 6 or len(classes_presentes) < 2:
        result["status"] = "insufficient_data"
        return result

    encoder = LabelEncoder()
    encoder.fit(classes_presentes)
    y_enc = encoder.transform(y)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    logreg = LogisticRegression(max_iter=2000)
    rf = RandomForestClassifier(n_estimators=300, max_depth=5, random_state=42)

    logreg.fit(X_scaled, y_enc)
    rf.fit(X, y_enc)

    # --- Validation Leave-One-Out (adaptée au faible nombre de dossiers) ---
    loo = LeaveOneOut()
    metrics = {}
    try:
        pred_logreg = cross_val_predict(LogisticRegression(max_iter=2000), X_scaled, y_enc, cv=loo)
        pred_rf = cross_val_predict(RandomForestClassifier(n_estimators=300, max_depth=5, random_state=42), X, y_enc, cv=loo)

        for nom, pred in [("logreg", pred_logreg), ("rf", pred_rf)]:
            metrics[nom] = {
                "accuracy": accuracy_score(y_enc, pred),
                "f1_macro": f1_score(y_enc, pred, average="macro", zero_division=0),
                "balanced_accuracy": balanced_accuracy_score(y_enc, pred),
                "confusion_matrix": confusion_matrix(y_enc, pred, labels=range(len(classes_presentes))).tolist(),
            }
    except Exception:
        metrics = {}

    result.update({
        "status": "ok",
        "scaler": scaler,
        "logreg": logreg,
        "rf": rf,
        "encoder": encoder,
        "classes_presentes": classes_presentes,
        "metrics": metrics,
        "feature_importances_rf": dict(zip(FEATURES, rf.feature_importances_)),
    })
    return result


def _proba_par_classe(proba_array, encoder):
    """Reconstruit un dict {notation: probabilité} pour TOUTES les classes A-E,
    même celles absentes de l'échantillon d'apprentissage (probabilité 0)."""
    proba_dict = {c: 0.0 for c in NOTATION_ORDER}
    for i, cls in enumerate(encoder.classes_):
        proba_dict[cls] = float(proba_array[i])
    return proba_dict


def _score_depuis_probas(proba_dict):
    return sum(proba_dict[c] * NOTATION_VALEUR[c] for c in NOTATION_ORDER)


def calculer_score_ml(dossier, indicateurs, model_bundle) -> dict:
    if model_bundle.get("status") != "ok":
        return {
            "score": None,
            "classe_risque": "Modèle indisponible (pas assez de dossiers historiques avec notation)",
            "notation_estimee": None,
            "detail": {},
        }

    x = np.array([_build_feature_row(dossier, indicateurs)], dtype=float)
    x_scaled = model_bundle["scaler"].transform(x)
    encoder = model_bundle["encoder"]

    proba_logreg = _proba_par_classe(model_bundle["logreg"].predict_proba(x_scaled)[0], encoder)
    proba_rf = _proba_par_classe(model_bundle["rf"].predict_proba(x)[0], encoder)

    # moyenne simple des deux modèles pour la synthèse ML
    proba_synthese = {c: (proba_logreg[c] + proba_rf[c]) / 2 for c in NOTATION_ORDER}

    score_100 = round(_score_depuis_probas(proba_synthese), 1)
    notation_logreg = max(proba_logreg, key=proba_logreg.get)
    notation_rf = max(proba_rf, key=proba_rf.get)
    notation_synthese = max(proba_synthese, key=proba_synthese.get)

    divergence = notation_logreg != notation_rf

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
        "notation_estimee": notation_synthese,
        "notation_logreg": notation_logreg,
        "notation_rf": notation_rf,
        "proba_logreg": proba_logreg,
        "proba_rf": proba_rf,
        "proba_synthese": proba_synthese,
        "divergence_modeles": divergence,
    }

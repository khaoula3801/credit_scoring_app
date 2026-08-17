# Plateforme Intelligente d'Aide à l'Analyse et à la Décision de Crédit

Application Streamlit prête à l'emploi implémentant l'architecture :

```
Dossier → Analyse financière → Score expert → Score ML → Score hybride
→ Explicabilité → Recommandation → Décision DG → PV
```

## Installation

```bash
cd credit_scoring_app
pip install -r requirements.txt
```

## Lancer l'application

```bash
streamlit run app.py
```

L'app s'ouvre sur `http://localhost:8501`.

## Contenu

- `app.py` — application Streamlit (7 pages : Tableau de bord, Nouveau dossier,
  Analyse financière, Scoring, Explicabilité, Comparaison bancaire, Décision & PV)
- `modules/database.py` — SQLite (`data/dossiers.db`, créée automatiquement avec
  15 dossiers de démonstration au premier lancement)
- `modules/financial_analysis.py` — ratios et tendances sur 3 ans
- `modules/expert_scoring.py` — grille de notation experte pondérée
- `modules/ml_scoring.py` — Régression Logistique + Random Forest, évalués en LOOCV
- `modules/hybrid_scoring.py` — score hybride = α×Expert + (1-α)×ML (α réglable dans la sidebar)
- `modules/explainability.py` — importance des variables + contribution locale par dossier
- `modules/pv_generator.py` — génération du Procès-Verbal en PDF (reportlab)

## Remplacer les données de démonstration par tes vraies données

La base est créée avec 15 dossiers synthétiques pour que l'app tourne "out of the box".
Pour utiliser tes vrais dossiers (ex. ta base SQLite anonymisée du PFA) :

1. Adapte le schéma de `modules/database.py::init_db()` à tes colonnes réelles
   (ou renomme tes colonnes pour matcher celles utilisées ici), **ou**
2. Écris un petit script d'import qui lit ton `.db`/`.csv` existant et appelle
   `db.insert_dossier(...)` pour chaque ligne.
3. Supprime `data/dossiers.db` puis relance l'app pour repartir sur tes données
   (sinon les 15 dossiers démo restent en plus des tiens).

## Notes

- Le modèle ML se ré-entraîne automatiquement (mis en cache) à partir de tous les
  dossiers en base qui ont une `notation_bancaire` renseignée. Avec peu de dossiers,
  l'évaluation utilise le Leave-One-Out Cross-Validation (LOOCV), adapté aux petits échantillons.
- La notation bancaire des dossiers démo est **simulée** (formule + bruit aléatoire),
  uniquement pour peupler la page "Comparaison bancaire". Remplace-la par tes vraies
  notations MNS2 dès que possible.
- Le score expert et ses poids (`modules/expert_scoring.py::POIDS`) sont une
  **reconstruction/approximation** — ajuste les poids et seuils à ta grille réelle.

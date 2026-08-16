import base64
import os
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from modules import database as db
from modules.financial_analysis import analyser_dossier
from modules.expert_scoring import calculer_score_expert
from modules.ml_scoring import train_models, calculer_score_ml
from modules.hybrid_scoring import calculer_score_hybride, score_to_notation, recommandation_texte
from modules.explainability import importance_globale, contribution_locale, LABELS_LISIBLES
from modules.pv_generator import generer_pv

# ---------------------------------------------------------------- CONFIG ---
st.set_page_config(
    page_title="Plateforme d'Aide à la Décision de Crédit — Banque Populaire",
    page_icon="assets/logo_circle.png" if os.path.exists("assets/logo_circle.png") else "🏦",
    layout="wide",
)

BP_BLUE = "#003366"
BP_ORANGE = "#F58220"
ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")


@st.cache_data
def load_logo_b64(filename):
    path = os.path.join(ASSETS_DIR, filename)
    if not os.path.exists(path):
        return None
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


LOGO_CIRCLE_B64 = load_logo_b64("logo_circle.png")
LOGO_FULL_B64 = load_logo_b64("logo_full.png")

st.markdown(f"""
<style>
    .main-header {{
        background: linear-gradient(90deg, {BP_BLUE} 0%, #004a8f 100%);
        padding: 1.2rem 1.5rem; border-radius: 10px; margin-bottom: 1.2rem;
        display: flex; align-items: center; gap: 16px;
    }}
    .main-header img {{ height: 46px; }}
    .main-header h1 {{ color: white; margin: 0; font-size: 1.5rem; }}
    .main-header p {{ color: #cfe0f2; margin: 0; font-size: 0.9rem; }}
    div[data-testid="stMetricValue"] {{ color: {BP_BLUE}; }}
    .stButton>button {{ background-color: {BP_ORANGE}; color: white; border: none; }}
</style>
""", unsafe_allow_html=True)


@st.cache_resource
def init_database():
    db.init_db()
    return True


@st.cache_resource
def get_trained_models():
    dossiers = db.get_all_dossiers()
    return train_models(dossiers, analyser_dossier)


init_database()


# ============================================================= CONNEXION ===
def page_connexion():
    if LOGO_FULL_B64:
        st.markdown(f"""
        <style>
        [data-testid="stAppViewContainer"] {{
            background-image: linear-gradient(rgba(255,255,255,0.94), rgba(255,255,255,0.94)),
                               url("data:image/png;base64,{LOGO_FULL_B64}");
            background-size: 480px;
            background-repeat: no-repeat;
            background-position: center 30%;
        }}
        </style>
        """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.3, 1])
    with col2:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown(f"<h2 style='color:{BP_BLUE}; text-align:center;'>Connexion</h2>", unsafe_allow_html=True)
        st.caption("Plateforme d'Aide à l'Analyse et à la Décision de Crédit — Centre d'Affaires Al Istiqlal")

        with st.form("form_connexion"):
            role = st.selectbox("Se connecter en tant que", ["Analyste", "Directeur Général"])
            nom = st.text_input("Nom complet")
            submit = st.form_submit_button("Se connecter", use_container_width=True)

        if submit:
            if not nom.strip():
                st.error("Merci de renseigner ton nom.")
            else:
                st.session_state["auth"] = {
                    "role": "analyste" if role == "Analyste" else "directeur",
                    "nom": nom.strip(),
                }
                st.rerun()


if "auth" not in st.session_state or st.session_state["auth"] is None:
    page_connexion()
    st.stop()

auth = st.session_state["auth"]
model_bundle = get_trained_models()

# ---------------------------------------------------------------- HEADER ---
logo_html = f'<img src="data:image/png;base64,{LOGO_CIRCLE_B64}" />' if LOGO_CIRCLE_B64 else ""
st.markdown(f"""
<div class="main-header">
    {logo_html}
    <div>
        <h1>Plateforme Intelligente d'Aide à l'Analyse et à la Décision de Crédit</h1>
        <p>Banque Populaire — Centre d'Affaires Al Istiqlal · Score expert + Machine Learning + Explicabilité</p>
    </div>
</div>
""", unsafe_allow_html=True)

# ------------------------------------------------------------- SIDEBAR ---
st.sidebar.markdown(f"**Connecté(e) :** {auth['nom']}")
st.sidebar.caption("Analyste" if auth["role"] == "analyste" else "Direction Générale")
if st.sidebar.button("Se déconnecter"):
    st.session_state["auth"] = None
    st.rerun()

st.sidebar.markdown("---")
st.sidebar.title("Navigation")
page = st.sidebar.radio("", [
    "Tableau de bord",
    "Nouveau dossier",
    "Analyse financière",
    "Scoring",
    "Explicabilité",
    "Comparaison bancaire",
    "Décision & PV",
], label_visibility="collapsed")

dossiers = db.get_all_dossiers()
noms = {d["id"]: f"{d['reference_dossier']} — {d['nom_client']}" for d in dossiers}

if "dossier_id" not in st.session_state and dossiers:
    st.session_state["dossier_id"] = dossiers[-1]["id"]

if page not in ("Tableau de bord", "Nouveau dossier"):
    st.sidebar.markdown("---")
    selected = st.sidebar.selectbox(
        "Dossier sélectionné",
        options=list(noms.keys()),
        format_func=lambda i: noms[i],
        index=list(noms.keys()).index(st.session_state.get("dossier_id", dossiers[0]["id"])) if dossiers else 0,
    )
    st.session_state["dossier_id"] = selected

alpha = st.sidebar.slider("Pondération score hybride (Expert vs ML)", 0.0, 1.0, 0.5, 0.05,
                           help="1.0 = 100% expert, 0.0 = 100% ML")
st.sidebar.caption(f"→ {int(alpha*100)}% Expert / {int((1-alpha)*100)}% ML")


def get_current_dossier():
    did = st.session_state.get("dossier_id")
    if did is None:
        return None
    return db.get_dossier(did)


def fmt_montant(valeur, unite):
    return f"{valeur:,.0f} {unite}".replace(",", " ")


# ============================================================= DASHBOARD ===
if page == "Tableau de bord":
    st.subheader("Vue d'ensemble")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Dossiers en base", len(dossiers))
    risques = []
    for d in dossiers:
        ind = analyser_dossier(d)
        se = calculer_score_expert(d, ind)
        risques.append(se["score"])
    c2.metric("Score expert moyen", f"{sum(risques)/len(risques):.1f}/100" if risques else "-")
    c3.metric("Modèle ML", "Entraîné" if model_bundle.get("status") == "ok" else "Données insuffisantes")
    if model_bundle.get("status") == "ok" and model_bundle.get("loocv_accuracy_rf") is not None:
        c4.metric("Précision LOOCV (RF)", f"{model_bundle['loocv_accuracy_rf']*100:.0f}%")
    else:
        c4.metric("Précision LOOCV (RF)", "N/A")

    st.markdown("---")
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("**Répartition par type de crédit**")
        df = pd.DataFrame(dossiers)
        if not df.empty:
            counts = df["type_credit"].value_counts().reset_index()
            counts.columns = ["type_credit", "count"]
            fig = px.pie(counts, names="type_credit", values="count",
                         color_discrete_sequence=[BP_BLUE, BP_ORANGE, "#7FA9D6"])
            st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown("**Répartition des notations bancaires**")
        df = pd.DataFrame(dossiers)
        if not df.empty:
            counts = df["notation_bancaire"].value_counts().reindex(list("ABCDE")).fillna(0).reset_index()
            counts.columns = ["notation", "count"]
            fig = px.bar(counts, x="notation", y="count", color="notation",
                         color_discrete_sequence=px.colors.sequential.Blues_r)
            st.plotly_chart(fig, use_container_width=True)

    st.markdown("**Liste des dossiers**")
    df_display = pd.DataFrame(dossiers).copy()
    if not df_display.empty:
        df_display["montant"] = df_display.apply(
            lambda r: fmt_montant(r["montant_demande"], r["unite_montant"] or "MDH"), axis=1
        )
        df_display["statut"] = df_display["decision_dg"].fillna("En attente")
        df_display = df_display[[
            "reference_dossier", "nom_client", "type_credit", "secteur", "montant",
            "notation_bancaire", "statut"
        ]].rename(columns={
            "reference_dossier": "Référence", "nom_client": "Client", "type_credit": "Type de crédit",
            "secteur": "Secteur", "montant": "Montant", "notation_bancaire": "Notation banque",
            "statut": "Statut décision"
        })
        st.dataframe(df_display, use_container_width=True, hide_index=True)


# ========================================================== NOUVEAU DOSSIER ===
elif page == "Nouveau dossier":
    st.subheader("Saisie d'un nouveau dossier de crédit")

    with st.form("form_dossier"):
        c1, c2, c3 = st.columns(3)
        nom_client = c1.text_input("Nom du client / entreprise")
        type_credit = c2.selectbox("Type de crédit", db.TYPES_CREDIT)
        secteur = c3.selectbox("Secteur d'activité", db.SECTEURS)

        c1, c2, c3 = st.columns(3)
        montant_demande = c1.number_input("Montant demandé", min_value=0.0, value=5000.0, step=100.0)
        unite_montant = c2.selectbox("Unité", db.UNITES_MONTANT, index=1)
        duree_mois = c3.selectbox("Durée (mois)", [12, 24, 36, 60, 84, 120])

        st.markdown(f"**Chiffre d'affaires ({unite_montant})**")
        c1, c2, c3 = st.columns(3)
        ca_n2 = c1.number_input("CA N-2", min_value=0.0, value=10000.0)
        ca_n1 = c2.number_input("CA N-1", min_value=0.0, value=11000.0)
        ca_n = c3.number_input("CA N", min_value=0.0, value=12000.0)

        st.markdown(f"**Résultat net ({unite_montant})**")
        c1, c2 = st.columns(2)
        resultat_net_n1 = c1.number_input("Résultat net N-1", value=800.0)
        resultat_net_n = c2.number_input("Résultat net N", value=1000.0)

        st.markdown("**Indicateurs financiers**")
        c1, c2, c3 = st.columns(3)
        endettement = c1.slider("Endettement (%)", 0, 100, 50) / 100
        liquidite = c2.number_input("Ratio de liquidité", min_value=0.0, value=1.2, step=0.1)
        qualite_garanties = c3.slider("Qualité des garanties (%)", 0, 100, 60) / 100

        c1, c2, c3 = st.columns(3)
        anciennete_relation = c1.number_input("Ancienneté de la relation (années)", min_value=0, value=5)
        incidents = c2.number_input("Nombre d'incidents de paiement", min_value=0, value=0)
        engagements_autres_banques = c3.number_input(f"Engagements auprès d'autres banques ({unite_montant})", min_value=0.0, value=200.0)

        notation_bancaire = st.selectbox(
            "Notation bancaire observée (si connue, sinon laisser vide)",
            [""] + db.NOTATIONS
        )

        submitted = st.form_submit_button("Enregistrer le dossier")

    if submitted:
        if not nom_client:
            st.error("Le nom du client est obligatoire.")
        else:
            new_id = db.insert_dossier({
                "nom_client": nom_client, "type_credit": type_credit, "secteur": secteur,
                "montant_demande": montant_demande, "unite_montant": unite_montant, "duree_mois": duree_mois,
                "ca_n2": ca_n2, "ca_n1": ca_n1, "ca_n": ca_n,
                "resultat_net_n1": resultat_net_n1, "resultat_net_n": resultat_net_n,
                "endettement": endettement, "liquidite": liquidite,
                "anciennete_relation": anciennete_relation, "qualite_garanties": qualite_garanties,
                "incidents": incidents, "engagements_autres_banques": engagements_autres_banques,
                "notation_bancaire": notation_bancaire or None,
            })
            st.session_state["dossier_id"] = new_id
            nouveau = db.get_dossier(new_id)
            st.cache_resource.clear()
            st.success(f"Dossier **{nouveau['reference_dossier']}** enregistré avec succès. "
                       f"Va dans les autres onglets pour l'analyser.")


# ============================================================= ANALYSE FIN ===
elif page == "Analyse financière":
    dossier = get_current_dossier()
    if dossier is None:
        st.info("Aucun dossier disponible. Crée d'abord un dossier.")
    else:
        unite = dossier["unite_montant"] or "MDH"
        st.subheader(f"Analyse financière — {dossier['nom_client']} ({dossier['reference_dossier']})")
        ind = analyser_dossier(dossier)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Croissance CA moyenne", f"{ind['croissance_ca_moyenne']*100:.1f}%")
        c2.metric("Rentabilité nette", f"{ind['rentabilite_nette']*100:.1f}%")
        c3.metric("Endettement", f"{ind['endettement']*100:.0f}%")
        c4.metric("Liquidité", f"{ind['liquidite']:.2f}")

        col1, col2 = st.columns(2)
        with col1:
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=list(ind["serie_ca"].keys()), y=list(ind["serie_ca"].values()),
                mode="lines+markers", name="CA", line=dict(color=BP_BLUE, width=3)
            ))
            fig.update_layout(title=f"Évolution du chiffre d'affaires ({unite})", height=350)
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            fig2 = go.Figure()
            fig2.add_trace(go.Bar(
                x=list(ind["serie_resultat"].keys()), y=list(ind["serie_resultat"].values()),
                marker_color=BP_ORANGE, name="Résultat net"
            ))
            fig2.update_layout(title=f"Évolution du résultat net ({unite})", height=350)
            st.plotly_chart(fig2, use_container_width=True)

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("#### Points forts")
            if ind["points_forts"]:
                for p in ind["points_forts"]:
                    st.success(p)
            else:
                st.caption("Aucun point fort particulier détecté.")
        with col2:
            st.markdown("#### Points de vigilance")
            if ind["alertes"]:
                for a in ind["alertes"]:
                    st.error(a)
            else:
                st.caption("Aucune alerte particulière détectée.")


# =================================================================== SCORING ===
elif page == "Scoring":
    dossier = get_current_dossier()
    if dossier is None:
        st.info("Aucun dossier disponible. Crée d'abord un dossier.")
    else:
        st.subheader(f"Scoring — {dossier['nom_client']} ({dossier['reference_dossier']})")
        ind = analyser_dossier(dossier)
        se = calculer_score_expert(dossier, ind)
        sm = calculer_score_ml(dossier, ind, model_bundle)
        sh = calculer_score_hybride(se["score"], sm.get("score"), alpha)

        c1, c2, c3 = st.columns(3)
        c1.metric("Score Expert", f"{se['score']}/100", se["classe_risque"])
        c2.metric("Score ML", f"{sm['score']}/100" if sm.get("score") is not None else "N/A",
                   sm.get("classe_risque"))
        c3.metric("Score Hybride", f"{sh['score']}/100", f"{sh['classe_risque']}")

        st.markdown("---")
        st.markdown("#### Détail du score expert")
        detail_df = pd.DataFrame([
            {"Critère": k, "Poids (%)": se["poids"][k], "Note (0-1)": v}
            for k, v in se["detail_sous_notes"].items()
        ])
        fig = px.bar(detail_df, x="Critère", y="Note (0-1)", color="Poids (%)",
                     color_continuous_scale=[BP_ORANGE, BP_BLUE])
        st.plotly_chart(fig, use_container_width=True)

        if model_bundle.get("status") == "ok":
            st.markdown("#### Détail du score ML")
            c1, c2 = st.columns(2)
            c1.metric("Proba. de risque (Régression Logistique)", f"{sm['proba_risque_logreg']*100:.1f}%")
            c2.metric("Proba. de risque (Random Forest)", f"{sm['proba_risque_rf']*100:.1f}%")
        else:
            st.warning("Le modèle ML nécessite au moins quelques dossiers avec notation bancaire renseignée.")

        st.markdown("#### Score hybride")
        st.info(f"Score hybride = {alpha:.2f} × Score Expert + {1-alpha:.2f} × Score ML → **{sh['score']}/100** "
                f"({sh['note_pondération']})")
        st.caption(f"Notation équivalente estimée : **{score_to_notation(sh['score'])}**")


# ============================================================= EXPLICABILITE ===
elif page == "Explicabilité":
    dossier = get_current_dossier()
    if dossier is None:
        st.info("Aucun dossier disponible.")
    elif model_bundle.get("status") != "ok":
        st.warning("Le modèle ML n'est pas encore entraîné : ajoute des dossiers avec une notation bancaire renseignée.")
    else:
        st.subheader(f"Explicabilité — {dossier['nom_client']} ({dossier['reference_dossier']})")
        ind = analyser_dossier(dossier)

        st.markdown("#### Importance globale des variables (Random Forest)")
        imp = importance_globale(model_bundle)
        imp_df = pd.DataFrame([
            {"Variable": LABELS_LISIBLES.get(k, k), "Importance": v} for k, v in imp.items()
        ])
        fig = px.bar(imp_df, x="Importance", y="Variable", orientation="h",
                     color="Importance", color_continuous_scale=[BP_ORANGE, BP_BLUE])
        fig.update_layout(yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("#### Contribution locale pour ce dossier")
        contrib = contribution_locale(dossier, ind, model_bundle)
        for c in contrib:
            label = LABELS_LISIBLES.get(c["variable"], c["variable"])
            marqueur = "▲" if c["impact"] == "favorable" else "▼"
            st.write(f"{marqueur} **{label}** (valeur = {c['valeur']}, importance = {c['importance']}) "
                     f"→ contribution **{c['impact']}**")


# ============================================================ COMPARAISON ===
elif page == "Comparaison bancaire":
    st.subheader("Comparaison Banque vs Expert vs ML vs Hybride")

    rows = []
    for d in dossiers:
        ind = analyser_dossier(d)
        se = calculer_score_expert(d, ind)
        sm = calculer_score_ml(d, ind, model_bundle)
        sh = calculer_score_hybride(se["score"], sm.get("score"), alpha)
        rows.append({
            "Référence": d["reference_dossier"], "Client": d["nom_client"],
            "Banque": d.get("notation_bancaire") or "-",
            "Expert": score_to_notation(se["score"]),
            "ML": score_to_notation(sm["score"]) if sm.get("score") is not None else "-",
            "Hybride": score_to_notation(sh["score"]),
            "Score Hybride": sh["score"],
        })

    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)

    df_valid = df[df["Banque"] != "-"]
    if not df_valid.empty:
        taux_concordance_expert = (df_valid["Banque"] == df_valid["Expert"]).mean() * 100
        taux_concordance_hybride = (df_valid["Banque"] == df_valid["Hybride"]).mean() * 100
        c1, c2 = st.columns(2)
        c1.metric("Taux de concordance Expert vs Banque", f"{taux_concordance_expert:.0f}%")
        c2.metric("Taux de concordance Hybride vs Banque", f"{taux_concordance_hybride:.0f}%")


# ================================================================ DECISION ===
elif page == "Décision & PV":
    dossier = get_current_dossier()
    if dossier is None:
        st.info("Aucun dossier disponible.")
    else:
        st.subheader(f"Décision & PV — {dossier['nom_client']} ({dossier['reference_dossier']})")
        ind = analyser_dossier(dossier)
        se = calculer_score_expert(dossier, ind)
        sm = calculer_score_ml(dossier, ind, model_bundle)
        sh = calculer_score_hybride(se["score"], sm.get("score"), alpha)
        reco = recommandation_texte(sh, ind)

        st.markdown("#### Recommandation analytique (système)")
        st.info(reco)

        st.markdown("---")

        # ---- Partie ANALYSTE : commentaire pour défendre le dossier ----
        st.markdown("#### Commentaire de l'analyste")
        if auth["role"] == "analyste":
            commentaire_defaut = dossier.get("commentaire_analyste") or ""
            commentaire = st.text_area(
                "Argumentaire libre (contexte client, éléments non capturés par le score, garanties additionnelles, etc.)",
                value=commentaire_defaut, height=140
            )
            if st.button("Enregistrer le commentaire"):
                db.update_commentaire_analyste(dossier["id"], commentaire, auth["nom"])
                st.success("Commentaire enregistré.")
                st.rerun()
        else:
            if dossier.get("commentaire_analyste"):
                st.write(dossier["commentaire_analyste"])
                st.caption(f"— {dossier.get('analyste_nom') or 'Analyste'}")
            else:
                st.caption("Aucun commentaire d'analyste pour ce dossier.")

        st.markdown("---")

        # ---- Partie DIRECTION GÉNÉRALE : décision finale ----
        st.markdown("#### Décision de la Direction Générale")
        if auth["role"] == "directeur":
            decision_defaut = dossier.get("decision_dg") or "À soumettre à la Direction Générale"
            options_decision = [
                "À soumettre à la Direction Générale",
                "Favorable",
                "Favorable sous conditions",
                "Défavorable",
                "Ajourné — informations complémentaires requises",
            ]
            idx = options_decision.index(decision_defaut) if decision_defaut in options_decision else 0
            decision = st.selectbox("Décision", options_decision, index=idx)
            observations = st.text_area("Observations complémentaires", value=dossier.get("observations_dg") or "")

            if st.button("Enregistrer la décision"):
                db.update_decision(dossier["id"], decision, observations, auth["nom"])
                st.success("Décision enregistrée.")
                st.rerun()

            if st.button("Générer le PV (PDF)"):
                dossier_maj = db.get_dossier(dossier["id"])
                buf = generer_pv(
                    dossier_maj, ind, se, sm, sh, reco,
                    decision_dg=dossier_maj.get("decision_dg") or decision,
                    observations=dossier_maj.get("observations_dg") or observations,
                    commentaire_analyste=dossier_maj.get("commentaire_analyste") or "",
                    analyste_nom=dossier_maj.get("analyste_nom") or "",
                    decideur_nom=auth["nom"],
                )
                st.download_button(
                    "Télécharger le PV",
                    data=buf,
                    file_name=f"PV_{dossier_maj['reference_dossier']}_{dossier_maj['nom_client'].replace(' ', '_')}.pdf",
                    mime="application/pdf",
                )
        else:
            if dossier.get("decision_dg"):
                st.success(f"**{dossier['decision_dg']}**")
                if dossier.get("observations_dg"):
                    st.caption(dossier["observations_dg"])
                st.caption(f"Décidée par {dossier.get('decideur_nom') or 'la Direction Générale'}")
            else:
                st.warning("En attente de la décision de la Direction Générale.")

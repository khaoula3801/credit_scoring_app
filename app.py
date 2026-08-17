import base64
import os
import datetime
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from modules import database as db
from modules.financial_analysis import analyser_dossier, controle_coherence
from modules.expert_scoring import calculer_score_expert
from modules.ml_scoring import train_models, calculer_score_ml, NOTATION_ORDER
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
BP_BLUE_DARK = "#002347"
BP_ORANGE = "#F58220"
BP_LIGHT = "#EAF0F7"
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


def inject_global_style(with_watermark: bool = True):
    watermark_css = ""
    if with_watermark and LOGO_CIRCLE_B64:
        watermark_css = f"""
        .stApp {{
            background-image: linear-gradient(rgba(255,255,255,0.93), rgba(255,255,255,0.93)),
                               url("data:image/png;base64,{LOGO_CIRCLE_B64}");
            background-repeat: no-repeat;
            background-position: center 140px;
            background-size: 460px;
            background-attachment: fixed;
        }}
        """

    st.markdown(f"""
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        html, body, [class*="css"] {{ font-family: 'Inter', sans-serif; color: #1A1A2E; }}

        .stApp {{ background-color: #FFFFFF; }}
        {watermark_css}

        h1, h2, h3, h4, h5, h6, p, label, span, li {{ color: #1A1A2E; }}

        .main-header {{
            background: linear-gradient(90deg, {BP_ORANGE} 0%, #ff9d45 100%);
            padding: 1.4rem 1.8rem; border-radius: 12px; margin-bottom: 1.4rem;
            display: flex; align-items: center; gap: 18px;
            box-shadow: 0 4px 14px rgba(245,130,32,0.25);
        }}
        .main-header img {{ height: 50px; background: white; border-radius: 50%; padding: 4px; }}
        .main-header h1 {{ color: white !important; margin: 0; font-size: 1.45rem; font-weight: 700; letter-spacing: -0.01em; }}
        .main-header p {{ color: #fff0e2 !important; margin: 2px 0 0 0; font-size: 0.88rem; }}

        .bp-topbar {{
            display: flex; justify-content: flex-end; gap: 10px; margin-bottom: 0.6rem;
        }}

        .bp-card {{
            background: #ffffff; border: 1px solid #f0d9c2; border-radius: 12px;
            padding: 1.1rem 1.3rem; margin-bottom: 1rem;
            box-shadow: 0 1px 4px rgba(245,130,32,0.08);
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }}
        .bp-card:hover {{ transform: translateY(-3px); box-shadow: 0 8px 18px rgba(245,130,32,0.18); }}
        .bp-card h4 {{ color: {BP_ORANGE} !important; margin-top: 0; }}
        .bp-section-title {{
            color: {BP_BLUE} !important; font-weight: 700; font-size: 1.05rem;
            border-left: 4px solid {BP_ORANGE}; padding-left: 10px; margin: 1.2rem 0 0.6rem 0;
        }}
        .bp-badge {{
            display: inline-block; padding: 3px 10px; border-radius: 20px;
            font-size: 0.78rem; font-weight: 600; margin-right: 6px;
        }}
        .bp-badge-ok {{ background: #E4F5E9; color: #1E8449; }}
        .bp-badge-warn {{ background: #FDEBD0; color: #B9770E; }}
        .bp-badge-crit {{ background: #FCE4E4; color: #C0392B; }}

        div[data-testid="stMetric"] {{
            background: #ffffff; border: 1px solid #f0d9c2; border-radius: 10px;
            padding: 0.7rem 0.9rem;
            transition: transform 0.15s ease, box-shadow 0.15s ease;
        }}
        div[data-testid="stMetric"]:hover {{ transform: translateY(-2px); box-shadow: 0 6px 14px rgba(245,130,32,0.15); }}
        div[data-testid="stMetricValue"] {{ color: {BP_ORANGE} !important; font-weight: 700; }}
        div[data-testid="stMetricLabel"] {{ color: #5b6b7c !important; }}

        .stButton>button {{
            background-color: {BP_ORANGE}; color: white !important; border: none; font-weight: 600;
            border-radius: 8px; padding: 0.5rem 1.1rem;
            transition: transform 0.12s ease, background-color 0.12s ease;
        }}
        .stButton>button:hover {{ background-color: #d96e12; color: white !important; transform: translateY(-2px); }}

        section[data-testid="stSidebar"] {{ background-color: #FBF3EC; border-right: 1px solid #f0d9c2; }}
        section[data-testid="stSidebar"] * {{ color: #1A1A2E !important; }}

        .bp-footer-note {{ color: #8a97a6; font-size: 0.78rem; font-style: italic; margin-top: 0.4rem; }}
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
    inject_global_style(with_watermark=False)

    st.markdown(f"""
    <style>
    .stApp {{
        background: linear-gradient(135deg, #FFFFFF 55%, #FFF3E7 100%);
    }}
    .bp-login-card {{
        background: white; border-radius: 18px; padding: 2.2rem 2.4rem;
        box-shadow: 0 12px 40px rgba(245,130,32,0.16);
        border: 1px solid #f5e2cd;
    }}
    .bp-login-logo {{ display: flex; justify-content: center; margin-bottom: 0.6rem; }}
    .bp-login-logo img {{ height: 72px; }}
    .bp-login-title {{ text-align: center; color: {BP_ORANGE}; font-weight: 700; font-size: 1.5rem; margin: 0; }}
    .bp-login-sub {{ text-align: center; color: #6b7280; font-size: 0.85rem; margin-bottom: 1.4rem; }}
    </style>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 1.1, 1])
    with col2:
        st.markdown("<br>", unsafe_allow_html=True)
        st.markdown('<div class="bp-login-card">', unsafe_allow_html=True)
        if LOGO_CIRCLE_B64:
            st.markdown(f'<div class="bp-login-logo"><img src="data:image/png;base64,{LOGO_CIRCLE_B64}"/></div>',
                        unsafe_allow_html=True)
        st.markdown('<p class="bp-login-title">Connexion sécurisée</p>', unsafe_allow_html=True)
        st.markdown('<p class="bp-login-sub">Plateforme d\'Aide à l\'Analyse et à la Décision de Crédit<br>'
                    'Banque Populaire — Centre d\'Affaires Al Istiqlal</p>', unsafe_allow_html=True)

        with st.form("form_connexion"):
            role = st.selectbox("Se connecter en tant que", ["Analyste", "Directeur Général"])
            nom = st.text_input("Nom complet")
            code = st.text_input("Code de sécurité", type="password",
                                  help="Première connexion : choisis un code, il servira de mot de passe la prochaine fois.")
            submit = st.form_submit_button("Se connecter", use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)

        if submit:
            role_key = "analyste" if role == "Analyste" else "directeur"
            ok, msg = db.authentifier(nom, role_key, code)
            if ok:
                st.session_state["auth"] = {"role": role_key, "nom": nom.strip()}
                st.rerun()
            else:
                st.error(msg)


if "auth" not in st.session_state or st.session_state["auth"] is None:
    page_connexion()
    st.stop()

auth = st.session_state["auth"]
inject_global_style(with_watermark=True)
model_bundle = get_trained_models()

# ------------------------------------------------------------- TOP BAR (fixe) ---
st.markdown("""
<style>
    .st-key-topbar {
        position: fixed; top: 0; left: 0; right: 0; z-index: 999;
        background: #FFFFFF; padding: 10px 2.5rem; border-bottom: 1px solid #f0d9c2;
        box-shadow: 0 2px 8px rgba(0,0,0,0.04);
    }
    .bp-topbar-spacer { margin-top: 58px; }
</style>
""", unsafe_allow_html=True)

with st.container(key="topbar"):
    tb_col1, tb_col2, tb_col3, tb_col4 = st.columns([6, 1, 1.3, 1.3])
    with tb_col2:
        if st.button("🏠 Accueil", use_container_width=True):
            st.session_state["nav_page"] = "Tableau de bord"
            st.rerun()
    with tb_col3:
        st.markdown(f"<div style='padding-top:8px; text-align:right; font-size:0.85rem;'>"
                    f"👤 {auth['nom']}</div>", unsafe_allow_html=True)
    with tb_col4:
        if st.button("Déconnexion", use_container_width=True):
            st.session_state["auth"] = None
            st.rerun()

st.markdown('<div class="bp-topbar-spacer"></div>', unsafe_allow_html=True)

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
st.sidebar.caption("Analyste crédit" if auth["role"] == "analyste" else "Direction Générale")
if st.sidebar.button("Se déconnecter"):
    st.session_state["auth"] = None
    st.rerun()

st.sidebar.markdown("---")
st.sidebar.title("Navigation")
if "nav_page" not in st.session_state:
    st.session_state["nav_page"] = "Tableau de bord"
options_nav = [
    "Tableau de bord",
    "Nouveau dossier",
    "Analyse financière",
    "Scoring",
    "Explicabilité",
    "Validation & Performance",
    "Comparaison bancaire",
    "Décision & PV",
    "Suivi client",
]
page = st.sidebar.radio("", options_nav, key="nav_page", label_visibility="collapsed")

# ---- Filtrage des dossiers visibles selon le rôle ----
tous_les_dossiers = db.get_all_dossiers()
if auth["role"] == "analyste":
    dossiers = [d for d in tous_les_dossiers
                if (d.get("analyste_assigne") or "").strip().lower() == auth["nom"].strip().lower()]
    st.sidebar.caption(f"👤 {len(dossiers)} dossier(s) qui te sont assignés (sur {len(tous_les_dossiers)} au total).")
else:
    dossiers = tous_les_dossiers
    st.sidebar.caption(f"🏦 Vue Direction Générale : {len(dossiers)} dossiers, tous analystes confondus.")

noms = {d["id"]: f"{d['reference_dossier']} — {d['nom_client']}" for d in dossiers}

if "dossier_id" not in st.session_state and dossiers:
    st.session_state["dossier_id"] = dossiers[-1]["id"]
if st.session_state.get("dossier_id") not in noms and dossiers:
    st.session_state["dossier_id"] = dossiers[-1]["id"]

if page not in ("Tableau de bord", "Nouveau dossier") and dossiers:
    st.sidebar.markdown("---")
    selected = st.sidebar.selectbox(
        "Dossier sélectionné",
        options=list(noms.keys()),
        format_func=lambda i: noms[i],
        index=list(noms.keys()).index(st.session_state.get("dossier_id", dossiers[0]["id"])),
    )
    st.session_state["dossier_id"] = selected

alpha = st.sidebar.slider("Pondération score hybride (Expert vs ML)", 0.0, 1.0, 0.5, 0.05,
                           help="1.0 = 100% expert, 0.0 = 100% ML")
st.sidebar.caption(f"→ {int(alpha*100)}% Expert / {int((1-alpha)*100)}% ML")

n_samples = model_bundle.get("n_samples", 0)
if model_bundle.get("status") == "ok" and n_samples < 30:
    st.sidebar.warning(f"⚠️ Échantillon d'apprentissage limité : {n_samples} dossiers. "
                        f"Les résultats du ML sont exploratoires.")


def get_current_dossier():
    did = st.session_state.get("dossier_id")
    if did is None:
        return None
    return db.get_dossier(did)


def fmt_montant(valeur, unite):
    return f"{valeur:,.0f} {unite}".replace(",", " ")


def badge(niveau, texte):
    cls = {"ok": "bp-badge-ok", "attention": "bp-badge-warn", "critique": "bp-badge-crit"}.get(niveau, "bp-badge-ok")
    return f'<span class="bp-badge {cls}">{texte}</span>'


# ============================================================= DASHBOARD ===
if page == "Tableau de bord":
    st.markdown('<div class="bp-section-title">Vue d\'ensemble</div>', unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Dossiers en base", len(dossiers))
    risques = []
    for d in dossiers:
        ind = analyser_dossier(d)
        se = calculer_score_expert(d, ind)
        risques.append(se["score"])
    c2.metric("Score expert moyen", f"{sum(risques)/len(risques):.1f}/100" if risques else "-")
    c3.metric("Modèle ML", "Entraîné" if model_bundle.get("status") == "ok" else "Données insuffisantes")
    metrics_rf = model_bundle.get("metrics", {}).get("rf")
    if metrics_rf:
        c4.metric("Exactitude LOOCV (RF)", f"{metrics_rf['accuracy']*100:.0f}%")
    else:
        c4.metric("Exactitude LOOCV (RF)", "N/A")

    st.markdown("<br>", unsafe_allow_html=True)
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

    st.markdown('<div class="bp-section-title">Liste des dossiers</div>', unsafe_allow_html=True)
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
    st.markdown('<div class="bp-section-title">Saisie d\'un nouveau dossier de crédit</div>', unsafe_allow_html=True)

    if auth["role"] == "directeur":
        analystes_connus = db.get_analystes_connus()
        st.info(f"En tant que Direction Générale, assigne ce dossier à un analyste.")
        colA, colB = st.columns(2)
        analyste_choix = colA.selectbox("Analyste responsable (existant)", ["— Nouveau nom —"] + analystes_connus)
        analyste_libre = colB.text_input("Ou saisir un nouveau nom d'analyste") if analyste_choix == "— Nouveau nom —" else ""
        analyste_assigne_form = analyste_libre.strip() if analyste_choix == "— Nouveau nom —" else analyste_choix
    else:
        analyste_assigne_form = auth["nom"]
        st.caption(f"Ce dossier te sera automatiquement assigné : **{auth['nom']}**")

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
        elif not analyste_assigne_form:
            st.error("Merci de choisir ou saisir un analyste responsable.")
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
                "analyste_assigne": analyste_assigne_form, "cree_par": auth["nom"],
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
        st.markdown(f'<div class="bp-section-title">Analyse financière — {dossier["nom_client"]} '
                    f'({dossier["reference_dossier"]})</div>', unsafe_allow_html=True)
        ind = analyser_dossier(dossier)

        # ---- Contrôle de cohérence (pré-analyse) ----
        st.markdown("#### Contrôle de cohérence")
        alertes_controle = controle_coherence(dossier, ind)
        badges_html = "".join(badge(a["niveau"], a["message"]) if False else "" for a in [])
        for a in alertes_controle:
            if a["niveau"] == "critique":
                st.error(a["message"])
            elif a["niveau"] == "attention":
                st.warning(a["message"])
            else:
                st.success(a["message"])

        st.markdown("<br>", unsafe_allow_html=True)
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

        st.markdown("#### Synthèse sur 3 exercices")
        tendance_ca = "↗ Hausse" if ind["croissance_ca_moyenne"] > 0.02 else ("↘ Baisse" if ind["croissance_ca_moyenne"] < -0.02 else "→ Stable")
        tendance_rn = "↗ Hausse" if ind["evolution_resultat_net"] > 0.02 else ("↘ Baisse" if ind["evolution_resultat_net"] < -0.02 else "→ Stable")
        tab_df = pd.DataFrame([
            {"Indicateur": "Chiffre d'affaires", "N-2": ind["serie_ca"]["N-2"], "N-1": ind["serie_ca"]["N-1"], "N": ind["serie_ca"]["N"], "Tendance": tendance_ca},
            {"Indicateur": "Résultat net", "N-2": "-", "N-1": ind["serie_resultat"]["N-1"], "N": ind["serie_resultat"]["N"], "Tendance": tendance_rn},
        ])
        st.dataframe(tab_df, use_container_width=True, hide_index=True)
        st.caption("Endettement et liquidité sont saisis en valeur courante (non disponibles sur 3 exercices dans ce dossier).")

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
        st.markdown(f'<div class="bp-section-title">Scoring — {dossier["nom_client"]} '
                    f'({dossier["reference_dossier"]})</div>', unsafe_allow_html=True)
        ind = analyser_dossier(dossier)
        se = calculer_score_expert(dossier, ind)
        sm = calculer_score_ml(dossier, ind, model_bundle)
        sh = calculer_score_hybride(se["score"], sm.get("score"), alpha)

        c1, c2, c3 = st.columns(3)
        c1.metric("Score Expert", f"{se['score']}/100", se["classe_risque"])
        ml_label = f"{sm['score']}/100" if sm.get("score") is not None else "N/A"
        c2.metric("Score ML", ml_label, sm.get("classe_risque"))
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

        if model_bundle.get("status") == "ok" and sm.get("score") is not None:
            st.markdown("#### Détail du score ML")
            st.caption(
                "Le modèle prédit une probabilité pour chaque notation (A à E). "
                "Score_ML = Σ P(classe) × Valeur(classe), avec A=100, B=80, C=60, D=40, E=20."
            )

            if sm.get("divergence_modeles"):
                st.warning(
                    f"⚠️ Divergence entre les modèles : Régression Logistique estime **{sm['notation_logreg']}**, "
                    f"Random Forest estime **{sm['notation_rf']}**. Le résultat ML doit être interprété avec prudence."
                )

            c1, c2, c3 = st.columns(3)
            c1.metric("Notation ML — Régression Logistique", sm["notation_logreg"])
            c2.metric("Notation ML — Random Forest", sm["notation_rf"])
            c3.metric("Notation ML — Synthèse", sm["notation_estimee"])

            proba_df = pd.DataFrame([
                {"Notation": c, "Régression Logistique": sm["proba_logreg"][c],
                 "Random Forest": sm["proba_rf"][c], "Synthèse": sm["proba_synthese"][c]}
                for c in NOTATION_ORDER
            ])
            fig_p = px.bar(proba_df.melt(id_vars="Notation", var_name="Modèle", value_name="Probabilité"),
                           x="Notation", y="Probabilité", color="Modèle", barmode="group",
                           color_discrete_sequence=[BP_BLUE, BP_ORANGE, "#7FA9D6"])
            st.plotly_chart(fig_p, use_container_width=True)
        else:
            st.warning("Le modèle ML nécessite au moins quelques dossiers avec notation bancaire renseignée "
                       "(au moins 2 classes différentes représentées).")

        st.markdown("#### Score hybride")
        st.info(f"Score hybride = {alpha:.2f} × Score Expert + {1-alpha:.2f} × Score ML → **{sh['score']}/100** "
                f"({sh['note_pondération']})")
        st.caption(f"Notation équivalente estimée (à partir du score hybride) : **{score_to_notation(sh['score'])}**")


# ============================================================= EXPLICABILITE ===
elif page == "Explicabilité":
    dossier = get_current_dossier()
    if dossier is None:
        st.info("Aucun dossier disponible.")
    elif model_bundle.get("status") != "ok":
        st.warning("Le modèle ML n'est pas encore entraîné : ajoute des dossiers avec une notation bancaire renseignée.")
    else:
        st.markdown(f'<div class="bp-section-title">Explicabilité — {dossier["nom_client"]} '
                    f'({dossier["reference_dossier"]})</div>', unsafe_allow_html=True)
        ind = analyser_dossier(dossier)

        st.markdown("#### 1. Importance globale (Random Forest)")
        st.caption("Ce que le modèle utilise le plus, EN MOYENNE, sur l'ensemble des dossiers. "
                   "Cela ne dit rien sur ce dossier en particulier.")
        imp = importance_globale(model_bundle)
        imp_df = pd.DataFrame([
            {"Variable": LABELS_LISIBLES.get(k, k), "Importance": v} for k, v in imp.items()
        ])
        fig = px.bar(imp_df, x="Importance", y="Variable", orientation="h",
                     color="Importance", color_continuous_scale=[BP_ORANGE, BP_BLUE])
        fig.update_layout(yaxis=dict(autorange="reversed"))
        st.plotly_chart(fig, use_container_width=True)

        st.markdown("#### 2. Contribution locale — pourquoi CE dossier ?")
        result = contribution_locale(dossier, ind, model_bundle)
        if result["disponible"]:
            st.caption(f"Méthode : {result['methode']}. Contribution exprimée en points de Score ML (/100).")
            for c in result["contributions"]:
                label = LABELS_LISIBLES.get(c["variable"], c["variable"])
                signe = "+" if c["contribution_points"] >= 0 else ""
                marqueur = "🟢" if c["impact"] == "favorable" else "🔴"
                st.write(f"{marqueur} **{label}** (valeur = {c['valeur_dossier']}) "
                         f"→ **{signe}{c['contribution_points']} pts** ({c['impact']})")
        else:
            st.info("L'explication locale par SHAP n'est pas disponible dans cet environnement "
                    "(dépendance `shap` non installée). Seule l'importance globale ci-dessus est affichée : "
                    "elle ne doit pas être interprétée comme une explication de ce dossier précis.")


# ==================================================== VALIDATION & PERFORMANCE ===
elif page == "Validation & Performance":
    st.markdown('<div class="bp-section-title">Validation & Performance des modèles</div>', unsafe_allow_html=True)

    st.warning(f"⚠️ Échantillon limité : **{model_bundle.get('n_samples', 0)} dossiers** avec notation bancaire "
               f"renseignée. Les métriques ci-dessous sont exploratoires et sensibles à quelques dossiers.")

    if model_bundle.get("status") != "ok":
        st.info("Pas assez de dossiers annotés (notation bancaire) pour entraîner et valider les modèles.")
    else:
        metrics = model_bundle.get("metrics", {})
        if not metrics:
            st.info("La validation croisée (LOOCV) n'a pas pu être calculée sur cet échantillon.")
        else:
            st.markdown("#### Comparaison des modèles (validation Leave-One-Out)")
            comp_df = pd.DataFrame([
                {"Modèle": "Régression Logistique",
                 "Exactitude (Accuracy)": metrics["logreg"]["accuracy"],
                 "F1 macro": metrics["logreg"]["f1_macro"],
                 "Balanced Accuracy": metrics["logreg"]["balanced_accuracy"]},
                {"Modèle": "Random Forest",
                 "Exactitude (Accuracy)": metrics["rf"]["accuracy"],
                 "F1 macro": metrics["rf"]["f1_macro"],
                 "Balanced Accuracy": metrics["rf"]["balanced_accuracy"]},
            ])
            st.dataframe(
                comp_df.style.format({"Exactitude (Accuracy)": "{:.0%}", "F1 macro": "{:.0%}", "Balanced Accuracy": "{:.0%}"}),
                use_container_width=True, hide_index=True
            )

            st.markdown("#### Matrices de confusion (LOOCV)")
            classes = model_bundle["classes_presentes"]
            col1, col2 = st.columns(2)
            for col, nom_modele, key in [(col1, "Régression Logistique", "logreg"), (col2, "Random Forest", "rf")]:
                with col:
                    st.markdown(f"**{nom_modele}**")
                    cm = metrics[key]["confusion_matrix"]
                    cm_df = pd.DataFrame(cm, index=[f"Réel {c}" for c in classes], columns=[f"Prédit {c}" for c in classes])
                    fig_cm = px.imshow(cm_df, text_auto=True, color_continuous_scale="Blues", aspect="auto")
                    fig_cm.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10))
                    st.plotly_chart(fig_cm, use_container_width=True)

        st.caption("Notation ML prédite directement sur les classes A–E observées (classification multiclasse), "
                   "pas une simple probabilité binaire de risque.")


# ============================================================ COMPARAISON ===
elif page == "Comparaison bancaire":
    st.markdown('<div class="bp-section-title">Comparaison Banque vs Expert vs ML vs Hybride</div>', unsafe_allow_html=True)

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
            "ML": sm.get("notation_estimee") or "-",
            "Hybride": score_to_notation(sh["score"]),
            "Score Hybride": sh["score"],
        })

    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)

    df_valid = df[df["Banque"] != "-"]
    if not df_valid.empty:
        taux_concordance_expert = (df_valid["Banque"] == df_valid["Expert"]).mean() * 100
        taux_concordance_ml = (df_valid["Banque"] == df_valid["ML"]).mean() * 100
        taux_concordance_hybride = (df_valid["Banque"] == df_valid["Hybride"]).mean() * 100
        c1, c2, c3 = st.columns(3)
        c1.metric("Concordance Expert vs Banque", f"{taux_concordance_expert:.0f}%")
        c2.metric("Concordance ML vs Banque", f"{taux_concordance_ml:.0f}%")
        c3.metric("Concordance Hybride vs Banque", f"{taux_concordance_hybride:.0f}%")
        st.caption("Un faible taux de concordance est un résultat scientifique en soi : il montre les limites "
                   "de la reconstruction experte / statistique face au système bancaire réel, à discuter dans le rapport.")


# ================================================================ DECISION ===
elif page == "Décision & PV":
    dossier = get_current_dossier()
    if dossier is None:
        st.info("Aucun dossier disponible.")
    else:
        st.markdown(f'<div class="bp-section-title">Décision & PV — {dossier["nom_client"]} '
                    f'({dossier["reference_dossier"]})</div>', unsafe_allow_html=True)
        ind = analyser_dossier(dossier)
        se = calculer_score_expert(dossier, ind)
        sm = calculer_score_ml(dossier, ind, model_bundle)
        sh = calculer_score_hybride(se["score"], sm.get("score"), alpha)
        reco = recommandation_texte(sh, ind)
        unite = dossier["unite_montant"] or "MDH"

        # ---- Fiche synthétique ----
        st.markdown(f"""
        <div class="bp-card">
            <h4>Fiche synthétique du dossier</h4>
            <b>Référence :</b> {dossier['reference_dossier']} &nbsp;|&nbsp;
            <b>Client :</b> {dossier['nom_client']} &nbsp;|&nbsp;
            <b>Type :</b> {dossier['type_credit']}<br>
            <b>Montant :</b> {fmt_montant(dossier['montant_demande'], unite)} &nbsp;|&nbsp;
            <b>Durée :</b> {dossier['duree_mois']} mois<br><br>
            <b>Score Expert :</b> {se['score']}/100 &nbsp;|&nbsp;
            <b>Score ML :</b> {sm.get('score') or 'N/A'}/100 &nbsp;|&nbsp;
            <b>Score Hybride :</b> {sh['score']}/100<br>
            <b>Notation estimée (hybride) :</b> {score_to_notation(sh['score'])} &nbsp;|&nbsp;
            <b>Niveau de risque :</b> {sh['classe_risque']}
        </div>
        """, unsafe_allow_html=True)

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Facteurs favorables**")
            for p in (ind.get("points_forts") or ["Aucun élément particulier"]):
                st.success(p)
        with col2:
            st.markdown("**Points de vigilance**")
            for a in (ind.get("alertes") or ["Aucune alerte particulière"]):
                st.warning(a)

        st.markdown("#### Recommandation analytique (système)")
        st.info(reco)
        st.caption("Cette recommandation est générée automatiquement et ne se substitue ni à l'analyste ni à la Direction Générale.")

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
            observations = st.text_area("Observations / conditions complémentaires", value=dossier.get("observations_dg") or "")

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

        st.markdown("---")

        # ---- Communication avec le client ----
        st.markdown('<div class="bp-section-title">Communication avec le client</div>', unsafe_allow_html=True)
        st.caption("Journal des messages liés à ce dossier (document manquant, demande de rectification, "
                   "notification de décision). Ce journal reste interne à l'application — il ne s'agit pas "
                   "d'un envoi réel de SMS/email, mais d'une trace exploitable dans le PV et le suivi du dossier.")

        with st.form("form_message_client", clear_on_submit=True):
            c1, c2 = st.columns([1, 3])
            type_message = c1.selectbox("Type de message", db.TYPES_MESSAGE)
            contenu = c2.text_area("Message au client", height=90,
                                    placeholder="Ex : Merci de nous transmettre votre dernier bilan certifié pour compléter le dossier.")
            envoyer = st.form_submit_button("Envoyer au client")

        if envoyer:
            if not contenu.strip():
                st.error("Le message ne peut pas être vide.")
            else:
                db.insert_message(dossier["id"], auth["nom"], auth["role"], type_message, contenu.strip())
                st.success("Message enregistré et adressé au client.")
                st.rerun()

        messages = db.get_messages(dossier["id"])
        if messages:
            for m in messages:
                icone = "👤" if m["role_auteur"] == "analyste" else "🏦"
                st.markdown(f"""
                <div class="bp-card">
                    <b>{icone} {m['type_message']}</b> — {m['auteur']} · <span class="bp-footer-note">{m['date_envoi']}</span><br>
                    {m['contenu']}
                </div>
                """, unsafe_allow_html=True)
        else:
            st.caption("Aucun message envoyé pour ce dossier pour le moment.")


# =================================================================== SUIVI CLIENT ===
elif page == "Suivi client":
    dossier = get_current_dossier()
    if dossier is None:
        st.info("Aucun dossier disponible.")
    else:
        st.markdown(f'<div class="bp-section-title">Suivi client — {dossier["nom_client"]} '
                    f'({dossier["reference_dossier"]})</div>', unsafe_allow_html=True)
        unite = dossier["unite_montant"] or "MDH"

        # ---- Documents joints ----
        st.markdown("#### Documents du dossier")
        st.caption("Stockage local à l'application. Sur un déploiement cloud gratuit, ces fichiers "
                   "peuvent être effacés au redémarrage du serveur — pour un usage en production, "
                   "prévoir un stockage externe (S3, Google Drive, etc.).")

        with st.form("form_document", clear_on_submit=True):
            c1, c2 = st.columns([1, 2])
            type_doc = c1.selectbox("Type de document", db.TYPES_DOCUMENT)
            fichier = c2.file_uploader("Fichier", type=["pdf", "jpg", "jpeg", "png", "xlsx", "docx"])
            envoyer_doc = st.form_submit_button("Ajouter le document")

        if envoyer_doc:
            if fichier is None:
                st.error("Choisis un fichier avant d'envoyer.")
            else:
                dossier_docs = os.path.join(db.DOCS_DIR, str(dossier["id"]))
                os.makedirs(dossier_docs, exist_ok=True)
                chemin_complet = os.path.join(dossier_docs, fichier.name)
                with open(chemin_complet, "wb") as f:
                    f.write(fichier.getbuffer())
                chemin_relatif = os.path.relpath(chemin_complet, os.path.dirname(db.DOCS_DIR))
                db.insert_document(dossier["id"], fichier.name, chemin_relatif, type_doc, auth["nom"])
                st.success(f"Document « {fichier.name} » ajouté.")
                st.rerun()

        documents = db.get_documents(dossier["id"])
        if documents:
            for doc in documents:
                st.markdown(f"""
                <div class="bp-card">
                    📎 <b>{doc['nom_fichier']}</b> — {doc['type_document']}<br>
                    <span class="bp-footer-note">Ajouté par {doc['uploaded_by']} le {doc['date_upload']}</span>
                </div>
                """, unsafe_allow_html=True)
                chemin_abs = os.path.join(os.path.dirname(db.DOCS_DIR), doc["chemin_relatif"])
                if os.path.exists(chemin_abs):
                    with open(chemin_abs, "rb") as f:
                        st.download_button(f"Télécharger {doc['nom_fichier']}", data=f.read(),
                                           file_name=doc["nom_fichier"], key=f"dl_{doc['id']}")
        else:
            st.caption("Aucun document joint pour ce dossier.")

        st.markdown("---")

        # ---- Échéancier de remboursement ----
        st.markdown("#### Échéancier de remboursement")

        if not db.echeancier_existe(dossier["id"]):
            st.info("Aucun échéancier généré pour ce dossier.")
            if st.button("Générer l'échéancier (mensualités égales)"):
                db.generer_echeancier(dossier["id"], dossier["montant_demande"], dossier["duree_mois"])
                st.success("Échéancier généré.")
                st.rerun()
        else:
            echeances = db.get_echeancier(dossier["id"])
            n_total = len(echeances)
            n_payees = sum(1 for e in echeances if e["statut"] == "Payée")
            n_impayees = sum(1 for e in echeances if e["statut"] == "Impayée")
            montant_paye = sum(e["montant"] for e in echeances if e["statut"] == "Payée")

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Échéances payées", f"{n_payees}/{n_total}")
            c2.metric("Impayées", n_impayees)
            c3.metric("Montant remboursé", fmt_montant(montant_paye, unite))
            c4.metric("Restant dû", fmt_montant(dossier["montant_demande"] - montant_paye, unite))

            fig_prog = go.Figure(go.Bar(
                x=["Payées", "À venir", "Impayées"],
                y=[n_payees, n_total - n_payees - n_impayees, n_impayees],
                marker_color=["#1E8449", BP_ORANGE, "#C0392B"]
            ))
            fig_prog.update_layout(height=280, title="Répartition des échéances")
            st.plotly_chart(fig_prog, use_container_width=True)

            st.markdown("**Détail des échéances**")
            aujourd_hui = datetime.date.today().isoformat()
            prochaines = [e for e in echeances if e["statut"] == "À venir"]
            passees = [e for e in echeances if e["statut"] != "À venir" or e["date_echeance"] < aujourd_hui]

            for e in (prochaines[:6] + [x for x in passees if x not in prochaines[:6]])[:12]:
                col1, col2, col3, col4 = st.columns([1, 1.4, 1.2, 1.6])
                col1.write(f"N° {e['numero']}")
                col2.write(e["date_echeance"])
                col3.write(fmt_montant(e["montant"], unite))
                nouveau_statut = col4.selectbox(
                    "Statut", db.STATUTS_ECHEANCE,
                    index=db.STATUTS_ECHEANCE.index(e["statut"]),
                    key=f"ech_{e['id']}", label_visibility="collapsed"
                )
                if nouveau_statut != e["statut"]:
                    date_paiement = datetime.date.today().isoformat() if nouveau_statut == "Payée" else None
                    db.update_echeance_statut(e["id"], nouveau_statut, date_paiement)
                    st.rerun()
            st.caption(f"{n_total} échéances au total — affichage limité aux plus pertinentes (à venir + en retard).")

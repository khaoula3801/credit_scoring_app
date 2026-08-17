"""
Gestion de la base SQLite des dossiers de crédit.
Crée automatiquement la base + des dossiers de démonstration si elle n'existe pas.
"""
import sqlite3
import os
import random
import string
import datetime
import hashlib

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "dossiers.db")
DB_PATH = os.path.abspath(DB_PATH)

DOCS_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "documents")
DOCS_DIR = os.path.abspath(DOCS_DIR)

SECTEURS = ["BTP / Promotion immobilière", "Commerce", "Industrie", "Services", "Agroalimentaire", "Transport"]
TYPES_CREDIT = ["Court Terme", "Promotion Immobilière", "Moyen/Long Terme"]
NOTATIONS = ["A", "B", "C", "D", "E"]
UNITES_MONTANT = ["KDH", "MDH"]
TYPES_DOCUMENT = ["Bilan", "Compte de résultat", "Pièce d'identité", "Garantie", "Autre"]
STATUTS_ECHEANCE = ["À venir", "Payée", "Impayée"]

PREFIX_TYPE = {"Court Terme": "CT", "Promotion Immobilière": "PI", "Moyen/Long Terme": "MLT"}


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    return conn


def generer_reference(type_credit: str) -> str:
    prefix = PREFIX_TYPE.get(type_credit, "DOS")
    annee = datetime.datetime.now().year
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=4))
    return f"{prefix}-{annee}-{suffix}"


def init_db(force_reset: bool = False):
    conn = get_connection()
    cur = conn.cursor()

    if force_reset:
        cur.execute("DROP TABLE IF EXISTS dossiers")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS dossiers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reference_dossier TEXT,
            nom_client TEXT,
            type_credit TEXT,
            secteur TEXT,
            montant_demande REAL,
            unite_montant TEXT DEFAULT 'MDH',
            duree_mois INTEGER,
            ca_n2 REAL,
            ca_n1 REAL,
            ca_n REAL,
            resultat_net_n REAL,
            resultat_net_n1 REAL,
            endettement REAL,
            liquidite REAL,
            anciennete_relation INTEGER,
            qualite_garanties REAL,
            incidents INTEGER,
            engagements_autres_banques REAL,
            notation_bancaire TEXT,
            commentaire_analyste TEXT,
            analyste_nom TEXT,
            analyste_assigne TEXT,
            decision_dg TEXT,
            observations_dg TEXT,
            decideur_nom TEXT,
            cree_par TEXT,
            date_creation TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dossier_id INTEGER,
            auteur TEXT,
            role_auteur TEXT,
            type_message TEXT,
            contenu TEXT,
            date_envoi TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(dossier_id) REFERENCES dossiers(id)
        )
    """)
    conn.commit()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS utilisateurs (
            nom TEXT PRIMARY KEY,
            role TEXT,
            code_hash TEXT,
            date_creation TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dossier_id INTEGER,
            nom_fichier TEXT,
            chemin_relatif TEXT,
            type_document TEXT,
            uploaded_by TEXT,
            date_upload TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(dossier_id) REFERENCES dossiers(id)
        )
    """)
    conn.commit()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS echeances (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dossier_id INTEGER,
            numero INTEGER,
            date_echeance TEXT,
            montant REAL,
            statut TEXT DEFAULT 'À venir',
            date_paiement TEXT,
            FOREIGN KEY(dossier_id) REFERENCES dossiers(id)
        )
    """)
    conn.commit()

    # migration douce si une base existait déjà avec l'ancien schéma
    cur.execute("PRAGMA table_info(dossiers)")
    colonnes = {row[1] for row in cur.fetchall()}
    migrations = {
        "reference_dossier": "TEXT",
        "unite_montant": "TEXT DEFAULT 'MDH'",
        "commentaire_analyste": "TEXT",
        "analyste_nom": "TEXT",
        "analyste_assigne": "TEXT",
        "decision_dg": "TEXT",
        "observations_dg": "TEXT",
        "decideur_nom": "TEXT",
        "cree_par": "TEXT",
    }
    for col, coltype in migrations.items():
        if col not in colonnes:
            cur.execute(f"ALTER TABLE dossiers ADD COLUMN {col} {coltype}")
    conn.commit()

    # génère une référence pour les lignes qui n'en ont pas (anciennes données)
    cur.execute("SELECT id, type_credit FROM dossiers WHERE reference_dossier IS NULL OR reference_dossier = ''")
    for row_id, type_credit in cur.fetchall():
        cur.execute("UPDATE dossiers SET reference_dossier = ? WHERE id = ?",
                    (generer_reference(type_credit or "DOS"), row_id))
    conn.commit()

    cur.execute("SELECT COUNT(*) FROM dossiers")
    count = cur.fetchone()[0]
    if count == 0:
        _seed_demo_data(conn)
    conn.close()


DEMO_ANALYSTES = ["Analyste Démo 1", "Analyste Démo 2", "Analyste Démo 3"]


def _seed_demo_data(conn, n=24):
    random.seed(11)
    rows = []
    for i in range(n):
        secteur = random.choice(SECTEURS)
        type_credit = random.choice(TYPES_CREDIT)
        unite = random.choice(UNITES_MONTANT)
        analyste_assigne = DEMO_ANALYSTES[i % len(DEMO_ANALYSTES)]
        # Toutes les valeurs monétaires du dossier partagent la même unité et donc la même échelle.
        echelle = 1000 if unite == "KDH" else 1

        ca_n2 = round(random.uniform(2, 30) * echelle, 2)
        croissance1 = random.uniform(-0.35, 0.35)
        croissance2 = random.uniform(-0.35, 0.35)
        ca_n1 = round(ca_n2 * (1 + croissance1), 2)
        ca_n = round(ca_n1 * (1 + croissance2), 2)
        resultat_net_n1 = round(ca_n1 * random.uniform(-0.15, 0.15), 2)
        resultat_net_n = round(ca_n * random.uniform(-0.15, 0.15), 2)
        endettement = round(random.uniform(0.15, 1.0), 2)
        liquidite = round(random.uniform(0.3, 2.3), 2)
        anciennete = random.randint(1, 20)
        garanties = round(random.uniform(0.05, 1.0), 2)
        incidents = random.choice([0, 0, 1, 1, 2, 3, 4])
        engagements = round(random.uniform(0, 20) * echelle, 2)
        montant = round(random.uniform(0.5, 20) * echelle, 0)
        duree = random.choice([12, 24, 36, 60, 84, 120])

        # notation "banque" simulée à partir d'une combinaison plausible (référence de comparaison)
        risk_raw = (
            0.30 * endettement
            - 0.25 * (resultat_net_n / max(ca_n, 0.1))
            - 0.15 * min(liquidite / 2, 1)
            + 0.15 * (incidents / 4)
            - 0.10 * min(anciennete / 20, 1)
            - 0.10 * garanties
            + 0.15 * min(engagements / 20, 1)
        )
        risk_raw += random.uniform(-0.04, 0.04)
        if risk_raw < 0.08:
            notation = "A"
        elif risk_raw < 0.20:
            notation = "B"
        elif risk_raw < 0.32:
            notation = "C"
        elif risk_raw < 0.44:
            notation = "D"
        else:
            notation = "E"

        reference = generer_reference(type_credit)

        rows.append((
            reference, f"Client Démo {i+1:02d}", type_credit, secteur, montant, unite, duree,
            ca_n2, ca_n1, ca_n, resultat_net_n, resultat_net_n1,
            endettement, liquidite, anciennete, garanties, incidents,
            engagements, notation, analyste_assigne
        ))

    conn.executemany("""
        INSERT INTO dossiers (
            reference_dossier, nom_client, type_credit, secteur, montant_demande, unite_montant, duree_mois,
            ca_n2, ca_n1, ca_n, resultat_net_n, resultat_net_n1,
            endettement, liquidite, anciennete_relation, qualite_garanties,
            incidents, engagements_autres_banques, notation_bancaire, analyste_assigne
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    """, rows)
    conn.commit()


def get_all_dossiers():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM dossiers ORDER BY id")
    cols = [d[0] for d in cur.description]
    data = [dict(zip(cols, row)) for row in cur.fetchall()]
    conn.close()
    return data


def get_dossier(dossier_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM dossiers WHERE id = ?", (dossier_id,))
    cols = [d[0] for d in cur.description]
    row = cur.fetchone()
    conn.close()
    if row is None:
        return None
    return dict(zip(cols, row))


def insert_dossier(dossier: dict):
    conn = get_connection()
    cur = conn.cursor()
    fields = [
        "reference_dossier", "nom_client", "type_credit", "secteur",
        "montant_demande", "unite_montant", "duree_mois",
        "ca_n2", "ca_n1", "ca_n", "resultat_net_n", "resultat_net_n1",
        "endettement", "liquidite", "anciennete_relation", "qualite_garanties",
        "incidents", "engagements_autres_banques", "notation_bancaire",
        "analyste_assigne", "cree_par"
    ]
    if not dossier.get("reference_dossier"):
        dossier["reference_dossier"] = generer_reference(dossier.get("type_credit", "DOS"))

    values = [dossier.get(f) for f in fields]
    placeholders = ",".join(["?"] * len(fields))
    cur.execute(f"INSERT INTO dossiers ({','.join(fields)}) VALUES ({placeholders})", values)
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_analystes_connus():
    """Liste des noms d'analystes déjà rencontrés (auteurs de dossiers ou de commentaires)."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT DISTINCT analyste_assigne FROM dossiers
        WHERE analyste_assigne IS NOT NULL AND analyste_assigne != ''
        ORDER BY analyste_assigne
    """)
    noms = [row[0] for row in cur.fetchall()]
    conn.close()
    return noms


def update_commentaire_analyste(dossier_id, commentaire, analyste_nom):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE dossiers SET commentaire_analyste = ?, analyste_nom = ? WHERE id = ?",
        (commentaire, analyste_nom, dossier_id)
    )
    conn.commit()
    conn.close()


def update_decision(dossier_id, decision, observations, decideur_nom):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE dossiers SET decision_dg = ?, observations_dg = ?, decideur_nom = ? WHERE id = ?",
        (decision, observations, decideur_nom, dossier_id)
    )
    conn.commit()
    conn.close()


# ------------------------------------------------------------- MESSAGES ---
TYPES_MESSAGE = ["Document manquant", "Demande de rectification", "Notification de décision", "Autre"]


def insert_message(dossier_id, auteur, role_auteur, type_message, contenu):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO messages (dossier_id, auteur, role_auteur, type_message, contenu) VALUES (?,?,?,?,?)",
        (dossier_id, auteur, role_auteur, type_message, contenu)
    )
    conn.commit()
    conn.close()


def get_messages(dossier_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM messages WHERE dossier_id = ? ORDER BY date_envoi DESC", (dossier_id,))
    cols = [d[0] for d in cur.description]
    data = [dict(zip(cols, row)) for row in cur.fetchall()]
    conn.close()
    return data


# ---------------------------------------------------------- AUTHENTIFICATION ---
def _hash_code(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


def authentifier(nom: str, role: str, code: str):
    """
    Retourne (succes: bool, message: str).
    Si le nom n'existe pas encore, crée le compte avec ce code (premier login = inscription).
    Si le nom existe, vérifie le code et le rôle.
    """
    nom_clean = nom.strip()
    if not nom_clean or not code.strip():
        return False, "Nom et code obligatoires."

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT nom, role, code_hash FROM utilisateurs WHERE LOWER(nom) = LOWER(?)", (nom_clean,))
    row = cur.fetchone()

    if row is None:
        # Nouveau compte : on l'enregistre avec le code fourni
        cur.execute(
            "INSERT INTO utilisateurs (nom, role, code_hash) VALUES (?,?,?)",
            (nom_clean, role, _hash_code(code))
        )
        conn.commit()
        conn.close()
        return True, "Compte créé."

    _, role_existant, hash_existant = row
    conn.close()

    if role_existant != role:
        return False, f"Ce nom est déjà enregistré en tant que {role_existant}. Choisis le bon rôle."
    if hash_existant != _hash_code(code):
        return False, "Code incorrect."
    return True, "Connecté."


# -------------------------------------------------------------- DOCUMENTS ---
def insert_document(dossier_id, nom_fichier, chemin_relatif, type_document, uploaded_by):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO documents (dossier_id, nom_fichier, chemin_relatif, type_document, uploaded_by) VALUES (?,?,?,?,?)",
        (dossier_id, nom_fichier, chemin_relatif, type_document, uploaded_by)
    )
    conn.commit()
    conn.close()


def get_documents(dossier_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM documents WHERE dossier_id = ? ORDER BY date_upload DESC", (dossier_id,))
    cols = [d[0] for d in cur.description]
    data = [dict(zip(cols, row)) for row in cur.fetchall()]
    conn.close()
    return data


# ------------------------------------------------------------- ÉCHÉANCIER ---
def echeancier_existe(dossier_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM echeances WHERE dossier_id = ?", (dossier_id,))
    count = cur.fetchone()[0]
    conn.close()
    return count > 0


def generer_echeancier(dossier_id, montant_total, duree_mois, date_debut=None):
    if echeancier_existe(dossier_id):
        return False
    date_debut = date_debut or datetime.date.today()
    duree_mois = max(int(duree_mois), 1)
    montant_par_echeance = round(montant_total / duree_mois, 2)

    conn = get_connection()
    cur = conn.cursor()
    for i in range(1, duree_mois + 1):
        mois_total = date_debut.month - 1 + i
        annee = date_debut.year + mois_total // 12
        mois = mois_total % 12 + 1
        jour = min(date_debut.day, 28)
        date_echeance = datetime.date(annee, mois, jour).isoformat()
        cur.execute(
            "INSERT INTO echeances (dossier_id, numero, date_echeance, montant, statut) VALUES (?,?,?,?,?)",
            (dossier_id, i, date_echeance, montant_par_echeance, "À venir")
        )
    conn.commit()
    conn.close()
    return True


def get_echeancier(dossier_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM echeances WHERE dossier_id = ? ORDER BY numero", (dossier_id,))
    cols = [d[0] for d in cur.description]
    data = [dict(zip(cols, row)) for row in cur.fetchall()]
    conn.close()
    return data


def update_echeance_statut(echeance_id, statut, date_paiement=None):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE echeances SET statut = ?, date_paiement = ? WHERE id = ?",
        (statut, date_paiement, echeance_id)
    )
    conn.commit()
    conn.close()

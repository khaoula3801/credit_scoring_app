"""
Gestion de la base SQLite des dossiers de crédit.
Crée automatiquement la base + des dossiers de démonstration si elle n'existe pas.
Ajouts : table `messages` pour la messagerie in-app et fonctions d'accès.
"""
import sqlite3
import os
import random
import string
import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "dossiers.db")
DB_PATH = os.path.abspath(DB_PATH)

SECTEURS = ["BTP / Promotion immobilière", "Commerce", "Industrie", "Services", "Agroalimentaire", "Transport"]
TYPES_CREDIT = ["Court Terme", "Promotion Immobilière", "Moyen/Long Terme"]
NOTATIONS = ["A", "B", "C", "D", "E"]
UNITES_MONTANT = ["KDH", "MDH"]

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
            decision_dg TEXT,
            observations_dg TEXT,
            decideur_nom TEXT,
            date_creation TEXT DEFAULT CURRENT_TIMESTAMP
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
        "decision_dg": "TEXT",
        "observations_dg": "TEXT",
        "decideur_nom": "TEXT",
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

    # Table messages (messagerie in-app) : migration sûre
    cur.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dossier_id INTEGER NOT NULL,
            sender_role TEXT,
            sender_name TEXT,
            recipient_role TEXT,
            recipient_name TEXT,
            body TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            lu INTEGER DEFAULT 0,
            delivered INTEGER DEFAULT 0
        )
    """)
    conn.commit()

    cur.execute("SELECT COUNT(*) FROM dossiers")
    count = cur.fetchone()[0]
    if count == 0:
        _seed_demo_data(conn)
    conn.close()


def _seed_demo_data(conn, n=18):
    random.seed(7)
    rows = []
    for i in range(n):
        secteur = random.choice(SECTEURS)
        type_credit = random.choice(TYPES_CREDIT)
        ca_n2 = round(random.uniform(2, 30), 2)
        croissance1 = random.uniform(-0.30, 0.35)
        croissance2 = random.uniform(-0.30, 0.35)
        ca_n1 = round(ca_n2 * (1 + croissance1), 2)
        ca_n = round(ca_n1 * (1 + croissance2), 2)
        resultat_net_n1 = round(ca_n1 * random.uniform(-0.10, 0.15), 2)
        resultat_net_n = round(ca_n * random.uniform(-0.10, 0.15), 2)
        endettement = round(random.uniform(0.2, 0.95), 2)
        liquidite = round(random.uniform(0.4, 2.2), 2)
        anciennete = random.randint(1, 20)
        garanties = round(random.uniform(0.1, 1.0), 2)
        incidents = random.choice([0, 0, 1, 1, 2, 3])
        engagements = round(random.uniform(0, 18), 2)
        montant = round(random.uniform(500, 20000), 0)
        unite = random.choice(UNITES_MONTANT)
        duree = random.choice([12, 24, 36, 60, 84, 120])

        # notation "banque" simulée à partir d'une combinaison plausible (référence de comparaison)
        risk_raw = (
            0.30 * endettement
            - 0.25 * (resultat_net_n / max(ca_n, 0.1))
            - 0.15 * min(liquidite / 2, 1)
            + 0.15 * (incidents / 3)
            - 0.10 * min(anciennete / 20, 1)
            - 0.10 * garanties
            + 0.15 * min(engagements / 18, 1)
        )
        risk_raw += random.uniform(-0.04, 0.04)
        if risk_raw < 0.10:
            notation = "A"
        elif risk_raw < 0.22:
            notation = "B"
        elif risk_raw < 0.34:
            notation = "C"
        elif risk_raw < 0.46:
            notation = "D"
        else:
            notation = "E"

        reference = generer_reference(type_credit)

        rows.append((
            reference, f"Client Démo {i+1:02d}", type_credit, secteur, montant, unite, duree,
            ca_n2, ca_n1, ca_n, resultat_net_n, resultat_net_n1,
            endettement, liquidite, anciennete, garanties, incidents,
            engagements, notation
        ))

    conn.executemany("""
        INSERT INTO dossiers (
            reference_dossier, nom_client, type_credit, secteur, montant_demande, unite_montant, duree_mois,
            ca_n2, ca_n1, ca_n, resultat_net_n, resultat_net_n1,
            endettement, liquidite, anciennete_relation, qualite_garanties,
            incidents, engagements_autres_banques, notation_bancaire
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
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
        "incidents", "engagements_autres_banques", "notation_bancaire", "analyste_nom"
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


def insert_message(dossier_id, sender_role, sender_name, recipient_role, recipient_name, body):
    """Insère un message lié à un dossier."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO messages (dossier_id, sender_role, sender_name, recipient_role, recipient_name, body) VALUES (?,?,?,?,?,?)",
        (dossier_id, sender_role, sender_name, recipient_role, recipient_name, body)
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return new_id


def get_messages_for_dossier(dossier_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM messages WHERE dossier_id = ? ORDER BY created_at ASC", (dossier_id,))
    cols = [d[0] for d in cur.description]
    rows = [dict(zip(cols, row)) for row in cur.fetchall()]
    conn.close()
    return rows


def mark_message_read(message_id):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE messages SET lu = 1 WHERE id = ?", (message_id,))
    conn.commit()
    conn.close()


def get_unread_count_for_recipient(recipient_role=None, recipient_name=None):
    """Retourne le nombre de messages non lus pour un rôle ou un nom précis."""
    conn = get_connection()
    cur = conn.cursor()
    if recipient_name:
        cur.execute("SELECT COUNT(*) FROM messages WHERE recipient_name = ? AND lu = 0", (recipient_name,))
    elif recipient_role:
        cur.execute("SELECT COUNT(*) FROM messages WHERE recipient_role = ? AND lu = 0", (recipient_role,))
    else:
        cur.execute("SELECT COUNT(*) FROM messages WHERE lu = 0")
    count = cur.fetchone()[0]
    conn.close()
    return count


def update_affectation_analyste(dossier_id, analyste_nom):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE dossiers SET analyste_nom = ? WHERE id = ?", (analyste_nom, dossier_id))
    conn.commit()
    conn.close()

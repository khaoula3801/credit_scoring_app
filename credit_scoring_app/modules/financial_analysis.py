"""
Analyse financière : calcul des ratios et des tendances à partir des 3 années de données.
"""


def safe_div(a, b):
    try:
        if b == 0 or b is None:
            return 0.0
        return a / b
    except (TypeError, ZeroDivisionError):
        return 0.0


def taux_croissance(v0, v1):
    if v0 in (None, 0):
        return 0.0
    return (v1 - v0) / abs(v0)


def analyser_dossier(dossier: dict) -> dict:
    """Retourne un dict complet d'indicateurs financiers + interprétation textuelle."""
    ca_n2, ca_n1, ca_n = dossier["ca_n2"], dossier["ca_n1"], dossier["ca_n"]
    rn_n1, rn_n = dossier["resultat_net_n1"], dossier["resultat_net_n"]

    croissance_ca_1 = taux_croissance(ca_n2, ca_n1)
    croissance_ca_2 = taux_croissance(ca_n1, ca_n)
    croissance_ca_moy = (croissance_ca_1 + croissance_ca_2) / 2

    rentabilite = safe_div(rn_n, ca_n)
    evolution_resultat = taux_croissance(rn_n1, rn_n)

    endettement = dossier["endettement"]
    liquidite = dossier["liquidite"]

    indicateurs = {
        "croissance_ca_n1": croissance_ca_1,
        "croissance_ca_n": croissance_ca_2,
        "croissance_ca_moyenne": croissance_ca_moy,
        "rentabilite_nette": rentabilite,
        "evolution_resultat_net": evolution_resultat,
        "endettement": endettement,
        "liquidite": liquidite,
        "capacite_remboursement": safe_div(rn_n, dossier["montant_demande"]),
    }

    # Interprétation textuelle (règles simples, façon "analyste")
    alertes, points_forts = [], []

    if croissance_ca_moy > 0.05:
        points_forts.append("Croissance du chiffre d'affaires sur la période observée")
    elif croissance_ca_moy < -0.05:
        alertes.append("Chiffre d'affaires en baisse sur la période observée")

    if rentabilite > 0.05:
        points_forts.append("Rentabilité nette satisfaisante")
    elif rentabilite < 0:
        alertes.append("Résultat net négatif sur le dernier exercice")

    if endettement > 0.6:
        alertes.append("Niveau d'endettement élevé")
    elif endettement < 0.35:
        points_forts.append("Endettement maîtrisé")

    if liquidite < 1.0:
        alertes.append("Liquidité insuffisante (ratio < 1)")
    elif liquidite > 1.5:
        points_forts.append("Bonne liquidité")

    if evolution_resultat < -0.10:
        alertes.append("Dégradation du résultat net par rapport à N-1")

    indicateurs["points_forts"] = points_forts
    indicateurs["alertes"] = alertes
    indicateurs["serie_ca"] = {"N-2": ca_n2, "N-1": ca_n1, "N": ca_n}
    indicateurs["serie_resultat"] = {"N-1": rn_n1, "N": rn_n}

    return indicateurs


def controle_coherence(dossier: dict, indicateurs: dict) -> list:
    """
    Contrôle de cohérence automatique du dossier, exécuté avant le scoring
    (équivalent d'une pré-analyse d'analyste crédit). Retourne une liste
    d'alertes {niveau: 'critique'|'attention'|'ok', message: str}.
    """
    alertes = []

    ratio_montant_ca = safe_div(dossier["montant_demande"], dossier["ca_n"])
    if ratio_montant_ca > 0.5:
        alertes.append({
            "niveau": "critique",
            "message": f"Le montant demandé représente {ratio_montant_ca*100:.0f} % du chiffre d'affaires N — niveau élevé à vérifier."
        })
    elif ratio_montant_ca > 0.3:
        alertes.append({
            "niveau": "attention",
            "message": f"Le montant demandé représente {ratio_montant_ca*100:.0f} % du chiffre d'affaires N."
        })

    if indicateurs["endettement"] > 0.6 and indicateurs["evolution_resultat_net"] < 0:
        alertes.append({
            "niveau": "critique",
            "message": "L'endettement est élevé alors que le résultat net se dégrade par rapport à N-1."
        })

    if indicateurs["croissance_ca_moyenne"] < -0.10 and indicateurs["rentabilite_nette"] > 0.10:
        alertes.append({
            "niveau": "attention",
            "message": "Chiffre d'affaires en forte baisse malgré une rentabilité nette élevée — à vérifier (effet ponctuel ?)."
        })

    if dossier["incidents"] > 0:
        alertes.append({
            "niveau": "attention" if dossier["incidents"] <= 1 else "critique",
            "message": f"{dossier['incidents']} incident(s) de paiement déclaré(s)."
        })

    if dossier["engagements_autres_banques"] > 0 and dossier["ca_n"] > 0:
        ratio_engagements = safe_div(dossier["engagements_autres_banques"], dossier["ca_n"])
        if ratio_engagements > 0.4:
            alertes.append({
                "niveau": "attention",
                "message": f"Engagements auprès d'autres banques élevés par rapport au CA ({ratio_engagements*100:.0f} %)."
            })

    if indicateurs["liquidite"] < 0.8:
        alertes.append({
            "niveau": "critique",
            "message": "Ratio de liquidité très faible (< 0.8)."
        })

    if not alertes:
        alertes.append({
            "niveau": "ok",
            "message": "Aucune incohérence particulière détectée sur ce dossier."
        })

    return alertes

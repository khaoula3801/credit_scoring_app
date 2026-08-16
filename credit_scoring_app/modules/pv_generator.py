"""
Génération du Procès-Verbal (PV) d'étude de la demande de crédit, au format PDF.
"""
import io
from datetime import datetime
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, HRFlowable
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

BP_BLUE = colors.HexColor("#003366")
BP_ORANGE = colors.HexColor("#F58220")


def generer_pv(dossier, indicateurs, score_expert, score_ml, score_hybride,
                recommandation, decision_dg="À soumettre à la Direction Générale",
                observations="", commentaire_analyste="", analyste_nom="", decideur_nom=""):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4,
                             topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                             leftMargin=1.8 * cm, rightMargin=1.8 * cm)

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("TitleBP", parent=styles["Title"], textColor=BP_BLUE, fontSize=16)
    h2 = ParagraphStyle("H2BP", parent=styles["Heading2"], textColor=BP_BLUE, fontSize=12, spaceBefore=10, spaceAfter=4)
    normal = styles["Normal"]

    elements = []
    elements.append(Paragraph("BANQUE POPULAIRE — Centre d'Affaires Al Istiqlal", normal))
    elements.append(Paragraph("Procès-Verbal d'Étude de la Demande de Crédit", title_style))
    elements.append(HRFlowable(width="100%", color=BP_ORANGE, thickness=2))
    elements.append(Spacer(1, 12))

    unite = dossier.get("unite_montant") or "MDH"

    # Identification
    elements.append(Paragraph("1. Identification du dossier", h2))
    id_data = [
        ["Référence dossier", dossier.get("reference_dossier", "-")],
        ["Client", dossier.get("nom_client", "-")],
        ["Type de crédit", dossier.get("type_credit", "-")],
        ["Secteur d'activité", dossier.get("secteur", "-")],
        ["Montant demandé", f"{dossier.get('montant_demande', '-')} {unite}"],
        ["Durée", f"{dossier.get('duree_mois', '-')} mois"],
        ["Date du PV", datetime.now().strftime("%d/%m/%Y")],
    ]
    elements.append(_make_table(id_data))

    # Analyse financière
    elements.append(Paragraph("2. Analyse financière", h2))
    fin_data = [
        ["Chiffre d'affaires (N-2 / N-1 / N)",
         f"{dossier.get('ca_n2')} / {dossier.get('ca_n1')} / {dossier.get('ca_n')} {unite}"],
        ["Croissance moyenne du CA", f"{indicateurs['croissance_ca_moyenne']*100:.1f} %"],
        ["Rentabilité nette", f"{indicateurs['rentabilite_nette']*100:.1f} %"],
        ["Endettement", f"{indicateurs['endettement']*100:.0f} %"],
        ["Liquidité", f"{indicateurs['liquidite']:.2f}"],
    ]
    elements.append(_make_table(fin_data))

    # Scores
    elements.append(Paragraph("3. Scoring", h2))
    ml_txt = f"{score_ml['score']}/100" if score_ml.get("score") is not None else "N/A"
    score_data = [
        ["Score expert", f"{score_expert['score']}/100 ({score_expert['classe_risque']})"],
        ["Score Machine Learning", f"{ml_txt} ({score_ml.get('classe_risque','-')})"],
        ["Score hybride", f"{score_hybride['score']}/100 ({score_hybride['classe_risque']})"],
        ["Pondération utilisée", score_hybride.get("note_pondération", "-")],
    ]
    elements.append(_make_table(score_data))

    # Facteurs
    elements.append(Paragraph("4. Facteurs identifiés", h2))
    pf = indicateurs.get("points_forts") or ["Aucun élément particulier"]
    al = indicateurs.get("alertes") or ["Aucune alerte particulière"]
    elements.append(Paragraph("<b>Facteurs favorables :</b> " + "; ".join(pf), normal))
    elements.append(Spacer(1, 4))
    elements.append(Paragraph("<b>Points de vigilance :</b> " + "; ".join(al), normal))

    # Recommandation
    elements.append(Paragraph("5. Recommandation analytique", h2))
    elements.append(Paragraph(recommandation, normal))

    # Commentaire de l'analyste
    if commentaire_analyste:
        elements.append(Paragraph("6. Commentaire de l'analyste", h2))
        auteur = f" (par {analyste_nom})" if analyste_nom else ""
        elements.append(Paragraph(commentaire_analyste + auteur, normal))
        decision_section_num = "7"
    else:
        decision_section_num = "6"

    # Décision
    elements.append(Paragraph(f"{decision_section_num}. Décision de la Direction Générale", h2))
    elements.append(Paragraph(f"<b>Décision :</b> {decision_dg}", normal))
    if decideur_nom:
        elements.append(Paragraph(f"<b>Décidée par :</b> {decideur_nom}", normal))
    if observations:
        elements.append(Spacer(1, 4))
        elements.append(Paragraph(f"<b>Observations :</b> {observations}", normal))

    elements.append(Spacer(1, 30))
    elements.append(Paragraph(
        "La recommandation générée par le système constitue une aide à la décision "
        "et ne se substitue pas à la décision de la Direction Générale.",
        ParagraphStyle("footer", parent=normal, fontSize=8, textColor=colors.grey)
    ))

    elements.append(Spacer(1, 20))
    sig_data = [["Analyste", "Direction Générale"], ["Signature :", "Signature :"]]
    sig_table = Table(sig_data, colWidths=[8 * cm, 8 * cm])
    sig_table.setStyle(TableStyle([
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 1), (-1, 1), 30),
    ]))
    elements.append(sig_table)

    doc.build(elements)
    buffer.seek(0)
    return buffer


def _make_table(data):
    t = Table(data, colWidths=[6 * cm, 10 * cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#EAF0F7")),
        ("TEXTCOLOR", (0, 0), (0, -1), BP_BLUE),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CCCCCC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t

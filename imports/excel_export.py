"""Génération des classeurs Excel d'export."""

from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from dashboard.kpi import detail_activite, totaux_budget
from pta.models import Activite, Indicateur, ObjectifGlobal, ObjectifSpecifique

GRIS = "D9E2F3"
BLEU = "1F4E79"
VERT = "E2EFDA"
JAUNE = "FFF2CC"
ROUGE = "FCE4D6"
BORDURE = Border(
    left=Side(style="thin", color="B4C6E7"),
    right=Side(style="thin", color="B4C6E7"),
    top=Side(style="thin", color="B4C6E7"),
    bottom=Side(style="thin", color="B4C6E7"),
)


def _entete(cellule):
    cellule.font = Font(bold=True, color="FFFFFF", size=9)
    cellule.fill = PatternFill("solid", fgColor=BLEU)
    cellule.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    cellule.border = BORDURE


def _cellule(cellule, gras=False, fond=None, format_nombre=None, alignement=None):
    cellule.font = Font(bold=gras, size=9)
    cellule.border = BORDURE
    cellule.alignment = alignement or Alignment(vertical="top", wrap_text=True)
    if fond:
        cellule.fill = PatternFill("solid", fgColor=fond)
    if format_nombre:
        cellule.number_format = format_nombre


def _titre(ws, texte, nombre_colonnes):
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=nombre_colonnes)
    cellule = ws.cell(1, 1, texte)
    cellule.font = Font(bold=True, size=14, color=BLEU)
    cellule.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 24


def _nom_feuille(nom, utilises):
    interdit = set('[]:*?/\\')
    propre = "".join(c for c in nom if c not in interdit).strip() or "Feuille"
    propre = propre[:31]
    base = propre
    numero = 2
    while propre in utilises:
        suffixe = f" ({numero})"
        propre = (base[: 31 - len(suffixe)] + suffixe)
        numero += 1
    utilises.add(propre)
    return propre


def _libelle_og(objectif):
    suffixe = objectif.code[2:] if objectif.code.startswith("OG") else objectif.code
    return f"OBJECTIF GLOBAL {suffixe} : {objectif.libelle}"


def _libelle_os(objectif):
    return f"{objectif.code} : {objectif.libelle}"


def remplir_canevas(ws, service, exercice):
    ws.sheet_view.showGridLines = False
    _titre(ws, f"PLAN DE TRAVAIL ANNUEL {exercice.annee}", 20)
    ws.cell(2, 1, f"DIRECTION : {service.direction.code} — {service.direction.nom}").font = Font(bold=True, size=9)
    ws.cell(3, 1, f"SERVICE : {service.nom} ({service.code})").font = Font(bold=True, size=9)

    entetes = {
        1: "OBJECTIF GLOBAL",
        2: "OBJECTIFS SPECIFIQUES",
        3: "ACTIVITES (1)",
        4: "ENTITES IMPLIQUEES (2)",
        5: "INDICATEURS (3)",
        6: "BASELINE (4)",
        7: "VALEURS CIBLES ANNUEL(5)",
        8: "T1 (6)",
        9: "T2 (7)",
        10: "T3 (8)",
        11: "T4 (9)",
        12: "BUDGET ESTIMATIF (10)",
        13: "ETAT",
        14: "PTF",
        15: "Autres",
        16: "IMPACTS SOCIO-ECONOMIQUES (12)",
        17: "Code OG",
        18: "Code OS",
        19: "Code activité",
        20: "Code indicateur",
    }
    for colonne, libelle in entetes.items():
        cellule = ws.cell(4, colonne, libelle)
        _entete(cellule)
        if colonne in (1, 2, 3, 4, 5, 6, 7, 12, 16):
            ws.merge_cells(start_row=4, start_column=colonne, end_row=5, end_column=colonne)
    for colonne, libelle in {8: "T1 (6)", 9: "T2 (7)", 10: "T3 (8)", 11: "T4 (9)"}.items():
        _entete(ws.cell(5, colonne, libelle))
    for colonne, libelle in {13: "ETAT", 14: "PTF", 15: "Autres"}.items():
        _entete(ws.cell(5, colonne, libelle))
    ws.merge_cells(start_row=4, start_column=8, end_row=4, end_column=11)
    ws.cell(4, 8, "TRIMESTRE")
    _entete(ws.cell(4, 8))
    ws.merge_cells(start_row=4, start_column=13, end_row=4, end_column=15)
    ws.cell(4, 13, "Financement (Montant en Ariary) (11)")
    _entete(ws.cell(4, 13))

    for colonne in range(17, 21):
        ws.column_dimensions[get_column_letter(colonne)].hidden = True

    largeurs = {
        1: 32, 2: 32, 3: 36, 4: 16, 5: 26, 6: 12, 7: 14,
        8: 9, 9: 9, 10: 9, 11: 9, 12: 18, 13: 16, 14: 18,
        15: 16, 16: 36,
    }
    for colonne, largeur in largeurs.items():
        ws.column_dimensions[get_column_letter(colonne)].width = largeur
    ws.freeze_panes = "A6"

    objectifs = (
        ObjectifGlobal.objects.filter(exercice=exercice, service=service)
        .prefetch_related(
            "objectifs_specifiques__activites__indicateurs",
            "objectifs_specifiques__activites__budget",
        )
        .order_by("ordre", "code")
    )
    ligne = 6
    for objectif in objectifs:
        premier_og = True
        for objectif_specifique in objectif.objectifs_specifiques.all():
            premier_os = True
            for activite in objectif_specifique.activites.all():
                indicateurs = list(activite.indicateurs.all())
                budget = getattr(activite, "budget", None)
                lignes_activite = indicateurs or [None]
                for index, indicateur in enumerate(lignes_activite):
                    if premier_og:
                        cellule = ws.cell(ligne, 1, _libelle_og(objectif))
                        _cellule(cellule, gras=True, fond=GRIS)
                        premier_og = False
                    if premier_os:
                        cellule = ws.cell(ligne, 2, _libelle_os(objectif_specifique))
                        _cellule(cellule, gras=True)
                        premier_os = False
                    if index == 0:
                        _cellule(ws.cell(ligne, 3, activite.libelle), gras=True)
                        _cellule(ws.cell(ligne, 4, activite.entites_impliquees))
                        _cellule(ws.cell(ligne, 16, activite.impact_socio_economique))
                        if budget:
                            if budget.montant_estime is not None:
                                _cellule(
                                    ws.cell(ligne, 12, f"{budget.montant_estime:,.2f} {budget.devise}"),
                                    format_nombre="@",
                                )
                            _cellule(ws.cell(ligne, 13, budget.financement_etat or Decimal("0")), format_nombre="#,##0")
                            _cellule(ws.cell(ligne, 14, budget.financement_ptf or Decimal("0")), format_nombre="#,##0")
                            _cellule(ws.cell(ligne, 15, budget.financement_autres or Decimal("0")), format_nombre="#,##0")
                    if indicateur is not None:
                        _cellule(ws.cell(ligne, 5, indicateur.libelle))
                        _cellule(ws.cell(ligne, 6, indicateur.baseline))
                        _cellule(ws.cell(ligne, 7, indicateur.cible_annuelle), format_nombre="#,##0.00")
                        for numero, colonne in ((1, 8), (2, 9), (3, 10), (4, 11)):
                            valeur = getattr(indicateur, f"cible_t{numero}")
                            _cellule(ws.cell(ligne, colonne, valeur), format_nombre="#,##0.00")
                        _cellule(ws.cell(ligne, 20, indicateur.code))
                    _cellule(ws.cell(ligne, 17, objectif.code))
                    _cellule(ws.cell(ligne, 18, objectif_specifique.code))
                    _cellule(ws.cell(ligne, 19, activite.code))
                    ligne += 1

    ws.print_title_rows = "1:5"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def remplir_suivi(ws, service, exercice):
    ws.sheet_view.showGridLines = False
    _titre(ws, f"SUIVI DU PTA {exercice.annee} — {service.code}", 22)
    entetes = [
        "Activité", "Indicateur", "Statut", "Cible annuelle",
        "Cible T1", "Réalisé T1", "Cible T2", "Réalisé T2",
        "Cible T3", "Réalisé T3", "Cible T4", "Réalisé T4",
        "Cumul réalisé", "Taux (%)", "Écart (pts)", "En retard",
        "Budget estimatif", "Devise", "État (Ar)", "PTF (Ar)", "Autres (Ar)",
    ]
    for colonne, libelle in enumerate(entetes, start=1):
        _entete(ws.cell(3, colonne, libelle))
    ws.freeze_panes = "A4"

    activites = (
        Activite.objects.filter(
            objectif_specifique__objectif_global__exercice=exercice,
            objectif_specifique__objectif_global__service=service,
        )
        .select_related("budget", "objectif_specifique", "objectif_specifique__objectif_global")
        .prefetch_related("indicateurs__realisations")
        .order_by(
            "objectif_specifique__objectif_global__ordre",
            "objectif_specifique__ordre",
            "ordre",
            "code",
        )
    )
    ligne = 4
    for activite in activites:
        detail = detail_activite(activite, 4)
        budget = getattr(activite, "budget", None)
        indicateurs = detail["indicateurs"] or [None]
        for item in indicateurs:
            _cellule(ws.cell(ligne, 1, activite.libelle))
            _cellule(ws.cell(ligne, 3, activite.get_statut_display()))
            if item:
                indicateur = item["indicateur"]
                _cellule(ws.cell(ligne, 2, indicateur.libelle))
                _cellule(ws.cell(ligne, 4, indicateur.cible_annuelle), format_nombre="#,##0.00")
                for numero in range(1, 5):
                    valeur = next(t for t in item["trimestres"] if t["trimestre"] == numero)
                    _cellule(ws.cell(ligne, 4 + (numero - 1) * 2 + 1, valeur["cible"]), format_nombre="#,##0.00")
                    _cellule(ws.cell(ligne, 4 + (numero - 1) * 2 + 2, valeur["valeur"]), format_nombre="#,##0.00")
                _cellule(ws.cell(ligne, 13, item["cumul"]), format_nombre="#,##0.00")
                _cellule(ws.cell(ligne, 14, item["taux"]), format_nombre="0.00")
                _cellule(ws.cell(ligne, 15, detail["mesure"]["ecart"]), format_nombre="0.00")
            _cellule(ws.cell(ligne, 16, "Oui" if detail["mesure"]["en_retard"] else "Non"))
            if budget:
                _cellule(ws.cell(ligne, 17, budget.montant_estime), format_nombre="#,##0.00")
                _cellule(ws.cell(ligne, 18, budget.devise))
                _cellule(ws.cell(ligne, 19, budget.financement_etat), format_nombre="#,##0")
                _cellule(ws.cell(ligne, 20, budget.financement_ptf), format_nombre="#,##0")
                _cellule(ws.cell(ligne, 21, budget.financement_autres), format_nombre="#,##0")
            ligne += 1

    largeurs = [34, 30, 14, 12, 9, 9, 9, 9, 9, 9, 9, 9, 12, 10, 10, 10, 16, 8, 16, 16, 16]
    for colonne, largeur in enumerate(largeurs, start=1):
        ws.column_dimensions[get_column_letter(colonne)].width = largeur
    ws.auto_filter.ref = f"A3:U{max(3, ligne - 1)}"
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True


def remplir_references(ws, service, exercice):
    _titre(ws, f"RÉFÉRENCES DES CODES — {service.code} — {exercice.annee}", 4)
    for colonne, libelle in enumerate(["Type", "Code", "Libellé", "Parent"], start=1):
        _entete(ws.cell(3, colonne, libelle))
    ligne = 4
    for objectif in ObjectifGlobal.objects.filter(exercice=exercice, service=service).order_by("ordre", "code"):
        _cellule(ws.cell(ligne, 1, "Objectif global"))
        _cellule(ws.cell(ligne, 2, objectif.code))
        _cellule(ws.cell(ligne, 3, objectif.libelle))
        ligne += 1
        for objectif_specifique in objectif.objectifs_specifiques.all():
            _cellule(ws.cell(ligne, 1, "Objectif spécifique"))
            _cellule(ws.cell(ligne, 2, objectif_specifique.code))
            _cellule(ws.cell(ligne, 3, objectif_specifique.libelle))
            _cellule(ws.cell(ligne, 4, objectif.code))
            ligne += 1
            for activite in objectif_specifique.activites.all():
                _cellule(ws.cell(ligne, 1, "Activité"))
                _cellule(ws.cell(ligne, 2, activite.code))
                _cellule(ws.cell(ligne, 3, activite.libelle))
                _cellule(ws.cell(ligne, 4, objectif_specifique.code))
                ligne += 1
                for indicateur in activite.indicateurs.all():
                    _cellule(ws.cell(ligne, 1, "Indicateur"))
                    _cellule(ws.cell(ligne, 2, indicateur.code))
                    _cellule(ws.cell(ligne, 3, indicateur.libelle))
                    _cellule(ws.cell(ligne, 4, activite.code))
                    ligne += 1
    for colonne, largeur in enumerate([18, 16, 50, 16], start=1):
        ws.column_dimensions[get_column_letter(colonne)].width = largeur


def statistiques_service(service, exercice):
    activites = list(
        Activite.objects.filter(
            objectif_specifique__objectif_global__exercice=exercice,
            objectif_specifique__objectif_global__service=service,
        )
        .select_related("budget")
        .prefetch_related("indicateurs__realisations")
    )
    terminees = sum(1 for activite in activites if activite.statut == Activite.Statut.TERMINE)
    annulees = sum(1 for activite in activites if activite.statut == Activite.Statut.ANNULE)
    en_retard = sum(1 for activite in activites if detail_activite(activite, 4)["mesure"]["en_retard"])
    budget = totaux_budget(activites)
    par_devise = {ligne["devise"]: ligne["montant"] for ligne in budget["par_devise"]}
    return {
        "service": service,
        "activites": len(activites),
        "terminees": terminees,
        "annulees": annulees,
        "en_retard": en_retard,
        "budget_usd": par_devise.get("USD"),
        "budget_eur": par_devise.get("EUR"),
        "budget_mga": par_devise.get("MGA"),
        "etat": budget["etat"],
        "ptf": budget["ptf"],
        "autres": budget["autres"],
    }


def exporter_service(service, exercice):
    classeur = Workbook()
    ws = classeur.active
    ws.title = _nom_feuille(f"PTA {exercice.annee}", set())
    remplir_canevas(ws, service, exercice)
    suivi = classeur.create_sheet(_nom_feuille("Suivi", set()))
    remplir_suivi(suivi, service, exercice)
    references = classeur.create_sheet(_nom_feuille("Références", set()))
    remplir_references(references, service, exercice)
    classeur.properties.title = f"PTA {exercice.annee} — {service.code}"
    classeur.properties.creator = "PTA Météo Madagascar"
    return classeur


def exporter_consolide(exercice, services):
    classeur = Workbook()
    synthese = classeur.active
    synthese.title = "Synthèse"
    _titre(synthese, f"SYNTHÈSE PTA {exercice.annee} — TOUS LES SERVICES", 12)
    entetes = [
        "Service", "Direction", "Activités", "Terminées", "Annulées", "En retard",
        "Budget USD", "Budget EUR", "Budget MGA", "État (Ar)", "PTF (Ar)", "Autres (Ar)",
    ]
    for colonne, libelle in enumerate(entetes, start=1):
        _entete(synthese.cell(3, colonne, libelle))
    ligne = 4
    totaux = {
        "activites": 0, "terminees": 0, "annulees": 0, "en_retard": 0,
        "budget_usd": Decimal("0"), "budget_eur": Decimal("0"), "budget_mga": Decimal("0"),
        "etat": Decimal("0"), "ptf": Decimal("0"), "autres": Decimal("0"),
    }
    noms_utilises = set(synthese.title and [synthese.title] or [])
    for service in services:
        stats = statistiques_service(service, exercice)
        valeurs = [
            service.code, service.direction.code, stats["activites"], stats["terminees"],
            stats["annulees"], stats["en_retard"], stats["budget_usd"], stats["budget_eur"],
            stats["budget_mga"], stats["etat"], stats["ptf"], stats["autres"],
        ]
        for colonne, valeur in enumerate(valeurs, start=1):
            _cellule(synthese.cell(ligne, colonne, valeur), format_nombre="#,##0.00" if colonne >= 7 else None)
        for cle in totaux:
            valeur = stats.get(cle)
            if valeur is not None:
                totaux[cle] += valeur
        ligne += 1
    _cellule(synthese.cell(ligne, 1, "TOTAL"), gras=True, fond=JAUNE)
    for colonne, cle in ((3, "activites"), (4, "terminees"), (5, "annulees"), (6, "en_retard")):
        _cellule(synthese.cell(ligne, colonne, totaux[cle]), gras=True, fond=JAUNE)
    for colonne, cle in ((7, "budget_usd"), (8, "budget_eur"), (9, "budget_mga"), (10, "etat"), (11, "ptf"), (12, "autres")):
        _cellule(synthese.cell(ligne, colonne, totaux[cle]), gras=True, fond=JAUNE, format_nombre="#,##0.00")
    for colonne, largeur in enumerate([14, 12, 10, 10, 10, 10, 16, 16, 16, 18, 18, 18], start=1):
        synthese.column_dimensions[get_column_letter(colonne)].width = largeur
    synthese.freeze_panes = "A4"

    for service in services:
        ws = classeur.create_sheet(_nom_feuille(service.code, noms_utilises))
        remplir_canevas(ws, service, exercice)

    classeur.properties.title = f"Synthèse PTA {exercice.annee}"
    classeur.properties.creator = "PTA Météo Madagascar"
    return classeur

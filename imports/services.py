"""Lecture, validation et application du canevas Excel officiel.

Le parseur accepte le canevas d'un service : une feuille, une année, les
colonnes A à P du modèle officiel. Les colonnes techniques Q à T, ajoutées
par l'export, permettent un réimport sans duplication.
"""

from __future__ import annotations

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Optional

from openpyxl import load_workbook

from core.models import AuditLog
from pta.models import Activite, Budget, Exercice, Indicateur, ObjectifGlobal, ObjectifSpecifique
from organisation.models import Service

COL_OG = 1
COL_OS = 2
COL_ACTIVITE = 3
COL_ENTITES = 4
COL_INDICATEUR = 5
COL_BASELINE = 6
COL_CIBLE = 7
COL_T1 = 8
COL_T2 = 9
COL_T3 = 10
COL_T4 = 11
COL_BUDGET = 12
COL_ETAT = 13
COL_PTF = 14
COL_AUTRES = 15
COL_IMPACT = 16
COL_CODE_OG = 17
COL_CODE_OS = 18
COL_CODE_ACTIVITE = 19
COL_CODE_INDICATEUR = 20


class ImportErreur(Exception):
    """Erreur bloquante lors de l'application d'un import."""


@dataclass
class LigneImport:
    ligne_excel: int
    og_code: str
    og_libelle: str
    os_code: str
    os_libelle: str
    activite_code: str
    activite_libelle: str
    entites: str = ""
    impact: str = ""
    indicateur_code: str = ""
    indicateur_libelle: str = ""
    baseline: str = ""
    unite: str = "nombre"
    cible_annuelle: Optional[Decimal] = None
    cible_t1: Optional[Decimal] = None
    cible_t2: Optional[Decimal] = None
    cible_t3: Optional[Decimal] = None
    cible_t4: Optional[Decimal] = None
    budget_montant: Optional[Decimal] = None
    budget_devise: str = ""
    financement_etat: Decimal = Decimal("0")
    financement_ptf: Decimal = Decimal("0")
    financement_autres: Decimal = Decimal("0")
    nouvelle_activite: bool = True


@dataclass
class ParseResult:
    annee: Optional[int] = None
    service_code: str = ""
    service_nom: str = ""
    feuille: str = ""
    lignes: list[LigneImport] = field(default_factory=list)
    erreurs: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)
    codes_techniques_presents: bool = False

    def resume(self):
        og = {}
        os = {}
        activites = {}
        indicateurs = 0
        for ligne in self.lignes:
            og[ligne.og_code] = ligne.og_libelle
            os[(ligne.og_code, ligne.os_code)] = ligne.os_libelle
            activites[(ligne.og_code, ligne.os_code, ligne.activite_code)] = ligne.activite_libelle
            if ligne.indicateur_code:
                indicateurs += 1
        apercu = []
        for ligne in self.lignes[:200]:
            apercu.append(
                {
                    "ligne": ligne.ligne_excel,
                    "og": f"{ligne.og_code} — {ligne.og_libelle}",
                    "os": f"{ligne.os_code} — {ligne.os_libelle}",
                    "activite": f"{ligne.activite_code} — {ligne.activite_libelle}",
                    "indicateur": (
                        f"{ligne.indicateur_code} — {ligne.indicateur_libelle}"
                        if ligne.indicateur_code
                        else "—"
                    ),
                    "cible": str(ligne.cible_annuelle) if ligne.cible_annuelle is not None else "",
                    "budget": str(ligne.budget_montant) if ligne.budget_montant is not None else "",
                    "devise": ligne.budget_devise,
                }
            )
        return {
            "annee": self.annee,
            "service_code": self.service_code,
            "service_nom": self.service_nom,
            "feuille": self.feuille,
            "objectifs_globaux": len(og),
            "objectifs_specifiques": len(os),
            "activites": len(activites),
            "indicateurs": indicateurs,
            "lignes": len(self.lignes),
            "codes_techniques_presents": self.codes_techniques_presents,
            "erreurs": list(self.erreurs),
            "avertissements": list(self.avertissements),
            "apercu": apercu,
        }


def normaliser(texte):
    texte = unicodedata.normalize("NFKD", str(texte or ""))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texte).strip().upper()


def texte(valeur):
    if valeur is None:
        return ""
    return str(valeur).strip()


def _decimal_depuis_texte(valeur):
    brut = texte(valeur)
    if not brut:
        raise ValueError("valeur vide")
    brut = brut.replace("\u00a0", "").replace(" ", "").replace("'", "")
    brut = re.sub(r"[^\d,.\-]", "", brut)
    if not brut or brut in {"-", ".", ","}:
        raise ValueError("aucun nombre")
    if "," in brut and "." in brut:
        if brut.rfind(",") > brut.rfind("."):
            brut = brut.replace(".", "").replace(",", ".")
        else:
            brut = brut.replace(",", "")
    elif "," in brut:
        parties = brut.split(",")
        if len(parties) > 2 or (
            len(parties) == 2 and len(parties[1]) == 3 and parties[0] not in {"", "0"}
        ):
            brut = brut.replace(",", "")
        else:
            brut = brut.replace(",", ".")
    elif "." in brut and brut.count(".") > 1:
        brut = brut.replace(".", "")
    try:
        return Decimal(brut)
    except InvalidOperation as exc:
        raise ValueError(f"nombre invalide : {valeur}") from exc


def parse_montant(valeur, devise_obligatoire=False, devise_attendue=None):
    """Retourne (montant, devise) à partir d'une cellule de budget."""
    if valeur is None or texte(valeur) == "":
        return None, ""
    if isinstance(valeur, (int, float, Decimal)):
        montant = Decimal(str(valeur))
        if devise_obligatoire and not devise_attendue:
            raise ValueError("devise absente")
        return montant, (devise_attendue or "")
    brut = texte(valeur)
    trouve = re.search(r"(?i)\b(USD|EUR|MGA|AR|ARIARY|DOLLARS?)\b", brut)
    devise = ""
    if trouve:
        mot = trouve.group(1).upper()
        if mot in {"AR", "ARIARY", "MGA"}:
            devise = "MGA"
        elif mot in {"USD", "DOLLAR", "DOLLARS"}:
            devise = "USD"
        elif mot == "EUR":
            devise = "EUR"
        brut = re.sub(r"(?i)\b(USD|EUR|MGA|AR|ARIARY|DOLLARS?)\b", "", brut)
    if devise_obligatoire and not devise:
        raise ValueError("devise absente")
    if devise_attendue and devise and devise != devise_attendue:
        raise ValueError(f"devise {devise} au lieu de {devise_attendue}")
    montant = _decimal_depuis_texte(brut)
    return montant, devise or (devise_attendue or "")


def parse_cible(valeur):
    if valeur is None or texte(valeur) in {"", "-", "—"}:
        return None
    if isinstance(valeur, (int, float, Decimal)):
        return Decimal(str(valeur))
    if "%" in texte(valeur):
        raise ValueError("les cibles doivent être des valeurs absolues, pas des pourcentages")
    return _decimal_depuis_texte(valeur)


def _carte_fusions(ws):
    carte = {}
    for plage in ws.merged_cells.ranges:
        valeur = ws.cell(plage.min_row, plage.min_col).value
        for ligne in range(plage.min_row, plage.max_row + 1):
            for colonne in range(plage.min_col, plage.max_col + 1):
                carte[(ligne, colonne)] = valeur
    return carte


def _cellule(ws, carte, ligne, colonne):
    if (ligne, colonne) in carte:
        return carte[(ligne, colonne)]
    return ws.cell(ligne, colonne).value


def _extraire_annee(ws):
    for ligne in range(1, min(ws.max_row, 8) + 1):
        contenu = " ".join(texte(ws.cell(ligne, colonne).value) for colonne in range(1, ws.max_column + 1))
        trouve = re.search(r"\b(20\d{2})\b", contenu)
        if trouve:
            return int(trouve.group(1))
    return None


def _extraire_service(ws):
    for ligne in range(1, min(ws.max_row, 8) + 1):
        contenu = " ".join(texte(ws.cell(ligne, colonne).value) for colonne in range(1, ws.max_column + 1))
        trouve = re.search(r"SERVICE\s*:\s*(.+)", contenu, re.IGNORECASE)
        if not trouve:
            continue
        reste = trouve.group(1).strip()
        avec_code = re.match(r"(.+?)\s*\(([^)]+)\)\s*$", reste)
        if avec_code:
            return avec_code.group(2).strip(), avec_code.group(1).strip()
        return "", reste
    return "", ""


def _extraire_code_og(libelle):
    trouve = re.search(r"OBJECTIF\s+GLOBAL\s*(\d+)", normaliser(libelle))
    return f"OG{trouve.group(1)}" if trouve else ""


def _extraire_code_os(libelle):
    trouve = re.search(r"\bOS\s*([0-9]+(?:\.[0-9]+)?)", normaliser(libelle))
    return f"OS{trouve.group(1)}" if trouve else ""


def _nettoyer_libelle_og(libelle):
    return re.sub(
        r"^OBJECTIF\s+GLOBAL\s*\d+\s*:\s*", "", libelle, flags=re.IGNORECASE
    ).strip()


def _nettoyer_libelle_os(libelle):
    return re.sub(
        r"^OS\s*[0-9]+(?:\.[0-9]+)?\s*:?\s*", "", libelle, flags=re.IGNORECASE
    ).strip()


def _trouver_entete(ws):
    for ligne in range(1, min(ws.max_row, 30) + 1):
        a = normaliser(ws.cell(ligne, COL_OG).value)
        b = normaliser(ws.cell(ligne, COL_OS).value)
        if "OBJECTIF GLOBAL" in a and "OBJECTIF" in b:
            return ligne
    return None


def _ligne_arret(ws, ligne):
    a = normaliser(ws.cell(ligne, COL_OG).value)
    return a.startswith(("NB", "INDICATIONS", "NOTE", "TOTAL"))


def parse_canevas(source):
    """Lit un canevas Excel et retourne un ParseResult sans écrire en base."""
    resultat = ParseResult()
    try:
        classeur = load_workbook(source, data_only=True, read_only=False)
    except Exception as exc:  # openpyxl lève des exceptions variées
        resultat.erreurs.append(f"Fichier Excel illisible : {exc}")
        return resultat

    ws = classeur.worksheets[0]
    resultat.feuille = ws.title
    resultat.annee = _extraire_annee(ws)
    resultat.service_code, resultat.service_nom = _extraire_service(ws)
    if resultat.annee is None:
        resultat.erreurs.append("L'année du PTA est introuvable dans le titre du canevas.")
    if not resultat.service_nom and not resultat.service_code:
        resultat.erreurs.append("La ligne SERVICE est introuvable dans le canevas.")

    entete = _trouver_entete(ws)
    if entete is None:
        resultat.erreurs.append("La ligne d'en-tête OBJECTIF GLOBAL / OBJECTIFS SPECIFIQUES est introuvable.")
        return resultat

    carte = _carte_fusions(ws)
    entetes_techniques = {
        normaliser(_cellule(ws, carte, entete, colonne)): colonne
        for colonne in range(COL_CODE_OG, COL_CODE_INDICATEUR + 1)
    }
    colonnes_techniques = {
        "og": entetes_techniques.get("CODE OG"),
        "os": entetes_techniques.get("CODE OS"),
        "activite": entetes_techniques.get("CODE ACTIVITE"),
        "indicateur": entetes_techniques.get("CODE INDICATEUR"),
    }
    if any(colonnes_techniques.values()):
        resultat.codes_techniques_presents = True

    ligne_depart = entete + 1
    while ligne_depart <= ws.max_row:
        a = normaliser(_cellule(ws, carte, ligne_depart, COL_OG))
        b = normaliser(_cellule(ws, carte, ligne_depart, COL_OS))
        c = normaliser(_cellule(ws, carte, ligne_depart, COL_ACTIVITE))
        e = normaliser(_cellule(ws, carte, ligne_depart, COL_INDICATEUR))
        entete_secondaire = (
            (a.startswith("OBJECTIF GLOBAL") and ":" not in a)
            or (b.startswith("OBJECTIF") and ":" not in b)
            or c.startswith("ACTIVITES")
            or e.startswith("INDICATEURS")
        )
        if entete_secondaire:
            ligne_depart += 1
            continue
        if any(
            texte(_cellule(ws, carte, ligne_depart, colonne))
            for colonne in (COL_OG, COL_OS, COL_ACTIVITE, COL_INDICATEUR)
        ):
            break
        ligne_depart += 1

    dernier_og_code = ""
    dernier_og_libelle = ""
    dernier_os_code = ""
    dernier_os_libelle = ""
    derniere_activite = None
    compteur_og = 0
    compteurs_os = defaultdict(int)
    compteurs_activite = defaultdict(int)
    compteurs_indicateur = defaultdict(int)
    codes_og = set()
    codes_os = set()
    codes_activite = set()
    codes_indicateur = set()

    for ligne in range(ligne_depart, ws.max_row + 1):
        if _ligne_arret(ws, ligne):
            break
        og_libelle_brut = texte(_cellule(ws, carte, ligne, COL_OG))
        os_libelle_brut = texte(_cellule(ws, carte, ligne, COL_OS))
        og_libelle = _nettoyer_libelle_og(og_libelle_brut) if og_libelle_brut else ""
        os_libelle = _nettoyer_libelle_os(os_libelle_brut) if os_libelle_brut else ""
        activite_libelle = texte(_cellule(ws, carte, ligne, COL_ACTIVITE))
        indicateur_libelle = texte(_cellule(ws, carte, ligne, COL_INDICATEUR))
        if not any([og_libelle, os_libelle, activite_libelle, indicateur_libelle]):
            continue

        code_og_tech = texte(_cellule(ws, carte, ligne, colonnes_techniques["og"])) if colonnes_techniques["og"] else ""
        code_os_tech = texte(_cellule(ws, carte, ligne, colonnes_techniques["os"])) if colonnes_techniques["os"] else ""
        code_act_tech = texte(_cellule(ws, carte, ligne, colonnes_techniques["activite"])) if colonnes_techniques["activite"] else ""
        code_ind_tech = texte(_cellule(ws, carte, ligne, colonnes_techniques["indicateur"])) if colonnes_techniques["indicateur"] else ""

        if og_libelle:
            if og_libelle != dernier_og_libelle:
                compteur_og += 1
                dernier_og_libelle = og_libelle
                dernier_og_code = code_og_tech or _extraire_code_og(og_libelle_brut) or f"OG{compteur_og}"
                dernier_os_code = ""
                dernier_os_libelle = ""
                derniere_activite = None
                if dernier_og_code in codes_og:
                    resultat.erreurs.append(f"Ligne {ligne} : code d'objectif global en doublon ({dernier_og_code}).")
                codes_og.add(dernier_og_code)
        if not dernier_og_code:
            resultat.erreurs.append(f"Ligne {ligne} : objectif global manquant.")
            continue

        if os_libelle:
            if os_libelle != dernier_os_libelle:
                compteurs_os[dernier_og_code] += 1
                dernier_os_libelle = os_libelle
                dernier_os_code = (
                    code_os_tech
                    or _extraire_code_os(os_libelle_brut)
                    or f"OS{dernier_og_code[2:]}.{compteurs_os[dernier_og_code]}"
                )
                derniere_activite = None
                if (dernier_og_code, dernier_os_code) in codes_os:
                    resultat.erreurs.append(f"Ligne {ligne} : code d'objectif spécifique en doublon ({dernier_os_code}).")
                codes_os.add((dernier_og_code, dernier_os_code))
        if not dernier_os_code:
            resultat.erreurs.append(f"Ligne {ligne} : objectif spécifique manquant.")
            continue

        nouvelle_activite = False
        if activite_libelle:
            compteurs_activite[dernier_os_code] += 1
            suffixe_os = dernier_os_code[2:] if dernier_os_code.startswith("OS") else dernier_os_code
            code_activite = code_act_tech or f"A{suffixe_os}.{compteurs_activite[dernier_os_code]}"
            if (dernier_og_code, dernier_os_code, code_activite) in codes_activite:
                resultat.erreurs.append(f"Ligne {ligne} : code d'activité en doublon ({code_activite}).")
            codes_activite.add((dernier_og_code, dernier_os_code, code_activite))
            compteurs_indicateur[code_activite] = 0
            nouvelle_activite = True
            entites = texte(_cellule(ws, carte, ligne, COL_ENTITES))
            impact = texte(_cellule(ws, carte, ligne, COL_IMPACT))
            budget_montant = None
            budget_devise = ""
            etat = ptf = autres = Decimal("0")
            try:
                budget_montant, budget_devise = parse_montant(
                    _cellule(ws, carte, ligne, COL_BUDGET), devise_obligatoire=True
                )
            except ValueError as exc:
                resultat.erreurs.append(f"Ligne {ligne} : budget estimatif invalide ({exc}).")
            for nom, colonne in (("État", COL_ETAT), ("PTF", COL_PTF), ("Autres", COL_AUTRES)):
                try:
                    montant, _ = parse_montant(
                        _cellule(ws, carte, ligne, colonne), devise_attendue="MGA"
                    )
                    montant = montant or Decimal("0")
                except ValueError as exc:
                    resultat.erreurs.append(f"Ligne {ligne} : financement {nom} invalide ({exc}).")
                    montant = Decimal("0")
                if nom == "État":
                    etat = montant
                elif nom == "PTF":
                    ptf = montant
                else:
                    autres = montant
            derniere_activite = {
                "code": code_activite,
                "libelle": activite_libelle,
                "entites": entites,
                "impact": impact,
                "budget_montant": budget_montant,
                "budget_devise": budget_devise or ("MGA" if (etat or ptf or autres) else ""),
                "etat": etat,
                "ptf": ptf,
                "autres": autres,
            }
        else:
            if not derniere_activite:
                if indicateur_libelle:
                    resultat.erreurs.append(f"Ligne {ligne} : indicateur sans activité.")
                continue
            if og_libelle or os_libelle:
                resultat.erreurs.append(f"Ligne {ligne} : activité manquante pour ce nouvel objectif.")
                continue

        activite = derniere_activite
        cible_annuelle = None
        cible_t1 = cible_t2 = cible_t3 = cible_t4 = None
        if indicateur_libelle:
            compteurs_indicateur[activite["code"]] += 1
            suffixe_activite = activite["code"][1:] if activite["code"].startswith("A") else activite["code"]
            code_indicateur = (
                code_ind_tech
                or f"I{suffixe_activite}.{compteurs_indicateur[activite['code']]}"
            )
            cle_indicateur_parse = (
                dernier_og_code,
                dernier_os_code,
                activite["code"],
                code_indicateur,
            )
            if cle_indicateur_parse in codes_indicateur:
                resultat.erreurs.append(f"Ligne {ligne} : code d'indicateur en doublon ({code_indicateur}).")
            codes_indicateur.add(cle_indicateur_parse)
            try:
                cible_annuelle = parse_cible(_cellule(ws, carte, ligne, COL_CIBLE))
                cible_t1 = parse_cible(_cellule(ws, carte, ligne, COL_T1))
                cible_t2 = parse_cible(_cellule(ws, carte, ligne, COL_T2))
                cible_t3 = parse_cible(_cellule(ws, carte, ligne, COL_T3))
                cible_t4 = parse_cible(_cellule(ws, carte, ligne, COL_T4))
            except ValueError as exc:
                resultat.erreurs.append(f"Ligne {ligne} : cible invalide ({exc}).")
            for nom, valeur in (
                ("annuelle", cible_annuelle),
                ("T1", cible_t1),
                ("T2", cible_t2),
                ("T3", cible_t3),
                ("T4", cible_t4),
            ):
                if valeur is not None and valeur < 0:
                    resultat.erreurs.append(f"Ligne {ligne} : cible {nom} négative.")
            if cible_annuelle is None or cible_annuelle <= 0:
                resultat.avertissements.append(
                    f"Ligne {ligne} : indicateur « {indicateur_libelle} » sans cible annuelle valide ; il sera non mesurable."
                )
            trimestres = [cible_t1, cible_t2, cible_t3, cible_t4]
            if any(valeur is not None for valeur in trimestres) and cible_annuelle is not None:
                somme = sum((valeur or Decimal("0") for valeur in trimestres), Decimal("0"))
                if somme != cible_annuelle:
                    resultat.avertissements.append(
                        f"Ligne {ligne} : la somme T1-T4 ({somme}) diffère de la cible annuelle ({cible_annuelle})."
                    )
            indicateur_code = code_indicateur
            indicateur_lib = indicateur_libelle
            baseline = texte(_cellule(ws, carte, ligne, COL_BASELINE))
        else:
            if nouvelle_activite and any(
                texte(_cellule(ws, carte, ligne, colonne))
                for colonne in (COL_BASELINE, COL_CIBLE, COL_T1, COL_T2, COL_T3, COL_T4)
            ):
                resultat.avertissements.append(
                    f"Ligne {ligne} : valeurs de cible ignorées car aucun indicateur n'est renseigné."
                )
            indicateur_code = ""
            indicateur_lib = ""
            baseline = ""

        resultat.lignes.append(
            LigneImport(
                ligne_excel=ligne,
                og_code=dernier_og_code,
                og_libelle=dernier_og_libelle,
                os_code=dernier_os_code,
                os_libelle=dernier_os_libelle,
                activite_code=activite["code"],
                activite_libelle=activite["libelle"],
                entites=activite["entites"],
                impact=activite["impact"],
                indicateur_code=indicateur_code,
                indicateur_libelle=indicateur_lib,
                baseline=baseline,
                cible_annuelle=cible_annuelle,
                cible_t1=cible_t1,
                cible_t2=cible_t2,
                cible_t3=cible_t3,
                cible_t4=cible_t4,
                budget_montant=activite["budget_montant"] if nouvelle_activite else None,
                budget_devise=activite["budget_devise"] if nouvelle_activite else "",
                financement_etat=activite["etat"] if nouvelle_activite else Decimal("0"),
                financement_ptf=activite["ptf"] if nouvelle_activite else Decimal("0"),
                financement_autres=activite["autres"] if nouvelle_activite else Decimal("0"),
                nouvelle_activite=nouvelle_activite,
            )
        )

    if not resultat.lignes:
        resultat.erreurs.append("Aucune activité exploitable n'a été trouvée dans le canevas.")
    if resultat.codes_techniques_presents:
        activites_sans_code = [
            ligne.ligne_excel
            for ligne in resultat.lignes
            if ligne.nouvelle_activite and not ligne.activite_code
        ]
        if activites_sans_code:
            resultat.avertissements.append(
                "Certaines lignes n'ont pas de code d'activité technique ; la mise à jour peut créer des doublons."
            )
    return resultat


def appliquer(resultat, service, exercice, mode, utilisateur=None):
    """Applique un ParseResult dans une transaction unique."""
    if resultat.erreurs:
        raise ImportErreur(
            "Le fichier contient des erreurs bloquantes : aucune donnée n'a été enregistrée."
        )
    if exercice.est_cloture:
        raise ImportErreur(
            f"L'exercice {exercice.annee} est clôturé : aucune écriture n'est possible."
        )
    plan_existe = ObjectifGlobal.objects.filter(exercice=exercice, service=service).exists()
    if mode == "creation" and plan_existe:
        raise ImportErreur("Un plan existe déjà pour ce service et cette année : choisissez la mise à jour ou le remplacement.")
    if mode == "mise_a_jour" and plan_existe and not resultat.codes_techniques_presents:
        raise ImportErreur(
            "Le fichier ne contient pas les codes techniques de l'export : la mise à jour est impossible. "
            "Utilisez un export récent ou le mode remplacement."
        )
    if mode == "remplacement" and plan_existe:
        # La suppression est volontairement dans la transaction : une erreur
        # ultérieure annule aussi la suppression.
        ObjectifGlobal.objects.filter(exercice=exercice, service=service).delete()
    if mode == "mise_a_jour" and not plan_existe:
        mode = "creation"

    compteurs = {
        "objectifs_globaux_crees": 0,
        "objectifs_globaux_mis_a_jour": 0,
        "objectifs_specifiques_crees": 0,
        "objectifs_specifiques_mis_a_jour": 0,
        "activites_creees": 0,
        "activites_mises_a_jour": 0,
        "indicateurs_crees": 0,
        "indicateurs_mis_a_jour": 0,
        "budgets_enregistres": 0,
    }
    caches_og = {}
    caches_os = {}
    caches_activite = {}
    ordre_og = 0
    ordre_os = defaultdict(int)
    ordre_activite = defaultdict(int)
    ordre_indicateur = defaultdict(int)

    from django.db import transaction

    with transaction.atomic():
        for ligne in resultat.lignes:
            if ligne.og_code not in caches_og:
                ordre_og += 1
                objectif, cree = ObjectifGlobal.objects.update_or_create(
                    exercice=exercice,
                    service=service,
                    code=ligne.og_code,
                    defaults={"libelle": ligne.og_libelle, "ordre": ordre_og},
                )
                caches_og[ligne.og_code] = objectif
                compteurs["objectifs_globaux_crees" if cree else "objectifs_globaux_mis_a_jour"] += 1
            objectif = caches_og[ligne.og_code]

            cle_os = (ligne.og_code, ligne.os_code)
            if cle_os not in caches_os:
                ordre_os[ligne.og_code] += 1
                objectif_specifique, cree = ObjectifSpecifique.objects.update_or_create(
                    objectif_global=objectif,
                    code=ligne.os_code,
                    defaults={"libelle": ligne.os_libelle, "ordre": ordre_os[ligne.og_code]},
                )
                caches_os[cle_os] = objectif_specifique
                compteurs["objectifs_specifiques_crees" if cree else "objectifs_specifiques_mis_a_jour"] += 1
            objectif_specifique = caches_os[cle_os]

            cle_activite = (ligne.og_code, ligne.os_code, ligne.activite_code)
            if cle_activite not in caches_activite:
                ordre_activite[(ligne.og_code, ligne.os_code)] += 1
                activite, cree = Activite.objects.update_or_create(
                    objectif_specifique=objectif_specifique,
                    code=ligne.activite_code,
                    defaults={
                        "libelle": ligne.activite_libelle,
                        "entites_impliquees": ligne.entites,
                        "impact_socio_economique": ligne.impact,
                        "ordre": ordre_activite[(ligne.og_code, ligne.os_code)],
                    },
                )
                caches_activite[cle_activite] = activite
                compteurs["activites_creees" if cree else "activites_mises_a_jour"] += 1
            activite = caches_activite[cle_activite]

            if ligne.nouvelle_activite:
                if (
                    ligne.budget_montant is None
                    and not ligne.financement_etat
                    and not ligne.financement_ptf
                    and not ligne.financement_autres
                ):
                    Budget.objects.filter(activite=activite).delete()
                else:
                    Budget.objects.update_or_create(
                        activite=activite,
                        defaults={
                            "montant_estime": ligne.budget_montant,
                            "devise": ligne.budget_devise or "MGA",
                            "financement_etat": ligne.financement_etat,
                            "financement_ptf": ligne.financement_ptf,
                            "financement_autres": ligne.financement_autres,
                        },
                    )
                    compteurs["budgets_enregistres"] += 1

            if ligne.indicateur_code:
                cle_indicateur = (ligne.og_code, ligne.os_code, ligne.activite_code)
                ordre_indicateur[cle_indicateur] += 1
                _, cree = Indicateur.objects.update_or_create(
                    activite=activite,
                    code=ligne.indicateur_code,
                    defaults={
                        "libelle": ligne.indicateur_libelle,
                        "baseline": ligne.baseline,
                        "unite_mesure": ligne.unite,
                        "cible_annuelle": ligne.cible_annuelle or Decimal("0"),
                        "cible_t1": ligne.cible_t1,
                        "cible_t2": ligne.cible_t2,
                        "cible_t3": ligne.cible_t3,
                        "cible_t4": ligne.cible_t4,
                        "ordre": ordre_indicateur[cle_indicateur],
                    },
                )
                compteurs["indicateurs_crees" if cree else "indicateurs_mis_a_jour"] += 1

        compteurs["mode"] = mode
        if utilisateur is not None:
            AuditLog.objects.create(
                utilisateur=utilisateur,
                action="import",
                entite="plan",
                entite_id=f"{service.code}-{exercice.annee}",
                apres=compteurs,
            )
    return compteurs


def resoudre_service(resultat):
    if resultat.service_code:
        service = Service.objects.filter(code__iexact=resultat.service_code).first()
        if service:
            return service
    if resultat.service_nom:
        service = Service.objects.filter(nom__iexact=resultat.service_nom).first()
        if service:
            return service
    return None


def resoudre_exercice(resultat):
    if resultat.annee is None:
        return None
    return Exercice.objects.filter(annee=resultat.annee).first()

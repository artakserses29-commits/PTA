"""Jeu de démonstration : structure, comptes, plans et réalisations.

Usage :
    python manage.py seed_demo
    python manage.py seed_demo --reset
"""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from organisation.models import Direction, Service
from pta.models import Activite, Budget, Exercice, Indicateur, ObjectifGlobal, ObjectifSpecifique
from suivi.models import Realisation

User = get_user_model()


PLAN_SMO = [
    {
        "code": "OG1",
        "libelle": "Fournir une station météorologique synoptique automatique par district",
        "objectifs": [
            {
                "code": "OS1.1",
                "libelle": "Renforcer les systèmes de surveillance hydrométéorologiques et d'alerte précoce",
                "activites": [
                    {
                        "libelle": "Acquisition et installation des stations automatiques synoptiques de surface",
                        "entites": "BM/DGM",
                        "impact": "Informations climatiques disponibles comme outils d'aide à la décision",
                        "statut": Activite.Statut.EN_COURS,
                        "trimestre": 3,
                        "baseline": 23,
                        "cible_annuelle": 3,
                        "indicateur": {
                            "code": "I1.1.1.1",
                            "libelle": "Nombre des stations",
                            "baseline": "23",
                            "cible": Decimal("3"),
                        },
                        "budget": {
                            "montant": Decimal("737100.00"),
                            "devise": "USD",
                            "etat": Decimal("0"),
                            "ptf": Decimal("3464370000"),
                            "autres": Decimal("0"),
                        },
                        "realisations": {1: Decimal("1"), 2: Decimal("0"), 3: Decimal("1"), 4: Decimal("0")},
                    },
                    {
                        "libelle": "Installation d'un radar doppler band S",
                        "entites": "DGM",
                        "impact": "Réduction de la vulnérabilité socio-économique face à la variabilité du climat",
                        "statut": Activite.Statut.EN_COURS,
                        "trimestre": 4,
                        "baseline": 0,
                        "cible_annuelle": 1,
                        "indicateur": {
                            "code": "I1.1.2.1",
                            "libelle": "Nombre de radars installés",
                            "baseline": "0",
                            "cible": Decimal("1"),
                        },
                        "budget": {
                            "montant": Decimal("3300000.00"),
                            "devise": "USD",
                            "etat": Decimal("0"),
                            "ptf": Decimal("15510000000"),
                            "autres": Decimal("0"),
                        },
                        "realisations": {},
                    },
                ],
            },
            {
                "code": "OS1.2",
                "libelle": "Conformiser le réseau d'observation aux exigences GBON",
                "activites": [
                    {
                        "libelle": "Installation des 2 nouvelles stations GBON du projet SOFF/WMO",
                        "entites": "SOFF/DGM",
                        "impact": "Modèles de prévisions améliorés",
                        "statut": Activite.Statut.TERMINE,
                        "trimestre": 1,
                        "baseline": 23,
                        "cible_annuelle": 1,
                        "indicateur": {
                            "code": "I1.2.1.1",
                            "libelle": "Nombre des stations",
                            "baseline": "23",
                            "cible": Decimal("1"),
                        },
                        "budget": {
                            "montant": Decimal("118192.43"),
                            "devise": "USD",
                            "etat": Decimal("0"),
                            "ptf": Decimal("555504421"),
                            "autres": Decimal("0"),
                        },
                        "realisations": {1: Decimal("1")},
                    },
                    {
                        "libelle": "Upgrade des stations existantes de la DGM",
                        "entites": "DGM",
                        "impact": "Protection des biens et services et de la vie humaine",
                        "statut": Activite.Statut.ANNULE,
                        "baseline": 14,
                        "cible_annuelle": 3,
                        "indicateur": {
                            "code": "I1.2.2.1",
                            "libelle": "Nombre des stations",
                            "baseline": "14",
                            "cible": Decimal("3"),
                        },
                        "budget": {
                            "montant": Decimal("199800.00"),
                            "devise": "USD",
                            "etat": Decimal("0"),
                            "ptf": Decimal("939060000"),
                            "autres": Decimal("0"),
                        },
                        "realisations": {},
                    },
                ],
            },
        ],
    },
    {
        "code": "OG2",
        "libelle": "Doter une station météorologique aéronautique automatique par aérodrome",
        "objectifs": [
            {
                "code": "OS2.1",
                "libelle": "Acquérir des stations automatiques pour la certification des stations aéronautiques",
                "activites": [
                    {
                        "libelle": "Installations des stations aéronautiques du projet HYDROMET COI",
                        "entites": "HYDROMET/DGM",
                        "impact": "Données météorologiques disponibles pour les activités de production",
                        "statut": Activite.Statut.EN_COURS,
                        "trimestre": 4,
                        "baseline": 0,
                        "cible_annuelle": 2,
                        "indicateur": {
                            "code": "I2.1.1.1",
                            "libelle": "Nombre des stations",
                            "baseline": "0",
                            "cible": Decimal("2"),
                        },
                        "budget": {
                            "montant": Decimal("3000000.00"),
                            "devise": "USD",
                            "etat": Decimal("0"),
                            "ptf": Decimal("14100000000"),
                            "autres": Decimal("0"),
                        },
                        "realisations": {1: Decimal("1"), 2: Decimal("0"), 3: Decimal("0"), 4: Decimal("0")},
                    }
                ],
            }
        ],
    },
    {
        "code": "OG3",
        "libelle": "Doter le pays de stations hydrologiques",
        "objectifs": [
            {
                "code": "OS2.3",
                "libelle": "Renforcer le SAP de Bestiboka, Atsimo-Antsinanana, Vatovavy, Fitovinany, Fiherenana et Morondava",
                "activites": [
                    {
                        "libelle": "Acquisition et installation de stations hydrologiques",
                        "entites": "BM/DGM",
                        "impact": "Réduction des risques face aux inondations",
                        "statut": Activite.Statut.TERMINE,
                        "trimestre": 3,
                        "baseline": 26,
                        "cible_annuelle": 3,
                        "indicateur": {
                            "code": "I2.3.1.1",
                            "libelle": "Nb de stations installées",
                            "baseline": "26",
                            "cible": Decimal("3"),
                        },
                        "budget": {
                            "montant": Decimal("173030.00"),
                            "devise": "USD",
                            "etat": Decimal("0"),
                            "ptf": Decimal("813241000"),
                            "autres": Decimal("0"),
                        },
                        "realisations": {1: Decimal("1"), 2: Decimal("1"), 3: Decimal("1")},
                    }
                ],
            }
        ],
    },
]


PLAN_SCM = [
    {
        "code": "OG1",
        "libelle": "Renforcer la production climatologique et les services climatiques",
        "objectifs": [
            {
                "code": "OS1.1",
                "libelle": "Améliorer la base de données climatologiques",
                "activites": [
                    {
                        "libelle": "Numérisation des archives climatologiques",
                        "entites": "SCM/DGM",
                        "impact": "Meilleure disponibilité des séries climatiques",
                        "statut": Activite.Statut.EN_COURS,
                        "trimestre": 4,
                        "baseline": 0,
                        "cible_annuelle": 1000,
                        "indicateur": {
                            "code": "I1.1.1.1",
                            "libelle": "Nombre de documents numérisés",
                            "baseline": "0",
                            "cible": Decimal("1000"),
                        },
                        "budget": {
                            "montant": Decimal("50000000"),
                            "devise": "MGA",
                            "etat": Decimal("50000000"),
                            "ptf": Decimal("0"),
                            "autres": Decimal("0"),
                        },
                        "realisations": {1: Decimal("150"), 2: Decimal("150"), 3: Decimal("100")},
                    },
                    {
                        "libelle": "Contrôle qualité des données climatologiques",
                        "entites": "SCM/DGM",
                        "impact": "Fiabilité accrue des données diffusées",
                        "statut": Activite.Statut.TERMINE,
                        "trimestre": 2,
                        "baseline": 20,
                        "cible_annuelle": 40,
                        "indicateur": {
                            "code": "I1.1.2.1",
                            "libelle": "Nombre de stations contrôlées",
                            "baseline": "20",
                            "cible": Decimal("40"),
                        },
                        "budget": {
                            "montant": Decimal("30000000"),
                            "devise": "MGA",
                            "etat": Decimal("30000000"),
                            "ptf": Decimal("0"),
                            "autres": Decimal("0"),
                        },
                        "realisations": {1: Decimal("20"), 2: Decimal("20")},
                    },
                ],
            }
        ],
    },
    {
        "code": "OG2",
        "libelle": "Développer les services climatiques pour les usagers",
        "objectifs": [
            {
                "code": "OS2.1",
                "libelle": "Produire et diffuser des bulletins climatiques",
                "activites": [
                    {
                        "libelle": "Publication du bulletin climatique mensuel",
                        "entites": "SCM/DGM",
                        "impact": "Aide à la décision pour les secteurs sensibles au climat",
                        "statut": Activite.Statut.EN_COURS,
                        "trimestre": 4,
                        "baseline": 0,
                        "cible_annuelle": 12,
                        "indicateur": {
                            "code": "I2.1.1.1",
                            "libelle": "Nombre de bulletins publiés",
                            "baseline": "0",
                            "cible": Decimal("12"),
                        },
                        "budget": {
                            "montant": Decimal("12000000"),
                            "devise": "MGA",
                            "etat": Decimal("0"),
                            "ptf": Decimal("0"),
                            "autres": Decimal("12000000"),
                        },
                        "realisations": {1: Decimal("3"), 2: Decimal("3"), 3: Decimal("2"), 4: Decimal("2")},
                    }
                ],
            }
        ],
    },
]


class Command(BaseCommand):
    help = "Crée la structure, les comptes et les données de démonstration du PTA."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Supprime et recrée les plans de démonstration SMO et SCM pour 2025.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        direction, _ = Direction.objects.get_or_create(
            code="DGM",
            defaults={"nom": "Direction Générale de la Météorologie"},
        )
        smo, _ = Service.objects.get_or_create(
            code="SMO",
            defaults={"direction": direction, "nom": "Météorologie Opérationnelle"},
        )
        scm, _ = Service.objects.get_or_create(
            code="SCM",
            defaults={"direction": direction, "nom": "Climatologie et Modélisation"},
        )
        shs, _ = Service.objects.get_or_create(
            code="SHS",
            defaults={"direction": direction, "nom": "Hydrologie et Surveillance"},
        )
        for service in (smo, scm, shs):
            service.direction = direction
            service.actif = True
            service.save(update_fields=["direction", "actif"])

        exercice, _ = Exercice.objects.get_or_create(
            annee=2025,
            defaults={"statut": Exercice.Statut.OUVERT, "courant": True},
        )
        exercice.statut = Exercice.Statut.OUVERT
        exercice.courant = True
        exercice.save()

        self._creer_compte("admin", "admin123", User.Role.ADMIN, None, "Administrateur technique", superuser=True)
        self._creer_compte("directeur", "directeur123", User.Role.DIRECTEUR, None, "Directeur Général")
        self._creer_compte("smo", "smo123", User.Role.CHEF_SERVICE, smo, "Chef de service SMO")
        self._creer_compte("scm", "scm123", User.Role.CHEF_SERVICE, scm, "Chef de service SCM")
        self._creer_compte("shs", "shs123", User.Role.CHEF_SERVICE, shs, "Chef de service SHS")

        if options["reset"]:
            ObjectifGlobal.objects.filter(exercice=exercice, service__in=[smo, scm]).delete()
            self.stdout.write(self.style.WARNING("Plans SMO et SCM supprimés (--reset)."))

        for service, plan in ((smo, PLAN_SMO), (scm, PLAN_SCM)):
            if ObjectifGlobal.objects.filter(exercice=exercice, service=service).exists():
                self.stdout.write(f"Plan {service.code} déjà présent : conservé.")
                continue
            self._creer_plan(exercice, service, plan)
            self.stdout.write(self.style.SUCCESS(f"Plan {service.code} créé."))

        self.stdout.write(self.style.SUCCESS("Jeu de démonstration prêt."))
        self.stdout.write(
            "Comptes : admin/admin123, directeur/directeur123, "
            "smo/smo123, scm/scm123, shs/shs123"
        )

    def _creer_compte(self, username, mot_de_passe, role, service, nom_complet, superuser=False):
        utilisateur, cree = User.objects.get_or_create(username=username)
        utilisateur.role = role
        utilisateur.service = service
        utilisateur.nom_complet = nom_complet
        utilisateur.is_staff = superuser
        utilisateur.is_superuser = superuser
        utilisateur.is_active = True
        if cree or not utilisateur.check_password(mot_de_passe):
            utilisateur.set_password(mot_de_passe)
        utilisateur.save()

    def _creer_plan(self, exercice, service, plan):
        for ordre_og, donnees_og in enumerate(plan, start=1):
            objectif = ObjectifGlobal.objects.create(
                exercice=exercice,
                service=service,
                code=donnees_og["code"],
                libelle=donnees_og["libelle"],
                ordre=ordre_og,
            )
            for ordre_os, donnees_os in enumerate(donnees_og["objectifs"], start=1):
                objectif_specifique = ObjectifSpecifique.objects.create(
                    objectif_global=objectif,
                    code=donnees_os["code"],
                    libelle=donnees_os["libelle"],
                    ordre=ordre_os,
                )
                for ordre_activite, donnees_activite in enumerate(donnees_os["activites"], start=1):
                    activite = Activite.objects.create(
                        objectif_specifique=objectif_specifique,
                        libelle=donnees_activite["libelle"],
                        entites_impliquees=donnees_activite.get("entites", ""),
                        impact_socio_economique=donnees_activite.get("impact", ""),
                        statut=donnees_activite.get("statut", Activite.Statut.EN_COURS),
                        trimestre=donnees_activite.get("trimestre"),
                        baseline=donnees_activite.get("baseline", 0),
                        cible_annuelle=donnees_activite.get("cible_annuelle", 0),
                        ordre=ordre_activite,
                    )
                    donnees_indicateur = donnees_activite["indicateur"]
                    indicateur = Indicateur.objects.create(
                        activite=activite,
                        code=donnees_indicateur["code"],
                        libelle=donnees_indicateur["libelle"],
                        baseline=donnees_indicateur.get("baseline", ""),
                        cible_annuelle=donnees_indicateur["cible"],
                    )
                    donnees_budget = donnees_activite.get("budget")
                    if donnees_budget:
                        Budget.objects.create(
                            activite=activite,
                            montant_estime=donnees_budget["montant"],
                            devise=donnees_budget["devise"],
                            financement_etat=donnees_budget["etat"],
                            financement_ptf=donnees_budget["ptf"],
                            financement_autres=donnees_budget["autres"],
                        )
                    else:
                        Budget.objects.create(activite=activite)
                    for trimestre, valeur in donnees_activite.get("realisations", {}).items():
                        Realisation.objects.create(
                            indicateur=indicateur,
                            trimestre=trimestre,
                            valeur=valeur,
                        )

# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Trois rôles métier, traités avec une attention équilibrée dans les décisions d'interface :

- **Chef de service** (un compte par service) : saisit le plan de travail annuel,
  les réalisations trimestrielles et importe le canevas Excel officiel.
- **Directeur** : consulte une synthèse consolidée en lecture seule.
- **Administrateur métier** : gère la structure, les comptes, les exercices, le
  journal d'audit et l'historique des imports.

Chaque utilisateur connecté peut changer son mot de passe ; un guide utilisateur
intégré est accessible depuis l'application.

## Product Purpose

Prototype Django de suivi du Plan de Travail Annuel (PTA) de la Direction
Générale de la Météorologie (DGM) de Madagascar. Chaque service saisit son plan
et ses réalisations trimestrielles ; la direction consulte une synthèse
consolidée ; l'administration gère la structure, les comptes et la clôture des
exercices. Le produit sert aujourd'hui de prototype de stage et a vocation à
devenir un outil réellement déployé à la DGM. La réussite est une saisie fiable
et traçable du PTA, consultable par la direction sans ressaisie.

## Positioning

Un suivi du PTA construit autour du canevas Excel officiel : import avec aperçu
avant écriture et tout ou rien, export du canevas, de la feuille Suivi, de la
feuille Références et d'un classeur consolidé pour la direction. Le back-office
métier est intégré à l'interface (et non livré tel quel par l'admin Django),
avec cycle de vie complet des comptes, garde-fous de désactivation, confirmation
forte avant suppression d'un exercice et journal d'audit détaillé avant/après.

## Operating Context

- Plans de travail structurés en objectifs globaux, objectifs spécifiques,
  activités (baseline, cible annuelle, trimestre prévisionnel), indicateurs,
  budget prévisionnel et financements.
- Suivi trimestriel T1 à T4, corrigeable jusqu'à la clôture annuelle, avec
  commentaires et taux de réalisation plafonné à 100 %.
- Statuts : en cours, terminé, annulé ; indicateurs de taux, d'écart à la cible
  cumulée et de budgets par devise.
- Canevas Excel officiel d'un service : détection du service et de l'année,
  modes création, mise à jour et remplacement ; colonnes techniques masquées
  permettant un réimport en mise à jour sans duplication.
- Back-office à `/administration/` ; interface technique Django à `/admin/`
  pour les superusers, avec un lien discret depuis l'administration.
- Guide utilisateur intégré à `/guide/` ; sonde de santé à `/healthz/`.

## Capabilities and Constraints

- Les cibles T1 à T4 sont des incréments trimestriels ; si les quatre colonnes
  sont vides, la cible annuelle est répartie à 25 % par trimestre.
- Les montants estimatifs restent dans leur devise ; les financements État, PTF
  et Autres sont exprimés en Ariary et ne sont jamais additionnés à une autre
  devise.
- Un seul compte par service : le journal d'audit identifie le service, pas
  l'agent.
- Pas de workflow de validation hiérarchique ni de pièces jointes.
- Un taux calculé sur une cible annuelle nulle rend l'indicateur non mesurable.
- Le service et l'exercice doivent exister et être ouverts avant l'import ;
  une erreur bloquante empêche toute écriture.
- Identité visuelle et nomenclature de la DGM à préserver dans toute évolution.

## Brand Commitments

- Nom du produit : **PTA Météo Madagascar** ; organisation : **Direction
  Générale de la Météorologie, Madagascar**.
- Identité institutionnelle DGM existante (couleurs, nomenclature, logo
  officiel de la météorologie malgache) à conserver ; toute future évolution
  est du polish et non un redesign.
- Voix confirmée : textes d'interface administratifs et factuels — phrases
  sobres et précises, sans marketing ni emphase.
- Langue de l'interface : français.
- Aucun élément d'identité manquant signalé : les ressources nécessaires sont
  disponibles.

## Evidence on Hand

- Spécification fonctionnelle et règles métier : `README.md` à la racine.
- Cahier des charges et cadre de rapport : `CANEVAS L3-M2 ENI.docx`.
- Rapport de stage provisoire : `rapport/RAPPORT_PTA_METEO_v0.1_provisoire.docx`.
- Livrable de modélisation : `visual_paradigm/diagram.vpp` (29 diagrammes) et
  ses sources PlantUML dans `visual_paradigm/sources/`.
- Comptes de démonstration et jeu de données : `python manage.py seed_demo`
  (exercice 2025 rempli ; service SHS volontairement sans plan).
- Suite de tests : 105 tests Django couvrant calculs KPI, permissions, saisie,
  import/export et back-office.
- Aucun logo ENI manquant à générer ; le logo DGM officiel est disponible.

## Product Principles

1. **Fidélité au canevas officiel** — le classeur Excel reste la source de
   vérité ; import et export préservent les données et les colonnes techniques.
2. **Traçabilité avant commodité** — journal d'audit, comptes jamais supprimés
   et clôture d'exercice priment sur la rapidité des opérations sensibles.
3. **Saisie fiable, relecture facile** — la saisie trimestrielle est corrigeable
   et la synthèse de direction est consolidée et libre de ressaisie.
4. **Identité DGM constante** — l'interface parle la langue et suit les codes de
   l'institution, sur tous les écrans et pour tous les rôles.
5. **Robustesse métier** — règles de devise, de cible et de clôture appliquées
   uniformément, avec des états d'erreur explicites.

## Accessibility & Inclusion

Conformité IHM visée : navigation clavier et focus visible, contrastes lisibles,
libellés et messages explicites, états vides informatifs, comportement responsive
sur les écrans étroits. Ces exigences ont été appliquées lors des passes
d'amélioration de l'interface et doivent être maintenues.

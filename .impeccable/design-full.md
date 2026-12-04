---
name: PTA Météo Madagascar
description: Suivi du Plan de Travail Annuel de la Direction Générale de la Météorologie — interface web sobre, lisible et traçable.
colors:
  institutionnel-bleu: "#1f4e79"
  institutionnel-bleu-fonce: "#163b5c"
  institutionnel-bleu-moyen: "#2a6a9e"
  bleu-pale: "#eaf1f8"
  operationnel-vert: "#18794e"
  vert-pale: "#e8f6ee"
  alerte-rouge: "#b02a37"
  rouge-pale: "#fbeaea"
  attention-orange: "#b54708"
  orange-pale: "#fef3e7"
  jaune-notation: "#f0c000"
  fond: "#f5f7fa"
  surface: "#ffffff"
  surface-2: "#f8fafc"
  texte: "#1f2937"
  texte-doux: "#475467"
  mute: "#667085"
  bordure: "#e4e7ec"
  bordure-forte: "#d0d5dd"
typography:
  display:
    fontFamily: "Segoe UI, system-ui, -apple-system, Helvetica Neue, Arial, sans-serif"
    fontSize: "1.9rem"
    fontWeight: 700
    lineHeight: 1.05
    letterSpacing: "-0.035em"
  title:
    fontFamily: "Segoe UI, system-ui, -apple-system, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.93rem"
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  body:
    fontFamily: "Segoe UI, system-ui, -apple-system, Helvetica Neue, Arial, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "Segoe UI, system-ui, -apple-system, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    letterSpacing: "0.01em"
rounded:
  sm: "9px"
  md: "14px"
  action: "7px"
  pilule: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.institutionnel-bleu}"
    textColor: "{colors.surface}"
    rounded: "{rounded.sm}"
    padding: "0.5rem 0.85rem"
  button-primary-hover:
    backgroundColor: "{colors.institutionnel-bleu-fonce}"
    textColor: "{colors.surface}"
    rounded: "{rounded.sm}"
    padding: "0.5rem 0.85rem"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.texte}"
    rounded: "{rounded.md}"
    padding: "1.1rem"
  nav-link-active:
    backgroundColor: "{colors.bleu-pale}"
    textColor: "{colors.institutionnel-bleu}"
    rounded: "{rounded.sm}"
    padding: "0.55rem 0.65rem"
---

# Design System: PTA Météo Madagascar

## Overview

**Creative North Star: "Le Tableau de bord institutionnel"**

Ce système est un outil de pilotage, pas une vitrine. Il emprunte au tableau de
bord institutionnel sa retenue, sa précision et son autorité calme : chaque
écran sert une décision — saisir une réalisation, vérifier un écart, appliquer
un import, consulter une synthèse. L'ambition visuelle est la clarté, jamais
l'expression. Le bleu de la DGM et la structuration en cartes et indicateurs
donnent le cadre ; les états et les statuts portent l'information.

L'interface est dense mais respirable (fond clair, surfaces blanches, filets de
bordure discrets). Les couleurs sont claires et fonctionnelles : elles
qualifient un état ou une action, elles ne décorent pas. Les composants sont
précis et retenus : coins modérément arrondis, ombres presque imperceptibles au
repos, transitions courtes, focus franc. Aucun effet de verre dépoli, aucun
dégradé décoratif, aucune barre d'accent purement ornementale.

**Key Characteristics:**
-bleu institutionnel et aplats clairs, jamais de dégradé décoratif ;
-cartes à bordure fine et ombre ambiante quasiment invisible ;
-statuts portés par des pastilles de couleur sémantique ;
-focus visible à 3 px sur tous les éléments interactifs ;
-typographie Segoe UI, hiérarchie serrée, chiffres en `tabular-nums`.

## Colors

Palette claire et fonctionnelle : chaque couleur a un rôle d'état ou
d'organisation, jamais un rôle décoratif.

### Primary

-**Bleu institutionnel DGM** (#1f4e79) : couleur d'identité et d'action.
Liens, bouton primaire, en-têtes de navigation active, titre de la page de
connexion. C'est le seul accent qui « représente » l'institution.

### Secondary

-**Bleu moyen** (#2a6a9e) : renfort d'accessibilité du bleu institutionnel
pour les anneaux de focus ; suffisamment contraste sur blanc.
-**Bleu pâle** (#eaf1f8) : fond de l'élément de navigation actif et surfaces
d'accent très légères.

### Tertiary

-**Vert opérationnel** (#18794e) : statut « terminé » et confirmations.
-**Rouge d'alerte** (#b02a37) : statut « en retard », suppressions, erreurs.
-**Orange d'attention** (#b54708) : avertissements.
-**Jaune de notation** (#f0c000) : surlignage editorial, hors états.

### Neutral

-**Fond** (#f5f7fa) : toile de fond de l'application.
-**Surface** (#ffffff) : cartes, tableaux, champs, barres collantes opaques.
-**Surface secondaire** (#f8fafc) : survol et zones secondaires.
-**Texte** (#1f2937), **texte doux** (#475467), **mute** (#667085) :
hiérarchie de lecture ; le mute est le plancher des textes secondaires.
-**Bordure** (#e4e7ec), **bordure forte** (#d0d5dd) : filets et séparateurs.

### Named Rules

**La règle du statut, pas de la décor.** Une couleur saturationnée n'apparaît
que pour qualifier un état ou une action ; jamais comme simple accent visuel.

**La règle du contraste minimal.** Les textes secondaires utilisent au minimum
`--muted` (#667085) ; aucune couleur plus pale ne porte du texte.

## Typography

**Display Font :** Segoe UI (system-ui, -apple-system, Helvetica Neue, Arial,
sans-serif)
**Body Font :** Segoe UI (même pile)
**Label/Mono Font :** aucun ; les chiffres utilisent `font-variant-numeric:
tabular-nums`.

**Character :** une pile système sans-serif, neutre et lisible, sans personnalité
démonstrative. La hiérarchie vient du poids et de la taille, jamais d'un changement
de famille.

### Hierarchy

-**Display** (700, 1.9rem, 1.05) : valeur des indicateurs KPI ; chiffres
alignés en `tabular-nums`, interlettrage -0.035em.
-**Headline** (700, ~1.6rem) : titres de page dans la barre supérieure.
-**Title** (700, 0.93rem, 1.3) : titres de cartes et de sections.
-**Body** (400, 1rem, 1.55) : texte courant, tableaux, paragraphes.
-**Label** (600, 0.75–0.78rem, 0.01em) : libellés de champs, métadonnées,
textes doux. Plancher effectif : 12 px (0.75rem).

### Named Rules

**La règle du plancher à douze.** Aucun texte d'interface ne descend sous
0.75rem (12 px) ; les tailles inférieures ne sont tolérées que pour les traits
d'icônes et les filets.

## Layout

Grille d'application à barre latérale fixe de 248 px (`--largeur-sidebar`) et
contenu principal fluide. La barre supérieure porte le fil d'Ariane et le titre
de la vue ; les cartes et les KPI s'organisent en grilles qui s'adaptent en
dessous de 1199,98 px, 991,98 px, 767,98 px et 479,98 px. Sur écran étroit, la
barre latérale devient un tiroir : hors écran, elle est `inert` et ne reçoit pas
le focus ; le focus est rendu au bouton d'ouverture à la fermeture.

Le rythme vertical est celui des cartes : 1,1 rem de padding interne, 0,8 rem
entre en-tête et contenu, 1 rem pour les KPI. Les grilles KPI et de contenu
utilisent `align-items: start` : les cartes ne s'étirent pas pour combler une
ligne et ne laissent pas de vide mort. Les barres d'action collantes sont des
surfaces opaques, sans transparence.

## Elevation & Depth

Système plat par défaut, avec ombres ambiantes presque invisibles. La profondeur
vient des bordures (#e4e7ec) et de la transparence de la surface de fond, pas
d'empilements d'ombres. Deux niveaux suffisent : `--ombre`
(`0 1px 2px rgba(16,24,40,0.04)`) pour les cartes au repos, `--ombre-haute`
(`0 10px 30px rgba(16,24,40,0.10)`) pour les rares éléments détachés. Les
surfaces qui se superposent (barres collantes) sont opaques, sans `backdrop-filter`.

### Shadow Vocabulary

-**Ombre de surface** (`--ombre`) : cartes, KPI, tableaux — au repos.
-**Ombre haute** (`--ombre-haute`) : menus ouverts, panneaux détachés.

### Named Rules

**La règle plat au repos.** Aucune ombre sur un élément inerte ; l'ombre
n'apparaît qu'avec un état (survol, ouverture) ou un détachement réel.

## Shapes

Langage de forme modéré et cohérent : rayon principal 14 px (`--rayon`) pour les
cartes et KPI, rayon secondaire 9 px (`--rayon-sm`) pour boutons et éléments de
navigation, 7 px pour les boutons-icônes d'action en tableau. Les pastilles de
statut et compteurs sont en pilule (999 px) ; les avatars sont circulaires
(50 %). Les bordures sont fines (1 px) et les accents latéraux ornamentaux sont
proscrits : un état actif s'exprime par un anneau complet ou une bordure
sémantique avec teinte de fond.

## Components

### Buttons

-**Shape :** coins 9 px (`--rayon-sm`), padding 0,5 rem × 0,85 rem,
police 0,875 rem / 600, icône SVG 16 px.
-**Primary :** fond `--bleu`, texte blanc ; survol et actif `--bleu-fonce`.
-**Focus :** anneau 3 px `--bleu-moyen` avec 2 px d'offset, sans double halo.
-**Secondary / Ghost :** variantes `btn-outline-*`, `btn-ghost` et `btn-sm`
pour les actions de tableau ; libellés courts et factuels.

### Chips et statuts

-**Style :** pastille en pilule, fond pale de la couleur sémantique
(vert pâle, rouge pâle, orange pâle), texte de la couleur forte correspondante.
-**State :** les statuts nomment un état réel (pas commencé, en cours, terminé,
en retard, annulé) ; aucun code couleur purement décoratif.

### Cards / Containers

-**Corner Style :** 14 px (`--rayon`).
-**Background :** `--surface`, bordure 1 px `--bordure`.
-**Shadow Strategy :** `--ombre` au repos, voir Elevation & Depth.
-**Internal Padding :** 1,1 rem ; en-tête séparé par 0,8 rem.

### Inputs / Fields

-**Style :** fond blanc, bordure `--bordure-forte`, rayon `--rayon-sm`,
police système.
-**Focus :** anneau 3 px `--bleu-moyen`, offset 2 px ; placeholder `--muted`.
-**Error / Disabled :** rouge d'alerte et gris `--statut-pas_commence`.

### Navigation

-**Style :** liens 0,875 rem / 500, icône 18 px, padding 0,55 × 0,65 rem,
rayon 9 px ; survol fond `--surface-2`, texte `--bleu`.
-**Active :** fond `--bleu-pale`, texte `--bleu`, poids 700, filet interne
`inset 0 0 0 1px #cfe0ef` ; `aria-current="page"` sur le lien actif.
-**Mobile :** tiroir `inert` hors écran, focus déplacé à l'ouverture et rendu
au bouton à la fermeture.

### KPI

-**Style :** carte blanche bordée, valeur 1,9 rem / 700 en chiffres
`tabular-nums`, libellé `--muted` 0,76 rem / 600, note 0,75 rem.
-**Usage :** une mesure par carte ; l'unité et le libellé restent explicites.

## Do's and Don'ts

### Do:

-**Do** utiliser `--muted` (#667085) comme couleur la plus pale portant du texte.
-**Do** placer le focus à 3 px `--bleu-moyen` avec 2 px d'offset sur tout
élément interactif, y compris les composants Bootstrap.
-**Do** qualifier chaque couleur forte par un état ou une action réels.
-**Do** conserver des surfaces opaques sur les barres collantes.
-**Do** respecter `prefers-reduced-motion` : supprimer les déplacements, garder
un retour d'état bref (120 ms).
-**Do** replier les filtres secondaires derrière « Plus de filtres » pour ne
laisser que trois décisions visibles au premier écran.

### Don't:

-**Don't** utiliser de dégradé ni de halos radiaux décoratifs sur la connexion
ou les en-têtes.
-**Don't** poser une barre d'accent latérale sur un élément de navigation, une
alerte ou une fiche d'action.
-**Don't** descendre sous 12 px pour du texte, ni laisser Bootstrap remettre
l'outline à zéro.
-**Don't** étirer les cartes d'une grille pour combler la ligne la plus haute.
-**Don't** fabriquer de logo ou de nouvel élément d'identité : utiliser les
ressources DGM existantes.
-**Don't** poser de tuile d'icône colorée au-dessus d'un libellé ou d'un KPI :
l'icône est nue ou absente, sauf si sa couleur porte un état réel.
-**Don't** transformer les en-têtes de carte en pastilles : utiliser du texte
secondaire (`--muted`, 0,78 rem).

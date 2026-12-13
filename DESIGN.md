---
name: PTA Météo Madagascar
description: Suivi du Plan de Travail Annuel de la Direction Générale de la Météorologie — interface web reprenant l'identité visuelle du site public Météo Madagascar.
colors:
  teal: "#17938a"
  teal-fonce: "#12766f"
  teal-nuit: "#0d5b56"
  teal-pale: "#e7f4f2"
  teal-fond: "#f2f9f8"
  bleu: "#009fe3"
  bleu-fonce: "#004f84"
  jaune: "#f4c910"
  rouge: "#f4170b"
  rouge-fonce: "#c9150b"
  vert: "#229b4e"
  vert-fonce: "#1c7c3f"
  texte: "#333333"
  texte-doux: "#4f4f4f"
  mute: "#6d6d6d"
  bordure: "#e8e8e8"
  fond: "#fbfbfb"
  surface: "#ffffff"
  surface-2: "#f2f9f8"
typography:
  display:
    fontFamily: "Open Sans, Segoe UI, system-ui, sans-serif"
    fontSize: "1.55rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.025em"
  title:
    fontFamily: "Open Sans, Segoe UI, system-ui, sans-serif"
    fontSize: "0.95rem"
    fontWeight: 700
    lineHeight: 1.3
  body:
    fontFamily: "Open Sans, Segoe UI, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.7
  label:
    fontFamily: "Open Sans, Segoe UI, system-ui, sans-serif"
    fontSize: "0.6875rem"
    fontWeight: 700
    letterSpacing: "0.08em"
rounded:
  sm: "8px"
  md: "10px"
  action: "8px"
  pilule: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.teal-fonce}"
    textColor: "#ffffff"
    rounded: "{rounded.action}"
    padding: "0.5rem 0.9rem"
    boxShadow: "0 4px 12px rgba(18, 118, 111, 0.2)"
  button-primary-hover:
    backgroundColor: "{colors.teal-nuit}"
    textColor: "#ffffff"
    rounded: "{rounded.action}"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.texte}"
    rounded: "{rounded.md}"
    padding: "1.25rem 1.35rem"
    boxShadow: "0 4px 16px rgba(0, 0, 0, 0.05)"
  nav-link-active:
    backgroundColor: "{colors.teal}"
    textColor: "#ffffff"
    rounded: "{rounded.action}"
    padding: "0.55rem 0.65rem"
---

# Design System: PTA Météo Madagascar

<!-- impeccable:design-map -->
Name: PTA Météo Madagascar
Colors: primary: teal #17938a; action: teal-fonce #12766f; accent: jaune #f4c910; gradient: bleu #009fe3 → bleu-fonce #004f84; neutral: fond #fbfbfb; surface #ffffff; surface-2 #f2f9f8; texte #333333 (+12 more in the sidecar)
Fonts: Open Sans 400 / 600 / 700 / 800, auto-hébergée en WOFF2
Spacing: xs 4px, sm 8px, md 12px, lg 16px, xl 24px
Radius: sm 8px, md 10px, action 8px, pilule 999px
North Star: "La continuité du site public Météo Madagascar"
Full: DESIGN.md

## Thème Météo

`static/css/registre.css` est la couche finale, chargée après `app.css`. Elle transpose l'identité du site public : fond blanc cassé `#fbfbfb`, surfaces blanches, en-tête et navigation blancs, liens de navigation teal en capitales, logo officiel, accents jaune `#f4c910`, dégradé bleu `#009fe3 → #004f84` et cartes à 10 px avec ombre douce.

La cloche de notifications reprend le style du menu utilisateur : bouton rond, badge rouge `#c9150b`, panneau blanc à ombre douce. Les groupes « Trop tard », « En retard » et « Terminé » utilisent les couleurs sémantiques des statuts ; le badge compte toutes les notifications non lues, y compris les activités terminées. Un clic marque l'activité comme lue et ouvre un filtre temporaire, effacé au rechargement ; le pied du panneau propose « Marquer tout comme lu ».

La police Open Sans est auto-hébergée dans `static/fonts/` (400, 600, 700, 800). Aucun appel réseau n'est nécessaire au chargement. Les petites capitales éditoriales et la serif de l'ancienne couche « registre » ont disparu : l'interface est entièrement en Open Sans.

## Couleurs et contrastes

- Teal `#17938a` : accents, icônes, bordures, fond du lien actif.
- Teal foncé `#12766f` : texte de lien, boutons primaires, libellés (5,46:1 sur blanc).
- Teal nuit `#0d5b56` : survol et états actifs.
- Bleu `#009fe3` → bleu foncé `#004f84` : panneau de connexion et accents de marque.
- Jaune `#f4c910` : soulignement des titres, repères de la page de connexion, icônes de la liste.
- Rouge `#f4170b` : accent décoratif ; rouge foncé `#c9150b` pour le texte et les boutons (5,84:1).
- Vert `#229b4e` : accent ; vert foncé `#1c7c3f` pour le texte (contraste accessible).
- Texte `#333333`, texte doux `#4f4f4f`, muet `#6d6d6d`, bordure `#e8e8e8`.

Les couleurs sémantiques des statuts sont conservées : en cours (teal), terminé (vert), annulé (gris foncé), en analyse (orange). Le retard calculé a deux niveaux : **En retard** en ambre `#8a5a00` (5,93:1 sur blanc, jaune lisible) et **Trop tard** en rouge `#c9150b`. Les statuts d'activité et les trimestres sont rendus en texte coloré, sans pastille ; les badges de processus (imports, exercices) restent des pilules avec un point. Dans l'export Excel, la case du trimestre prévisionnel de la première ligne de l'activité reste marquée quel que soit le statut : jaune `FFF2CC` pour « En retard », rouge `FCE4D6` pour « Trop tard », vert `E2EFDA` pour « Terminé » et gris `E7E6E6` pour « Annulé ».

## Composants

- **Cartes** : blanc, bordure `#e8e8e8`, rayon 10 px, ombre `0 4px 16px rgba(0,0,0,.05)`. Les KPI ont une valeur en teal foncé, sans liseré coloré.
- **Boutons** : rayon 8 px, 40 px de haut, primaire teal foncé avec ombre teal, secondaire blanc avec ombre légère, danger rouge foncé.
- **Formulaires** : champs de 42 px, rayon 8 px, focus teal avec anneau `rgba(23,147,138,.15)`.
- **Tableaux** : en-tête teal très clair, titres de colonnes en capitales 11 px, lignes séparées par un filet `#f0f0f0`, survol `#f7fbfb`.
- **Navigation latérale** : logo officiel, sections en capitales, liens teal 12 px / 700, lien actif sur fond teal avec texte blanc.
- **Confirmation** : `<dialog>` natif, carte blanche à liseré jaune, message dans un panneau doux, boutons Annuler / action. Le libellé du bouton de validation reprend celui du bouton déclencheur (« Se déconnecter », « Enregistrer », « Réactiver »…). Échap, clic sur le fond et perte de focus sont gérés ; le focus revient au déclencheur en cas d'annulation.

## Page de connexion

Deux panneaux sur fond `#fbfbfb`. À gauche, un dégradé bleu Météo `#009fe3 → #004f84`, adouci par un voile sombre à gauche pour garantir le contraste, avec un motif d'isobares et d'anneaux de pression, le logo blanc, le surtitre, le titre souligné de jaune et l'accroche ; en pied, les mentions institutionnelles et Antananarivo. À droite, une carte blanche avec badge « Espace agents », titre souligné de jaune, champs à icônes intégrées et bouton teal à flèche. Les comptes de démonstration, la liste de bénéfices, le verrou décoratif et la note d'accès redondante ont été retirés. En cas d'échec, un panneau rouge clair « Connexion impossible » remplace l'alerte générique. Le fond porte une trame de points et des halos très légers.

Sous 992 px, les panneaux s'empilent : la présentation devient un bandeau compact (logo, surtitre, titre), le pied est masqué ; la carte occupe la largeur disponible. Sous 768 px, l'accroche disparaît et la carte se resserre. Les animations d'entrée et de dérive des isobares sont désactivées avec `prefers-reduced-motion`.

## Règles de mise en œuvre

- `registre.css` est la seule couche à modifier pour l'identité visuelle ; `app.css` fournit la structure et les tokens de base.
- Ne pas réintroduire de police serif ni de surfaces ivoire : le thème est blanc, teal et bleu.
- Conserver `@media print` et `prefers-reduced-motion`.
- Les feuilles et scripts sont appelés via le tag `asset` (`?v=mtime`) pour éviter les versions périmées en cache.
- Les confirmations passent par le dialogue interne ; `window.confirm` est interdit.
- Les filtres restent persistants et ne changent que sur action de l'utilisateur.

# Design court — Interface plus humaine (PTA Météo Madagascar)

## Intention
Rendre l'interface plus belle et plus humaine, avec l'impression qu'un designer a fait des choix, sans trahir le brief officiel : « sobre, lisible et traçable ».

## Objectifs
- Réchauffer légèrement les surfaces (blanc papier, pas crème).
- Donner un peu de personnalité au titre de page avec une serif éditoriale, sans changer l'identité bleue.
- Plus de respiration, des ombres en couches, un retour tactile discret au clic.
- Corriger les cibles tactiles trop petites repérées dans la revue.
- Quelques textes en français plus direct.

## Non-objectifs
- Aucune refonte de l'architecture des templates Django.
- Aucune police téléchargée, aucune librairie JS, aucun changement de sémantique des couleurs de statut.
- Pas de « look IA » (fond crème, terracotta, labels en majuscules, `·` décoratifs).

## Anti-objectifs
- Perte de lisibilité ou de contraste.
- Maintenance alourdie (deux systèmes de style, dépendance motion).

## Contraintes
- Bootstrap 5 + variables CSS dans `static/css/app.css` ; `DESIGN.md` est la source des tokens.
- `prefers-reduced-motion` et `@media print` déjà en place : à préserver.

## Approches envisagées
1. **Chaleur retenue (choisie)** — surfaces douces, serif sur le titre de page seulement, rythme généreux, micro-interactions, copies revues, cibles tactiles corrigées. Le bleu institutionnel reste intact.
2. Douceur institutionnelle — Segoe UI partout, neutres + espacements + copies seulement. Plus prudent, moins visible.
3. Refonte éditoriale — dashboard réorganisé en grandes sections. Plus fort, mais touche beaucoup de templates et s'éloigne du cadre sobre.

## Design retenu (détail)
- **Palette** : garder `--bleu #1f4e79` et les couleurs de statut. `--surface: #fffdfa`, `--surface-2: #faf7f2`, `--fond: #f2f5f8`, `--texte: #232b36`, `--bordure: #e7e3dc`. Ombres en couches noir pur faible opacité (jamais de neutre teinté).
- **Typographie** : serif de système (`Iowan Old Style / Palatino Linotype / Book Antiqua / Georgia`) appliquée uniquement à `.entete-page h2`, avec `text-wrap: balance`; `text-wrap: pretty` sur paragraphes et notes; UI (nav, boutons, tableaux) reste Segoe UI avec `tabular-nums`.
- **Rythme** : padding des cartes à `1.25rem`, gouttières des grilles à `1rem`, interlignage corps à `1.6`.
- **Mouvement** : `.btn` reçoit `transition-property: scale, background-color, border-color, color` et `scale: .96` au clic, avec une classe d'opt-out `.btn-static`. Aucun mouvement hors réponse à une action ; `prefers-reduced-motion` inchangé.
- **Cibles** : pseudo-éléments pour porter `.menu > summary`, `.action-icon` et les `<summary>` de filtres à ~40 px sans chevauchement ; `.btn-sm` et `.form-control-sm` à 36–40 px.
- **Copies** : textes courts et directs (« Aucune activité ne correspond à ces filtres », etc.), ton institutionnel conservé.

## Fichiers concernés
- `static/css/app.css` (tokens, typographie, rythme, mouvement, cibles, outlines d'images)
- `DESIGN.md` (mise à jour des tokens et de la note de typographie)
- `templates/dashboard/dashboard.html` (copies / accroche uniquement si nécessaire)

## Vérification
Contrôle CSS (absence de `transition: all`, cohérence des tokens), puis vérification visuelle dans le navigateur si disponible ; sinon signaler comme non vérifié.

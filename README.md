# PTA Météo Madagascar

Prototype Django de suivi du Plan de Travail Annuel (PTA) de la Direction
Générale de la Météorologie. Chaque service saisit son plan et ses réalisations
trimestrielles ; la direction consulte une synthèse consolidée en lecture seule ;
l'administration gère la structure, les comptes et la clôture des exercices.

## Fonctionnalités

- **Plan de travail** : objectifs globaux, objectifs spécifiques, activités,
  baseline et cible annuelle de l'activité, trimestre prévisionnel, indicateurs,
  budget prévisionnel et financements.
- **Suivi trimestriel** : réalisations T1 à T4, corrigeables jusqu'à la clôture
  annuelle, commentaires et taux de réalisation plafonné à 100 %.
- **Dashboard** : statuts (en cours, terminé, annulé), taux de réalisation,
  écart avec la cible cumulée, budgets par devise.
- **Import / export Excel** : canevas officiel d'un service, détection du service
  et de l'année, aperçu avant écriture, import tout ou rien, modes création,
  mise à jour et remplacement, export du canevas, feuille Suivi, feuille
  Références et classeur consolidé pour la direction.
- **Rôles** : chef de service (un compte par service), directeur (lecture seule),
  administrateur (back-office métier : structure, comptes, exercices, journal
  d'audit et historique des imports).
- **Administration intégrée** : back-office dans la barre latérale, avec cycle
  de vie complet des comptes (jamais supprimés), garde-fous de désactivation,
  confirmation forte avant suppression d'un exercice et journal d'audit
  consultable avec le détail avant/après.
- **Règles métier** : les cibles T1 à T4 sont des incréments trimestriels ; si
  les quatre colonnes sont vides, la cible annuelle est répartie à 25 % par
  trimestre. Les montants estimatifs restent dans leur devise ; les financements
  État, PTF et Autres sont exprimés en Ariary et ne sont jamais additionnés à
  une autre devise.

## Démarrage

Prérequis : Python 3.12 et les paquets de `requirements.txt`.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Ouvrir <http://127.0.0.1:8000/>.

Comptes de démonstration :

| Compte | Mot de passe | Rôle |
|---|---|---|
| `admin` | `admin123` | Administrateur technique |
| `directeur` | `directeur123` | Directeur, lecture seule |
| `smo` | `smo123` | Chef de service Météorologie Opérationnelle |
| `scm` | `scm123` | Chef de service Climatologie et Modélisation |
| `shs` | `shs123` | Chef de service Hydrologie et Surveillance |

`python manage.py seed_demo --reset` recrée les plans de démonstration SMO et
SCM pour 2025. Le service SHS et son compte `shs` restent volontairement sans
plan pour illustrer le cas d'un service non saisi.

Chaque utilisateur connecté peut changer son mot de passe depuis le bouton
**Mot de passe** de la barre de navigation. Le guide utilisateur intégré est
accessible à l'adresse `/guide/`.

## Import du canevas officiel

1. Se connecter avec un compte chef de service.
2. Ouvrir **Import / Export**, choisir le fichier `.xlsx` officiel et un mode.
3. Vérifier l'aperçu (service, année, objectifs, activités, indicateurs,
   budgets, erreurs et avertissements).
4. Appliquer l'import. En cas d'erreur bloquante, aucune donnée n'est écrite.

Le service et l'exercice doivent exister et être ouverts avant l'import.
Un export récent contient des colonnes techniques masquées qui permettent un
réimport en mise à jour sans duplication.

## Administration

Le back-office métier est accessible à `/administration/` pour les comptes
administrateurs. Il couvre les comptes et accès, les exercices, la structure, le
journal d'audit et l'historique des imports. L'interface technique Django reste
disponible à `/admin/` pour les superusers, avec un lien discret depuis la vue
d'ensemble de l'administration.

## Tests

```bash
python manage.py test
```

La suite couvre les calculs de KPI, les permissions des trois rôles, la saisie
trimestrielle, le changement de mot de passe, le parseur du canevas, les modes
d'import (création, mise à jour, remplacement, tout ou rien), l'export, le
réimport et le back-office d'administration (accès, comptes, structure,
exercices, journal d'audit, imports en lecture seule).

## Structure

| Dossier | Rôle |
|---|---|
| `accounts` | Utilisateur personnalisé et rôles |
| `organisation` | Directions et services |
| `pta` | Exercices, objectifs, activités, indicateurs, budgets |
| `suivi` | Réalisations trimestrielles |
| `imports` | Parseur, application, export et historique d'import |
| `administration` | Back-office métier intégré (comptes, structure, exercices, journal, imports) |
| `dashboard` | KPI, dashboard et détail d'une activité |
| `core` | Journal d'audit et sonde de santé |
| `templates` | Interface Bootstrap 5 en français |
| `static` | Feuille de style et Bootstrap local |
| `deploy` | Exemples Gunicorn, nginx et systemd |

## Santé et production

- `GET /healthz/` vérifie la connexion à la base et répond `{"statut": "ok"}`.
- Copier `.env.example` en `.env` et changer `DJANGO_SECRET_KEY`.
- Renseigner `POSTGRES_*` pour basculer sur PostgreSQL ; sinon SQLite est utilisé.
- Avec `DJANGO_DEBUG=false`, les cookies sécurisés, HSTS et la redirection HTTPS
  sont activés (désactiver la redirection avec `DJANGO_SECURE_SSL=false` derrière
  un proxy qui termine déjà TLS).
- Les exemples Gunicorn, nginx, systemd et sauvegarde sont dans `deploy/` ;
  `requirements-prod.txt` ajoute Gunicorn et le pilote PostgreSQL.

## Limites du prototype

- Un seul compte par service : le journal d'audit identifie le service, pas
  l'agent.
- Pas de workflow de validation hiérarchique ni de pièces jointes.
- Les taux sont calculés sur les cibles déclarées ; une cible annuelle nulle
  rend l'indicateur non mesurable.

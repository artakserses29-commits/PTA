# Déploiement de la plateforme PTA

Ce dossier contient des exemples pour un serveur Linux avec PostgreSQL, Gunicorn
et nginx. Le prototype fonctionne sans ces fichiers en développement (SQLite et
`runserver`).

## 1. Préparer l'application

```bash
cd /var/www/pta
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-prod.txt
```

Créer le fichier `.env` à partir de `.env.example`, puis renseigner au minimum :

```dotenv
DJANGO_SECRET_KEY=une-cle-longue-et-aleatoire
DJANGO_DEBUG=false
DJANGO_ALLOWED_HOSTS=pta.meteo.mg
DJANGO_CSRF_TRUSTED_ORIGINS=https://pta.meteo.mg
POSTGRES_DB=pta
POSTGRES_USER=pta
POSTGRES_PASSWORD=mot-de-passe-solide
POSTGRES_HOST=127.0.0.1
POSTGRES_PORT=5432
```

Sans `POSTGRES_DB`, l'application reste sur SQLite. En production, PostgreSQL est
recommandé dès que plusieurs agents écrivent en parallèle.

## 2. Initialiser la base et les fichiers statiques

```bash
.venv/bin/python manage.py migrate
.venv/bin/python manage.py collectstatic --noinput
.venv/bin/python manage.py createsuperuser
```

Ne pas lancer `seed_demo` en production : le jeu de démonstration crée des
comptes aux mots de passe connus.

## 3. Lancer Gunicorn

```bash
.venv/bin/gunicorn config.wsgi:application -c deploy/gunicorn.conf.py
```

Exemple d'unité systemd (`/etc/systemd/system/pta.service`) :

```ini
[Unit]
Description=Plateforme PTA Météo Madagascar
After=network.target postgresql.service

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/pta
EnvironmentFile=/var/www/pta/.env
ExecStart=/var/www/pta/.venv/bin/gunicorn config.wsgi:application -c deploy/gunicorn.conf.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now pta
```

## 4. Configurer nginx

Copier `deploy/nginx-pta.conf.example` vers
`/etc/nginx/sites-available/pta`, adapter le domaine et les chemins, puis :

```bash
sudo ln -s /etc/nginx/sites-available/pta /etc/nginx/sites-enabled/pta
sudo nginx -t
sudo systemctl reload nginx
```

nginx sert `/static/` et `/media/`, termine TLS et transmet l'en-tête
`X-Forwarded-Proto`. Django active alors la redirection HTTPS, les cookies
sécurisés et HSTS.

## 5. Vérifier

```bash
curl -fsS https://pta.meteo.mg/healthz/
# {"statut": "ok", "base_de_donnees": "ok"}
```

Parcours conseillé après déploiement :

1. se connecter avec le superutilisateur ;
2. créer la direction, les services et l'exercice courant dans l'administration ;
3. créer un compte chef de service par service et un compte directeur ;
4. tester un import de canevas et un export ;
5. consulter le journal d'audit.

## Sauvegarde

Sauvegarder la base et le dossier `media/` :

```bash
pg_dump -U pta -h 127.0.0.1 pta > sauvegarde-pta-$(date +%F).sql
tar czf sauvegarde-media-$(date +%F).tar.gz /var/www/pta/media
```

Conserver les sauvegardes hors du serveur et vérifier régulièrement une
restauration.

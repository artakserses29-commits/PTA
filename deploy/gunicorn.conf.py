"""Configuration Gunicorn pour la plateforme PTA.

Lancer depuis la racine du projet :

    gunicorn config.wsgi:application -c deploy/gunicorn.conf.py

Le service écoute en local ; nginx fait office de reverse proxy et sert les
fichiers statiques et les médias.
"""

bind = "127.0.0.1:8001"
workers = 3
worker_class = "sync"
threads = 1
timeout = 60
graceful_timeout = 30
keepalive = 5

accesslog = "-"
errorlog = "-"
loglevel = "info"

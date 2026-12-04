"""URLs du back-office d'administration."""

from django.urls import path

from . import views

app_name = "administration"

urlpatterns = [
    path("", views.index, name="index"),
    # Comptes et accès
    path("comptes/", views.comptes, name="comptes"),
    path("comptes/nouveau/", views.compte_create, name="compte_create"),
    path("comptes/<int:pk>/modifier/", views.compte_update, name="compte_update"),
    path(
        "comptes/<int:pk>/mot-de-passe/",
        views.compte_mot_de_passe,
        name="compte_mot_de_passe",
    ),
    path(
        "comptes/<int:pk>/desactiver/",
        views.compte_desactiver,
        name="compte_desactiver",
    ),
    path(
        "comptes/<int:pk>/reactiver/",
        views.compte_reactiver,
        name="compte_reactiver",
    ),
    # Structure
    path("structure/", views.structure, name="structure"),
    path(
        "structure/directions/nouveau/",
        views.direction_create,
        name="direction_create",
    ),
    path(
        "structure/directions/<int:pk>/modifier/",
        views.direction_update,
        name="direction_update",
    ),
    path(
        "structure/directions/<int:pk>/desactiver/",
        views.direction_desactiver,
        name="direction_desactiver",
    ),
    path(
        "structure/directions/<int:pk>/reactiver/",
        views.direction_reactiver,
        name="direction_reactiver",
    ),
    path(
        "structure/directions/<int:pk>/supprimer/",
        views.direction_supprimer,
        name="direction_supprimer",
    ),
    path("structure/services/nouveau/", views.service_create, name="service_create"),
    path(
        "structure/services/<int:pk>/modifier/",
        views.service_update,
        name="service_update",
    ),
    path(
        "structure/services/<int:pk>/desactiver/",
        views.service_desactiver,
        name="service_desactiver",
    ),
    path(
        "structure/services/<int:pk>/reactiver/",
        views.service_reactiver,
        name="service_reactiver",
    ),
    path(
        "structure/services/<int:pk>/supprimer/",
        views.service_supprimer,
        name="service_supprimer",
    ),
    # Exercices
    path("exercices/", views.exercices, name="exercices"),
    path("exercices/nouveau/", views.exercice_create, name="exercice_create"),
    path(
        "exercices/<int:pk>/modifier/",
        views.exercice_update,
        name="exercice_update",
    ),
    path(
        "exercices/<int:pk>/courant/",
        views.exercice_courant,
        name="exercice_courant",
    ),
    path(
        "exercices/<int:pk>/cloturer/",
        views.exercice_cloturer,
        name="exercice_cloturer",
    ),
    path(
        "exercices/<int:pk>/reouvrir/",
        views.exercice_reouvrir,
        name="exercice_reouvrir",
    ),
    path(
        "exercices/<int:pk>/supprimer/",
        views.exercice_supprimer,
        name="exercice_supprimer",
    ),
    # Journal d'audit
    path("journal/", views.journal, name="journal"),
    # Imports
    path("imports/", views.imports_admin, name="imports"),
    path("imports/<int:pk>/fichier/", views.import_fichier, name="import_fichier"),
]

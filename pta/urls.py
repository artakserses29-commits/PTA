from django.urls import path

from . import notification_views, views

urlpatterns = [
    path("", views.plan, name="plan"),
    path(
        "notifications/<int:pk>/ouvrir/",
        notification_views.notification_ouvrir,
        name="notification_ouvrir",
    ),
    path(
        "notifications/voir-tout/<str:code>/",
        notification_views.notification_voir_tout,
        name="notification_voir_tout",
    ),
    path(
        "notifications/marquer-tout-lu/",
        notification_views.notifications_marquer_tout_lu,
        name="notifications_marquer_tout_lu",
    ),
    path("objectifs/creer/", views.objectif_global_create, name="objectif_global_create"),
    path("objectifs/<int:pk>/modifier/", views.objectif_global_update, name="objectif_global_update"),
    path("objectifs/<int:pk>/supprimer/", views.objectif_global_delete, name="objectif_global_delete"),
    path("objectifs-specifiques/creer/", views.objectif_specifique_create, name="objectif_specifique_create"),
    path("objectifs-specifiques/<int:pk>/modifier/", views.objectif_specifique_update, name="objectif_specifique_update"),
    path("objectifs-specifiques/<int:pk>/supprimer/", views.objectif_specifique_delete, name="objectif_specifique_delete"),
    path("activites/creer/", views.activite_create, name="activite_create"),
    path("activites/<int:pk>/modifier/", views.activite_update, name="activite_update"),
    path("activites/<int:pk>/supprimer/", views.activite_delete, name="activite_delete"),
    path("activites/<int:pk>/indicateurs/creer/", views.indicateur_create, name="indicateur_create"),
    path("indicateurs/<int:pk>/modifier/", views.indicateur_update, name="indicateur_update"),
    path("indicateurs/<int:pk>/supprimer/", views.indicateur_delete, name="indicateur_delete"),
    path("activites/<int:pk>/budget/", views.budget_update, name="budget_update"),
]

from django.urls import path

from . import views

urlpatterns = [
    path("", views.suivi, name="suivi"),
    path("enregistrer/", views.suivi_enregistrer, name="suivi_enregistrer"),
]

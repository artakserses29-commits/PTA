from django.urls import path

from . import views

urlpatterns = [
    path("", views.import_canevas, name="import_canevas"),
    path("<int:pk>/apercu/", views.import_apercu, name="import_apercu"),
    path("<int:pk>/appliquer/", views.import_appliquer, name="import_appliquer"),
    path("<int:pk>/annuler/", views.import_annuler, name="import_annuler"),
    path("export/", views.export_canevas, name="export_canevas"),
]

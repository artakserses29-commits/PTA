from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("activites/<int:pk>/", views.activite_detail, name="activite_detail"),
]

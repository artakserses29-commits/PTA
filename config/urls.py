from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from accounts.views import ChangerMotDePasseView
from core.views import guide, healthz

urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz/", healthz, name="healthz"),
    path("guide/", guide, name="guide"),
    path("mot-de-passe/", ChangerMotDePasseView.as_view(), name="password_change"),
    path(
        "connexion/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("deconnexion/", auth_views.LogoutView.as_view(), name="logout"),
    path("", include("dashboard.urls")),
    path("plan/", include("pta.urls")),
    path("suivi/", include("suivi.urls")),
    path("imports/", include("imports.urls")),
    path("administration/", include("administration.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

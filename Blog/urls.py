"""URL configuration for the Lin's World Django project."""

from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path, re_path
from django.views.generic import TemplateView
from django.views.static import serve as static_serve

from blogs import views as blog_views
from blogs.forms import JournalLoginForm

handler403 = "blogs.views.permission_denied"
handler404 = "blogs.views.page_not_found"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("journal/", include("blogs.urls")),
    path(
        "accounts/login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            authentication_form=JournalLoginForm,
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/signup/", blog_views.signup, name="signup"),

    # Preserved portfolio site (templates live in the project root)
    path("", TemplateView.as_view(template_name="index.html"), name="home"),
    path("index.html", TemplateView.as_view(template_name="index.html")),
    path("project.css", blog_views.legacy_css, name="legacy_css"),
    re_path(
        r"^assets/(?P<path>.+)$",
        static_serve,
        {"document_root": settings.BASE_DIR / "assets"},
        name="assets",
    ),
    path(
        "face-score-app.html",
        TemplateView.as_view(template_name="face-score-app.html"),
        name="project_face",
    ),
    path(
        "project1-numpy-student.html",
        TemplateView.as_view(template_name="project1-numpy-student.html"),
        name="project_numpy",
    ),
    path(
        "project2.html",
        TemplateView.as_view(template_name="project2.html"),
        name="project_iris",
    ),
]

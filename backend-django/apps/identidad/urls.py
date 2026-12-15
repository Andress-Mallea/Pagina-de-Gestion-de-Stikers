from django.urls import path

from apps.identidad import views

urlpatterns = [
    path("register", views.register_view, name="auth-register"),
    path("login", views.login_view, name="auth-login"),
    path("oauth/github/login", views.oauth_login_view, {"provider": "github"}, name="oauth-github-login"),
    path("oauth/github/callback", views.oauth_callback_view, {"provider": "github"}, name="oauth-github-callback"),
    path("oauth/google/login", views.oauth_login_view, {"provider": "google"}, name="oauth-google-login"),
    path("oauth/google/callback", views.oauth_callback_view, {"provider": "google"}, name="oauth-google-callback"),
    path("oauth/exchange", views.oauth_exchange_view, name="oauth-exchange"),
    path("refresh", views.refresh_view, name="auth-refresh"),
    path("logout", views.logout_view, name="auth-logout"),
    path("me", views.me_view, name="auth-me"),
]
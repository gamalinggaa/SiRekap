from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("", views.home_redirect_view, name="home_redirect"),
    path("login/", views.login_view, name="login"),
    path("register/", views.register_view, name="register"),
    path("logout/", views.logout_view, name="logout"),
    path("kelas/", views.join_class_view, name="join_class"),
    path("kelas/<int:kelas_id>/leave/", views.leave_class_view, name="leave_class"),
    path("mode/<str:mode>/", views.switch_mode_view, name="switch_mode"),
    path("profile/", views.profile_view, name="profile"),
    path("users/", views.user_list_view, name="user_list"),
    path("users/create/", views.user_create_view, name="user_create"),
    path("users/<int:user_id>/edit/", views.user_edit_view, name="user_edit"),
    path("users/<int:user_id>/toggle-active/", views.user_toggle_active_view, name="user_toggle_active"),
    path("password-reset/", views.SiRekapPasswordResetView.as_view(), name="password_reset"),
    path("password-reset/sent/", views.SiRekapPasswordResetDoneView.as_view(), name="password_reset_done"),
    path(
        "password-reset/<uidb64>/<token>/",
        views.SiRekapPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/complete/",
        views.SiRekapPasswordResetCompleteView.as_view(),
        name="password_reset_complete",
    ),
]

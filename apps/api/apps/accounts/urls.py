from django.urls import path

from . import views

urlpatterns = [
    path("session/", views.Session.as_view(), name="session"),
    path("register/", views.Register.as_view(), name="register"),
    path("login/", views.Login.as_view(), name="login"),
    path("logout/", views.Logout.as_view(), name="logout"),
    path("verify/", views.VerifyEmail.as_view(), name="verify"),
    path(
        "verify/resend/", views.SendVerification.as_view(), name="resend-verification"
    ),
    path("password/forgot/", views.ForgotPassword.as_view(), name="forgot-password"),
    path("password/reset/", views.ResetPassword.as_view(), name="reset-password"),
]

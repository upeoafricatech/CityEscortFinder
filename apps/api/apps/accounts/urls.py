from django.urls import path

from . import google, onboarding, views

urlpatterns = [
    path("session/", views.Session.as_view(), name="session"),
    path("register/", views.Register.as_view(), name="register"),
    path("google/start/", google.GoogleStart.as_view(), name="google-start"),
    path("google/prepare/", google.GooglePrepare.as_view(), name="google-prepare"),
    path(
        "google/credential/",
        google.GoogleCredential.as_view(),
        name="google-credential",
    ),
    path("google/callback/", google.google_callback, name="google-callback"),
    path("onboarding/", onboarding.OnboardingDetail.as_view(), name="onboarding"),
    path("login/", views.Login.as_view(), name="login"),
    path("logout/", views.Logout.as_view(), name="logout"),
    path("delete-account/", views.DeleteAccount.as_view(), name="delete-account"),
    path("verify/", views.VerifyEmail.as_view(), name="verify"),
    path(
        "verify/resend/", views.SendVerification.as_view(), name="resend-verification"
    ),
    path("password/forgot/", views.ForgotPassword.as_view(), name="forgot-password"),
    path("password/reset/", views.ResetPassword.as_view(), name="reset-password"),
]

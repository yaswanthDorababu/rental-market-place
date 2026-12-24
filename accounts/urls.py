from django.urls import path

from .views import (
    AccountProfileView,
    EmailVerificationView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    RateLimitedTokenBlacklistView,
    RateLimitedTokenObtainPairView,
    RateLimitedTokenRefreshView,
    RegistrationView,
    ResendEmailVerificationView,
)

urlpatterns = [
    path("me/", AccountProfileView.as_view(), name="account-profile"),
    path("auth/register/", RegistrationView.as_view(), name="account-register"),
    path("auth/email/verify/", EmailVerificationView.as_view(), name="email_verify"),
    path(
        "auth/email/resend-verification/",
        ResendEmailVerificationView.as_view(),
        name="email-verification-resend",
    ),
    path("auth/password-reset/", PasswordResetRequestView.as_view(), name="password-reset"),
    path(
        "auth/password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "auth/token/",
        RateLimitedTokenObtainPairView.as_view(),
        name="token_obtain_pair",
    ),
    path("auth/refresh/", RateLimitedTokenRefreshView.as_view(), name="token_refresh"),
    path("auth/logout/", RateLimitedTokenBlacklistView.as_view(), name="token_blacklist"),
]

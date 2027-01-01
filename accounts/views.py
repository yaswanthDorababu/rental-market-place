from django.contrib.auth import authenticate
from django.db import transaction
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenObtainPairView,
    TokenRefreshView,
)

from audit.services import record_event

from .emails import send_email_verification, send_password_reset
from .models import User
from .serializers import (
    AccountSerializer,
    EmailAddressSerializer,
    PasswordResetConfirmSerializer,
    ProfileUpdateSerializer,
    RegistrationResponseSerializer,
    RegistrationSerializer,
    VerifyEmailSerializer,
)


class ScopedAuthView(APIView):
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)


class RegistrationView(ScopedAuthView):
    throttle_scope = "auth_register"

    @extend_schema(
        request=RegistrationSerializer,
        responses={201: RegistrationResponseSerializer},
    )
    def post(self, request):
        serializer = RegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            user = serializer.save()
            record_event(
                actor=user,
                action="account.registered",
                target=user,
                request_id=getattr(request, "correlation_id", ""),
            )
        user.verification_email_sent = send_email_verification(user)
        return Response(
            RegistrationResponseSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )


class EmailVerificationView(ScopedAuthView):
    throttle_scope = "auth_email_verification"

    @extend_schema(request=VerifyEmailSerializer, responses=AccountSerializer)
    def post(self, request):
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        with transaction.atomic():
            user.email_verified_at = timezone.now()
            user.save(update_fields=("email_verified_at",))
            record_event(
                actor=user,
                action="account.email_verified",
                target=user,
                request_id=getattr(request, "correlation_id", ""),
            )
        return Response(AccountSerializer(user).data)


class ResendEmailVerificationView(ScopedAuthView):
    throttle_scope = "auth_email_verification"

    @extend_schema(
        request=EmailAddressSerializer,
        responses={200: OpenApiResponse(description="Instructions are sent when applicable.")},
    )
    def post(self, request):
        serializer = EmailAddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        user = User.objects.filter(
            email=email, is_active=True, email_verified_at__isnull=True
        ).first()
        if user:
            send_email_verification(user)
        return Response({"detail": "If the account needs verification, instructions will be sent."})


class PasswordResetRequestView(ScopedAuthView):
    throttle_scope = "auth_password_reset"

    @extend_schema(
        request=EmailAddressSerializer,
        responses={200: OpenApiResponse(description="Instructions are sent when applicable.")},
    )
    def post(self, request):
        serializer = EmailAddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        user = User.objects.filter(email=email, is_active=True).first()
        if user:
            send_password_reset(user)
        return Response(
            {
                "detail": (
                    "If an active account exists for that address, password reset "
                    "instructions will be sent."
                )
            }
        )


class PasswordResetConfirmView(ScopedAuthView):
    throttle_scope = "auth_password_reset"

    @extend_schema(
        request=PasswordResetConfirmSerializer,
        responses={204: OpenApiResponse(description="Password was updated.")},
    )
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        with transaction.atomic():
            user.set_password(serializer.validated_data["new_password"])
            user.save(update_fields=("password",))
            BlacklistedToken.objects.bulk_create(
                [
                    BlacklistedToken(token=token)
                    for token in OutstandingToken.objects.filter(
                        user=user,
                        expires_at__gt=timezone.now(),
                    )
                ],
                ignore_conflicts=True,
            )
            record_event(
                actor=user,
                action="account.password_reset",
                target=user,
                request_id=getattr(request, "correlation_id", ""),
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AccountProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = AccountSerializer
    http_method_names = ("get", "patch", "head", "options")

    def get_object(self):
        return self.request.user

    @extend_schema(request=ProfileUpdateSerializer, responses=AccountSerializer)
    def patch(self, request, *args, **kwargs):
        serializer = ProfileUpdateSerializer(
            self.get_object(),
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save()
            record_event(
                actor=request.user,
                action="account.profile_updated",
                target=request.user,
                request_id=getattr(request, "correlation_id", ""),
                metadata={"fields": sorted(serializer.validated_data)},
            )
        return Response(AccountSerializer(self.get_object()).data)


class VerifiedEmailTokenObtainPairSerializer(TokenObtainPairSerializer):
    def validate(self, attrs):
        username_field = self.username_field
        user = authenticate(
            request=self.context.get("request"),
            **{
                username_field: attrs.get(username_field),
                "password": attrs.get("password"),
            },
        )
        if user and user.email_verified_at is None:
            raise AuthenticationFailed(
                "Email verification is required before signing in.",
                code="email_not_verified",
            )
        return super().validate(attrs)


class RateLimitedTokenObtainPairView(TokenObtainPairView):
    serializer_class = VerifiedEmailTokenObtainPairSerializer
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth_login"


class RateLimitedTokenRefreshView(TokenRefreshView):
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth_refresh"


class RateLimitedTokenBlacklistView(TokenBlacklistView):
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth_logout"

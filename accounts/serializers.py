from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.utils.encoding import force_str
from django.utils.http import urlsafe_base64_decode
from rest_framework import serializers

from .models import User
from .tokens import email_verification_token


class EmailAddressSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, value):
        return User.objects.normalize_email_address(value)


class AccountSerializer(serializers.ModelSerializer):
    email_verified = serializers.BooleanField(source="email_verified_at", read_only=True)
    is_staff = serializers.BooleanField(read_only=True)
    date_joined = serializers.DateTimeField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "email_verified",
            "first_name",
            "last_name",
            "locale",
            "timezone",
            "date_joined",
            "is_staff",
        )
        read_only_fields = ("id", "email", "email_verified", "date_joined", "is_staff")


class RegistrationResponseSerializer(AccountSerializer):
    verification_email_sent = serializers.BooleanField(read_only=True)

    class Meta(AccountSerializer.Meta):
        fields = AccountSerializer.Meta.fields + ("verification_email_sent",)


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    class Meta:
        model = User
        fields = ("id", "email", "password", "first_name", "last_name")
        read_only_fields = ("id",)

    def validate_email(self, value):
        email = User.objects.normalize_email_address(value)
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate(self, attrs):
        candidate = User(
            email=attrs["email"],
            first_name=attrs.get("first_name", ""),
            last_name=attrs.get("last_name", ""),
        )
        validate_password(attrs["password"], candidate)
        return attrs

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(password=password, **validated_data)


class EmailTokenSerializer(serializers.Serializer):
    uid = serializers.CharField()
    token = serializers.CharField()

    def validate(self, attrs):
        try:
            user_id = force_str(urlsafe_base64_decode(attrs["uid"]))
            user = User.objects.get(pk=user_id, is_active=True)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise serializers.ValidationError("The link is invalid or expired.") from None

        if not self.token_is_valid(user, attrs["token"]):
            raise serializers.ValidationError("The link is invalid or expired.")
        attrs["user"] = user
        return attrs

    def token_is_valid(self, user, token):
        raise NotImplementedError


class VerifyEmailSerializer(EmailTokenSerializer):
    def token_is_valid(self, user, token):
        return user.email_verified_at is None and email_verification_token.check_token(user, token)


class PasswordResetConfirmSerializer(EmailTokenSerializer):
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def token_is_valid(self, user, token):
        return default_token_generator.check_token(user, token)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        validate_password(attrs["new_password"], attrs["user"])
        return attrs


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "locale", "timezone")

    def validate_timezone(self, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise serializers.ValidationError("Enter a valid IANA timezone.") from None
        return value

"""Serializers for user registration, login, logout, and profile management."""

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from healthcare_backend.validators import validate_phone_number_value

User = get_user_model()

PUBLIC_REGISTRATION_ROLES = (User.Role.PATIENT, User.Role.DOCTOR)


def get_tokens_for_user(user):
    """Return JWT refresh and access token pair for a user."""
    refresh = RefreshToken.for_user(user)
    return {
        'refresh': str(refresh),
        'access': str(refresh.access_token),
    }


class UserSerializer(serializers.ModelSerializer):
    """Serializer for reading and updating the authenticated user's profile."""

    class Meta:
        model = User
        fields = (
            'id',
            'name',
            'email',
            'first_name',
            'last_name',
            'phone_number',
            'role',
            'date_joined',
        )
        read_only_fields = ('id', 'email', 'role', 'date_joined')

    def validate_phone_number(self, value):
        return validate_phone_number_value(value, allow_blank=True)


class RegisterSerializer(serializers.ModelSerializer):
    """Register a new user with name, email, and password."""

    name = serializers.CharField(required=True, max_length=255)
    password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
    )
    password_confirm = serializers.CharField(
        write_only=True,
        required=False,
        style={'input_type': 'password'},
    )
    role = serializers.ChoiceField(
        choices=[(r.value, r.label) for r in PUBLIC_REGISTRATION_ROLES],
        default=User.Role.PATIENT,
        required=False,
    )

    class Meta:
        model = User
        fields = (
            'id',
            'name',
            'email',
            'password',
            'password_confirm',
            'phone_number',
            'role',
        )
        read_only_fields = ('id',)

    def validate_name(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError('Name cannot be blank.')
        return cleaned

    def validate_email(self, value):
        normalized = value.strip().lower()
        if User.objects.filter(email=normalized).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return normalized

    def validate_phone_number(self, value):
        return validate_phone_number_value(value, allow_blank=True)

    def validate(self, attrs):
        password_confirm = attrs.get('password_confirm')
        if password_confirm is not None and attrs['password'] != password_confirm:
            raise serializers.ValidationError(
                {'password_confirm': 'Passwords do not match.'}
            )
        validate_password(attrs['password'])
        return attrs

    def create(self, validated_data):
        validated_data.pop('password_confirm', None)
        password = validated_data.pop('password')
        return User.objects.create_user(password=password, **validated_data)


class LoginSerializer(serializers.Serializer):
    """Serializer for email and password authentication."""

    email = serializers.EmailField(required=True)
    password = serializers.CharField(
        write_only=True,
        required=True,
        style={'input_type': 'password'},
    )

    def validate(self, attrs):
        email = attrs.get('email', '').strip().lower()
        password = attrs.get('password')

        user = authenticate(
            request=self.context.get('request'),
            username=email,
            password=password,
        )
        if not user:
            raise serializers.ValidationError(
                'Invalid email or password.',
                code='authorization',
            )
        if not user.is_active:
            raise serializers.ValidationError(
                'User account is disabled.',
                code='authorization',
            )

        attrs['user'] = user
        return attrs


class LogoutSerializer(serializers.Serializer):
    """Serializer for blacklisting a refresh token on logout."""

    refresh = serializers.CharField(required=True)

    def validate_refresh(self, value):
        self.token = value
        return value

    def save(self, **kwargs):
        try:
            token = RefreshToken(self.token)
            token.blacklist()
        except TokenError as exc:
            raise serializers.ValidationError({'refresh': 'Invalid or expired token.'}) from exc

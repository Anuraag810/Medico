"""Custom user model and manager for email-based authentication."""

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    """Manager for email-authenticated User model."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError('An email address is required.')
        email = self.normalize_email(email).lower()

        name = extra_fields.get('name', '').strip()
        if name and not extra_fields.get('first_name'):
            parts = name.split(None, 1)
            extra_fields['first_name'] = parts[0]
            extra_fields.setdefault('last_name', parts[1] if len(parts) > 1 else '')
        elif not name and (extra_fields.get('first_name') or extra_fields.get('last_name')):
            full = f"{extra_fields.get('first_name', '')} {extra_fields.get('last_name', '')}".strip()
            extra_fields['name'] = full

        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', User.Role.ADMIN)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Custom User model using email instead of username."""

    class Role(models.TextChoices):
        ADMIN = 'admin', 'Admin'
        STAFF = 'staff', 'Staff'
        DOCTOR = 'doctor', 'Doctor'
        PATIENT = 'patient', 'Patient'

    username = None
    name = models.CharField(max_length=255, blank=True)
    email = models.EmailField('email address', unique=True)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.PATIENT,
    )
    phone_number = models.CharField(max_length=20, blank=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['name']

    objects = UserManager()

    class Meta:
        ordering = ['-date_joined']

    def save(self, *args, **kwargs):
        if self.name and not self.first_name:
            parts = self.name.strip().split(None, 1)
            self.first_name = parts[0]
            self.last_name = parts[1] if len(parts) > 1 else ''
        elif not self.name and (self.first_name or self.last_name):
            self.name = f'{self.first_name} {self.last_name}'.strip()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.name or self.email} ({self.role})'

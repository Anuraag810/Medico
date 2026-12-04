"""Serializers for Doctor, Patient, Mapping, and Appointment APIs."""

from collections.abc import Mapping

from django.utils import timezone
from rest_framework import serializers

from healthcare_backend.validators import validate_phone_number_value

from .models import Appointment, Doctor, Patient, PatientDoctorMapping


class EmailNormalizationMixin:
    """Normalize incoming email before DRF UniqueValidator runs."""

    def to_internal_value(self, data):
        if isinstance(data, Mapping) and isinstance(data.get('email'), str):
            data = data.copy() if hasattr(data, 'copy') else dict(data)
            data['email'] = data['email'].strip().lower()
        return super().to_internal_value(data)

    def get_email_uniqueness_queryset(self):
        return self.Meta.model.objects.all()

    def validate_email(self, value):
        normalized = value.strip().lower()
        qs = self.get_email_uniqueness_queryset().filter(email__iexact=normalized)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            model_name = self.Meta.model._meta.model_name
            raise serializers.ValidationError(
                f'{model_name} with this email already exists.'
            )
        return normalized


class DoctorSerializer(EmailNormalizationMixin, serializers.ModelSerializer):
    """Serializer for Doctor CRUD operations."""

    full_name = serializers.ReadOnlyField()

    class Meta:
        model = Doctor
        fields = (
            'id',
            'user',
            'first_name',
            'last_name',
            'full_name',
            'email',
            'phone_number',
            'specialization',
            'license_number',
            'experience_years',
            'consultation_fee',
            'availability',
            'bio',
            'is_active',
            'created_by',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'user', 'created_by', 'created_at', 'updated_at')

    def validate_phone_number(self, value):
        return validate_phone_number_value(value)


class PatientSerializer(EmailNormalizationMixin, serializers.ModelSerializer):
    """Serializer for Patient CRUD operations."""

    full_name = serializers.ReadOnlyField()
    assigned_doctor_name = serializers.CharField(
        source='assigned_doctor.full_name',
        read_only=True,
    )

    class Meta:
        model = Patient
        fields = (
            'id',
            'user',
            'first_name',
            'last_name',
            'full_name',
            'email',
            'phone_number',
            'date_of_birth',
            'gender',
            'blood_group',
            'address',
            'emergency_contact_name',
            'emergency_contact_phone',
            'medical_history',
            'assigned_doctor',
            'assigned_doctor_name',
            'created_by',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'user', 'created_by', 'created_at', 'updated_at')

    def get_email_uniqueness_queryset(self):
        if self.instance is not None:
            owner = self.instance.created_by
        else:
            request = self.context.get('request')
            owner = (
                request.user
                if request and request.user and request.user.is_authenticated
                else None
            )
        return Patient.objects.filter(created_by=owner)

    def validate_phone_number(self, value):
        return validate_phone_number_value(value)

    def validate_emergency_contact_phone(self, value):
        return validate_phone_number_value(value, allow_blank=True)

    def validate_date_of_birth(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError('Date of birth cannot be in the future.')
        return value


class PatientDoctorMappingSerializer(serializers.ModelSerializer):
    """Serializer for assigning doctors to patients and reading mappings."""

    patient_name = serializers.CharField(source='patient.full_name', read_only=True)
    doctor_name = serializers.CharField(source='doctor.full_name', read_only=True)
    doctor_details = DoctorSerializer(source='doctor', read_only=True)

    class Meta:
        model = PatientDoctorMapping
        fields = (
            'id',
            'patient',
            'patient_name',
            'doctor',
            'doctor_name',
            'doctor_details',
            'notes',
            'created_by',
            'created_at',
        )
        read_only_fields = ('id', 'created_by', 'created_at')

    def validate(self, attrs):
        patient = attrs['patient']
        doctor = attrs['doctor']
        request = self.context.get('request')

        if request and request.user and not (
            request.user.is_staff or request.user.is_superuser
        ):
            if patient.created_by != request.user and patient.user != request.user:
                raise serializers.ValidationError(
                    {'patient': 'You can only assign doctors to patients you created.'}
                )

        if PatientDoctorMapping.objects.filter(patient=patient, doctor=doctor).exists():
            raise serializers.ValidationError(
                'This doctor is already assigned to the selected patient.'
            )
        return attrs


class AppointmentSerializer(serializers.ModelSerializer):
    """Serializer for Appointment scheduling and management."""

    patient_name = serializers.CharField(source='patient.full_name', read_only=True)
    doctor_name = serializers.CharField(source='doctor.full_name', read_only=True)

    class Meta:
        model = Appointment
        fields = (
            'id',
            'patient',
            'patient_name',
            'doctor',
            'doctor_name',
            'appointment_date',
            'reason',
            'status',
            'notes',
            'created_by',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_by', 'created_at', 'updated_at')

    def validate_doctor(self, doctor):
        if not doctor.is_active:
            raise serializers.ValidationError('Selected doctor is currently inactive.')
        return doctor

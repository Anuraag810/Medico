"""Django admin configuration for healthcare models."""

from django.contrib import admin

from .models import Appointment, Doctor, Patient, PatientDoctorMapping


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'first_name',
        'last_name',
        'specialization',
        'license_number',
        'consultation_fee',
        'is_active',
    )
    list_filter = ('specialization', 'is_active')
    search_fields = ('first_name', 'last_name', 'email', 'license_number', 'specialization')


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'first_name',
        'last_name',
        'email',
        'gender',
        'blood_group',
        'assigned_doctor',
        'created_by',
    )
    list_filter = ('gender', 'blood_group')
    search_fields = ('first_name', 'last_name', 'email', 'phone_number')


@admin.register(PatientDoctorMapping)
class PatientDoctorMappingAdmin(admin.ModelAdmin):
    list_display = ('id', 'patient', 'doctor', 'created_by', 'created_at')
    search_fields = (
        'patient__first_name',
        'patient__last_name',
        'doctor__first_name',
        'doctor__last_name',
    )


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('id', 'patient', 'doctor', 'appointment_date', 'status')
    list_filter = ('status', 'appointment_date')
    search_fields = (
        'patient__first_name',
        'patient__last_name',
        'doctor__first_name',
        'doctor__last_name',
        'reason',
    )

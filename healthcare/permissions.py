"""Role-based access permissions for healthcare resources."""

from rest_framework import permissions

from accounts.models import User


def is_admin_or_staff(user):
    """Return True if the user is an admin, staff role, or Django staff/superuser."""
    return bool(
        user
        and user.is_authenticated
        and (user.is_staff or user.is_superuser or user.role in (User.Role.ADMIN, User.Role.STAFF))
    )


class DoctorPermission(permissions.BasePermission):
    """Authenticated users can manage and retrieve doctors."""

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        return bool(request.user and request.user.is_authenticated)


class PatientPermission(permissions.BasePermission):
    """
    Authenticated users can create patients and manage patients they created.
    Admins/staff can manage all patients.
    """

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if is_admin_or_staff(request.user):
            return True
        return obj.created_by == request.user or obj.user == request.user


class AppointmentPermission(permissions.BasePermission):
    """
    Admins/staff can manage all appointments.
    Doctors and patients can manage appointments linked to them or created by them.
    """

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated)

    def has_object_permission(self, request, view, obj):
        if is_admin_or_staff(request.user):
            return True
        return (
            obj.created_by == request.user
            or obj.doctor.user == request.user
            or obj.patient.user == request.user
        )

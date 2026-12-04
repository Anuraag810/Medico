"""Views for Doctor, Patient, Mapping, and Appointment management."""

from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User

from .models import Appointment, Doctor, Patient, PatientDoctorMapping
from .permissions import (
    AppointmentPermission,
    DoctorPermission,
    PatientPermission,
    is_admin_or_staff,
)
from .serializers import (
    AppointmentSerializer,
    DoctorSerializer,
    PatientDoctorMappingSerializer,
    PatientSerializer,
)


class DoctorViewSet(viewsets.ModelViewSet):
    """Manage doctor profiles, specializations, and availability."""

    queryset = Doctor.objects.select_related('user', 'created_by').all()
    serializer_class = DoctorSerializer
    permission_classes = (DoctorPermission,)
    filterset_fields = ('specialization', 'is_active')
    search_fields = ('first_name', 'last_name', 'email', 'specialization', 'license_number')
    ordering_fields = (
        'first_name',
        'last_name',
        'experience_years',
        'consultation_fee',
        'created_at',
    )

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(detail=True, methods=['get'])
    def patients(self, request, pk=None):
        """List patients assigned to this doctor (via assigned_doctor or mappings)."""
        doctor = self.get_object()
        qs = Patient.objects.filter(
            Q(assigned_doctor=doctor) | Q(doctor_mappings__doctor=doctor)
        ).distinct()
        if not is_admin_or_staff(request.user):
            qs = qs.filter(Q(created_by=request.user) | Q(user=request.user))
        serializer = PatientSerializer(qs, many=True)
        return Response(serializer.data)


class PatientViewSet(viewsets.ModelViewSet):
    """Manage patient records created by the authenticated user."""

    serializer_class = PatientSerializer
    permission_classes = (PatientPermission,)
    filterset_fields = ('gender', 'blood_group', 'assigned_doctor')
    search_fields = ('first_name', 'last_name', 'email', 'phone_number')
    ordering_fields = ('first_name', 'last_name', 'date_of_birth', 'created_at')

    def get_queryset(self):
        base_qs = Patient.objects.select_related('user', 'assigned_doctor', 'created_by')
        if getattr(self, 'swagger_fake_view', False):
            return base_qs.none()
        user = self.request.user
        if not user.is_authenticated:
            return base_qs.none()
        if is_admin_or_staff(user):
            return base_qs
        return base_qs.filter(Q(created_by=user) | Q(user=user))

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class MappingListCreateView(APIView):
    """Assign a doctor to a patient or retrieve all patient-doctor mappings."""

    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = PatientDoctorMappingSerializer

    @extend_schema(responses={200: PatientDoctorMappingSerializer(many=True)})
    def get(self, request):
        qs = PatientDoctorMapping.objects.select_related('patient', 'doctor', 'created_by')
        if not is_admin_or_staff(request.user):
            qs = qs.filter(
                Q(created_by=request.user)
                | Q(patient__created_by=request.user)
                | Q(patient__user=request.user)
            )
        serializer = PatientDoctorMappingSerializer(qs, many=True)
        return Response(serializer.data)

    @extend_schema(
        request=PatientDoctorMappingSerializer,
        responses={201: PatientDoctorMappingSerializer},
    )
    def post(self, request):
        serializer = PatientDoctorMappingSerializer(
            data=request.data,
            context={'request': request},
        )
        serializer.is_valid(raise_exception=True)
        mapping = serializer.save(created_by=request.user)
        return Response(
            PatientDoctorMappingSerializer(mapping).data,
            status=status.HTTP_201_CREATED,
        )


class MappingDetailView(APIView):
    """
    GET /api/mappings/<patient_id>/ - Get all doctors assigned to a specific patient.
    DELETE /api/mappings/<id>/ - Remove a doctor from a patient by mapping ID.
    """

    permission_classes = (permissions.IsAuthenticated,)
    serializer_class = PatientDoctorMappingSerializer

    @extend_schema(
        operation_id='mappings_by_patient_list',
        parameters=[
            OpenApiParameter(
                name='id',
                type=int,
                location=OpenApiParameter.PATH,
                description='Patient ID for GET (or Mapping ID for DELETE)',
            )
        ],
        responses={200: PatientDoctorMappingSerializer(many=True)},
    )
    def get(self, request, id):
        patient_qs = Patient.objects.all()
        if not is_admin_or_staff(request.user):
            patient_qs = patient_qs.filter(
                Q(created_by=request.user) | Q(user=request.user)
            )
        patient = get_object_or_404(patient_qs, id=id)
        mappings = PatientDoctorMapping.objects.select_related(
            'patient', 'doctor', 'created_by'
        ).filter(patient=patient)
        serializer = PatientDoctorMappingSerializer(mappings, many=True)
        return Response(serializer.data)

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name='id',
                type=int,
                location=OpenApiParameter.PATH,
                description='Mapping ID to delete',
            )
        ],
        responses={204: None},
    )
    def delete(self, request, id):
        mapping_qs = PatientDoctorMapping.objects.select_related('patient')
        if not is_admin_or_staff(request.user):
            mapping_qs = mapping_qs.filter(
                Q(created_by=request.user)
                | Q(patient__created_by=request.user)
                | Q(patient__user=request.user)
            )
        mapping = get_object_or_404(mapping_qs, id=id)
        mapping.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AppointmentViewSet(viewsets.ModelViewSet):
    """Schedule, update, and track patient-doctor appointments."""

    serializer_class = AppointmentSerializer
    permission_classes = (AppointmentPermission,)
    filterset_fields = ('status', 'doctor', 'patient')
    search_fields = (
        'reason',
        'patient__first_name',
        'patient__last_name',
        'doctor__first_name',
        'doctor__last_name',
    )
    ordering_fields = ('appointment_date', 'created_at')

    def get_queryset(self):
        base_qs = Appointment.objects.select_related('patient', 'doctor', 'created_by')
        if getattr(self, 'swagger_fake_view', False):
            return base_qs.none()
        user = self.request.user
        if not user.is_authenticated:
            return base_qs.none()
        if is_admin_or_staff(user):
            return base_qs
        return base_qs.filter(
            Q(created_by=user) | Q(doctor__user=user) | Q(patient__user=user)
        )

    def perform_create(self, serializer):
        user = self.request.user
        patient = serializer.validated_data['patient']
        if (
            not is_admin_or_staff(user)
            and user.role == User.Role.PATIENT
            and patient.user != user
            and patient.created_by != user
        ):
            raise ValidationError(
                {'patient': 'You can only book appointments for your own patient profile.'}
            )
        serializer.save(created_by=user)

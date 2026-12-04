"""URL routing for healthcare API endpoints."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AppointmentViewSet,
    DoctorViewSet,
    MappingDetailView,
    MappingListCreateView,
    PatientViewSet,
)

app_name = 'healthcare'

router = DefaultRouter()
router.register('doctors', DoctorViewSet, basename='doctor')
router.register('patients', PatientViewSet, basename='patient')
router.register('appointments', AppointmentViewSet, basename='appointment')

urlpatterns = [
    path('', include(router.urls)),
    path('mappings/', MappingListCreateView.as_view(), name='mapping-list-create'),
    path('mappings/<int:id>/', MappingDetailView.as_view(), name='mapping-detail'),
]

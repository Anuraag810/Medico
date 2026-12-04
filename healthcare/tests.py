"""Tests for Doctor, Patient, Patient-Doctor Mapping, and Appointment APIs."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Doctor, Patient

User = get_user_model()


class HealthcareAPITests(APITestCase):
    """Test suite for healthcare endpoints."""

    def setUp(self):
        self.user_a = User.objects.create_user(
            name='User A',
            email='usera@medico.com',
            password='Password123!',
        )
        self.user_b = User.objects.create_user(
            name='User B',
            email='userb@medico.com',
            password='Password123!',
        )

        self.doctors_url = reverse('healthcare:doctor-list')
        self.patients_url = reverse('healthcare:patient-list')
        self.mappings_url = reverse('healthcare:mapping-list-create')
        self.appointments_url = reverse('healthcare:appointment-list')

    def auth_as(self, user):
        token = str(RefreshToken.for_user(user).access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    def test_unauthenticated_access_rejected(self):
        self.assertEqual(
            self.client.get(self.doctors_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(self.patients_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.get(self.mappings_url).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_doctor_crud_authenticated_users(self):
        self.auth_as(self.user_a)
        doctor_payload = {
            'first_name': 'Meera',
            'last_name': 'Nair',
            'email': 'dr.meera@medico.com',
            'phone_number': '+919800000001',
            'specialization': 'Cardiology',
            'license_number': 'MED-1001',
            'experience_years': 10,
            'consultation_fee': '800.00',
        }
        res_create = self.client.post(self.doctors_url, doctor_payload, format='json')
        self.assertEqual(res_create.status_code, status.HTTP_201_CREATED)
        doctor_id = res_create.data['id']

        res_list = self.client.get(self.doctors_url)
        self.assertEqual(res_list.status_code, status.HTTP_200_OK)
        self.assertEqual(res_list.data['count'], 1)

        detail_url = reverse('healthcare:doctor-detail', args=[doctor_id])
        res_detail = self.client.get(detail_url)
        self.assertEqual(res_detail.status_code, status.HTTP_200_OK)

        res_put = self.client.put(
            detail_url,
            {**doctor_payload, 'consultation_fee': '950.00'},
            format='json',
        )
        self.assertEqual(res_put.status_code, status.HTTP_200_OK)
        self.assertEqual(res_put.data['consultation_fee'], '950.00')

        res_delete = self.client.delete(detail_url)
        self.assertEqual(res_delete.status_code, status.HTTP_204_NO_CONTENT)

    def test_patient_crud_scoped_to_creator(self):
        self.auth_as(self.user_a)
        p1_payload = {
            'first_name': 'Rahul',
            'last_name': 'Verma',
            'email': 'rahul@medico.com',
            'phone_number': '+919811111111',
            'date_of_birth': '1996-05-15',
            'gender': 'male',
            'blood_group': 'O+',
            'address': 'Mumbai, India',
        }
        p2_payload = {
            'first_name': 'Sneha',
            'last_name': 'Kapoor',
            'email': 'sneha@medico.com',
            'phone_number': '+919822222222',
            'date_of_birth': '1994-03-10',
            'gender': 'female',
            'blood_group': 'A+',
        }
        res1 = self.client.post(self.patients_url, p1_payload, format='json')
        res2 = self.client.post(self.patients_url, p2_payload, format='json')
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res2.status_code, status.HTTP_201_CREATED)
        patient_id = res1.data['id']

        res_list_a = self.client.get(self.patients_url)
        self.assertEqual(res_list_a.data['count'], 2)

        # User B does not see User A's patients
        self.auth_as(self.user_b)
        res_list_b = self.client.get(self.patients_url)
        self.assertEqual(res_list_b.data['count'], 0)
        detail_url = reverse('healthcare:patient-detail', args=[patient_id])
        self.assertEqual(
            self.client.get(detail_url).status_code,
            status.HTTP_404_NOT_FOUND,
        )

        # User A updates and deletes own patient
        self.auth_as(self.user_a)
        res_put = self.client.put(
            detail_url,
            {**p1_payload, 'address': 'Pune, India'},
            format='json',
        )
        self.assertEqual(res_put.status_code, status.HTTP_200_OK)
        self.assertEqual(res_put.data['address'], 'Pune, India')

        res_del = self.client.delete(detail_url)
        self.assertEqual(res_del.status_code, status.HTTP_204_NO_CONTENT)

    def test_patient_doctor_mapping_apis(self):
        doctor1 = Doctor.objects.create(
            first_name='Meera',
            last_name='Nair',
            email='dr.meera@medico.com',
            phone_number='+919800000001',
            specialization='Cardiology',
            license_number='MED-1001',
            created_by=self.user_a,
        )
        doctor2 = Doctor.objects.create(
            first_name='Vikram',
            last_name='Rao',
            email='dr.vikram@medico.com',
            phone_number='+919800000002',
            specialization='Orthopedics',
            license_number='MED-1002',
            created_by=self.user_a,
        )
        patient = Patient.objects.create(
            first_name='Rahul',
            last_name='Verma',
            email='rahul@medico.com',
            phone_number='+919811111111',
            date_of_birth='1996-05-15',
            gender='male',
            blood_group='O+',
            created_by=self.user_a,
        )

        # User B cannot map a doctor to User A's patient
        self.auth_as(self.user_b)
        res_forbidden = self.client.post(
            self.mappings_url,
            {'patient': patient.id, 'doctor': doctor1.id},
            format='json',
        )
        self.assertEqual(res_forbidden.status_code, status.HTTP_400_BAD_REQUEST)

        # User A assigns doctor1 and doctor2 to patient
        self.auth_as(self.user_a)
        res_map1 = self.client.post(
            self.mappings_url,
            {'patient': patient.id, 'doctor': doctor1.id, 'notes': 'Primary cardiologist'},
            format='json',
        )
        self.assertEqual(res_map1.status_code, status.HTTP_201_CREATED)
        mapping1_id = res_map1.data['id']

        res_map2 = self.client.post(
            self.mappings_url,
            {'patient': patient.id, 'doctor': doctor2.id},
            format='json',
        )
        self.assertEqual(res_map2.status_code, status.HTTP_201_CREATED)

        # Duplicate mapping rejected
        res_dup = self.client.post(
            self.mappings_url,
            {'patient': patient.id, 'doctor': doctor1.id},
            format='json',
        )
        self.assertEqual(res_dup.status_code, status.HTTP_400_BAD_REQUEST)

        # GET /api/mappings/ retrieves all mappings
        res_all = self.client.get(self.mappings_url)
        self.assertEqual(res_all.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_all.data), 2)

        # GET /api/mappings/<patient_id>/ retrieves doctors assigned to that patient
        res_patient_docs = self.client.get(
            reverse('healthcare:mapping-detail', args=[patient.id])
        )
        self.assertEqual(res_patient_docs.status_code, status.HTTP_200_OK)
        self.assertEqual(len(res_patient_docs.data), 2)
        doctor_ids = {item['doctor'] for item in res_patient_docs.data}
        self.assertEqual(doctor_ids, {doctor1.id, doctor2.id})

        # DELETE /api/mappings/<id>/ removes a doctor from the patient
        res_del = self.client.delete(
            reverse('healthcare:mapping-detail', args=[mapping1_id])
        )
        self.assertEqual(res_del.status_code, status.HTTP_204_NO_CONTENT)

        res_after = self.client.get(
            reverse('healthcare:mapping-detail', args=[patient.id])
        )
        self.assertEqual(len(res_after.data), 1)
        self.assertEqual(res_after.data[0]['doctor'], doctor2.id)

    def test_future_dob_rejected(self):
        self.auth_as(self.user_a)
        future_date = (timezone.localdate() + timedelta(days=10)).isoformat()
        res = self.client.post(
            self.patients_url,
            {
                'first_name': 'Test',
                'last_name': 'Future',
                'email': 'future@medico.com',
                'phone_number': '+919822222222',
                'date_of_birth': future_date,
                'gender': 'other',
                'blood_group': 'A+',
            },
            format='json',
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_swagger_docs_accessible(self):
        res_schema = self.client.get(reverse('schema'))
        self.assertEqual(res_schema.status_code, status.HTTP_200_OK)
        res_docs = self.client.get(reverse('swagger-ui'))
        self.assertEqual(res_docs.status_code, status.HTTP_200_OK)

    def test_case_insensitive_duplicate_patient_email_returns_400(self):
        self.auth_as(self.user_a)
        payload = {
            'first_name': 'Rahul',
            'last_name': 'Verma',
            'email': 'p1@x.com',
            'phone_number': '+919811111111',
            'date_of_birth': '1996-05-15',
            'gender': 'male',
            'blood_group': 'O+',
        }
        res_create = self.client.post(self.patients_url, payload, format='json')
        self.assertEqual(res_create.status_code, status.HTTP_201_CREATED)
        patient_id = res_create.data['id']

        res_dup = self.client.post(
            self.patients_url,
            {**payload, 'email': '  P1@X.COM  '},
            format='json',
        )
        self.assertEqual(res_dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', res_dup.data)

        # Updating the same patient with uppercase email should still succeed
        detail_url = reverse('healthcare:patient-detail', args=[patient_id])
        res_update_self = self.client.put(
            detail_url,
            {**payload, 'email': 'P1@X.COM', 'address': 'Delhi'},
            format='json',
        )
        self.assertEqual(res_update_self.status_code, status.HTTP_200_OK)
        self.assertEqual(res_update_self.data['email'], 'p1@x.com')

    def test_case_insensitive_duplicate_doctor_email_returns_400(self):
        self.auth_as(self.user_a)
        payload = {
            'first_name': 'Meera',
            'last_name': 'Nair',
            'email': 'd1@x.com',
            'phone_number': '+919800000001',
            'specialization': 'Cardiology',
            'license_number': 'MED-2001',
        }
        res_create = self.client.post(self.doctors_url, payload, format='json')
        self.assertEqual(res_create.status_code, status.HTTP_201_CREATED)
        doctor_id = res_create.data['id']

        res_dup = self.client.post(
            self.doctors_url,
            {**payload, 'email': '  D1@X.COM  ', 'license_number': 'MED-2002'},
            format='json',
        )
        self.assertEqual(res_dup.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', res_dup.data)

        # Updating the same doctor with uppercase email should still succeed
        detail_url = reverse('healthcare:doctor-detail', args=[doctor_id])
        res_update_self = self.client.put(
            detail_url,
            {**payload, 'email': 'D1@X.COM', 'experience_years': 5},
            format='json',
        )
        self.assertEqual(res_update_self.status_code, status.HTTP_200_OK)
        self.assertEqual(res_update_self.data['email'], 'd1@x.com')

    def test_invalid_phone_numbers_rejected(self):
        self.auth_as(self.user_a)
        patient_payload = {
            'first_name': 'Rahul',
            'last_name': 'Verma',
            'email': 'phonecheck@medico.com',
            'phone_number': 'abc',
            'date_of_birth': '1996-05-15',
            'gender': 'male',
            'blood_group': 'O+',
        }
        for bad_phone in ('abc', '123', '98111abc11', '12345678901234567', '---'):
            res_patient = self.client.post(
                self.patients_url,
                {**patient_payload, 'phone_number': bad_phone},
                format='json',
            )
            self.assertEqual(res_patient.status_code, status.HTTP_400_BAD_REQUEST)
            self.assertIn('phone_number', res_patient.data)

        res_bad_emergency = self.client.post(
            self.patients_url,
            {
                **patient_payload,
                'phone_number': '+91 98111-11111',
                'emergency_contact_phone': 'not-a-phone',
            },
            format='json',
        )
        self.assertEqual(res_bad_emergency.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('emergency_contact_phone', res_bad_emergency.data)

        res_doctor = self.client.post(
            self.doctors_url,
            {
                'first_name': 'Meera',
                'last_name': 'Nair',
                'email': 'docphone@medico.com',
                'phone_number': 'abc',
                'specialization': 'Cardiology',
                'license_number': 'MED-3001',
            },
            format='json',
        )
        self.assertEqual(res_doctor.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('phone_number', res_doctor.data)

    def test_patient_email_unique_per_creator_only(self):
        base_payload = {
            'first_name': 'Rahul',
            'last_name': 'Verma',
            'email': 'shared@example.com',
            'phone_number': '+919811111111',
            'date_of_birth': '1996-05-15',
            'gender': 'male',
            'blood_group': 'O+',
        }

        # User A creates patient with shared@example.com
        self.auth_as(self.user_a)
        res_a = self.client.post(self.patients_url, base_payload, format='json')
        self.assertEqual(res_a.status_code, status.HTTP_201_CREATED)

        # User B can also create a patient with the same email
        self.auth_as(self.user_b)
        res_b1 = self.client.post(
            self.patients_url,
            {**base_payload, 'email': 'SHARED@EXAMPLE.COM'},
            format='json',
        )
        self.assertEqual(res_b1.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res_b1.data['email'], 'shared@example.com')

        # User B cannot create a second patient with the same email
        res_b2 = self.client.post(self.patients_url, base_payload, format='json')
        self.assertEqual(res_b2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', res_b2.data)

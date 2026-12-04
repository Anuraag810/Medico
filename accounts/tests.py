"""Tests for user registration, login, JWT refresh, logout, and profile."""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthenticationTests(APITestCase):
    """Test suite for accounts authentication endpoints."""

    def setUp(self):
        self.register_url = reverse('accounts:register')
        self.login_url = reverse('accounts:login')
        self.logout_url = reverse('accounts:logout')
        self.refresh_url = reverse('accounts:token-refresh')
        self.profile_url = reverse('accounts:profile')

        self.patient_payload = {
            'name': 'Aarav Sharma',
            'email': 'patient@example.com',
            'password': 'StrongPassword123!',
        }

    def test_register_user_with_name_email_password(self):
        response = self.client.post(self.register_url, self.patient_payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertIn('tokens', response.data)
        self.assertEqual(response.data['user']['name'], 'Aarav Sharma')
        self.assertEqual(response.data['user']['email'], 'patient@example.com')

    def test_register_cannot_escalate_to_admin(self):
        payload = {**self.patient_payload, 'email': 'hacker@example.com', 'role': 'admin'}
        response = self.client.post(self.register_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_password_mismatch_when_confirm_provided(self):
        payload = {**self.patient_payload, 'password_confirm': 'DifferentPass123!'}
        response = self.client.post(self.register_url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_register_duplicate_email_fails(self):
        self.client.post(self.register_url, self.patient_payload, format='json')
        response = self.client.post(self.register_url, self.patient_payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_and_profile_access(self):
        self.client.post(self.register_url, self.patient_payload, format='json')

        login_response = self.client.post(
            self.login_url,
            {'email': 'PATIENT@example.com', 'password': 'StrongPassword123!'},
            format='json',
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        access_token = login_response.data['access']

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        profile_response = self.client.get(self.profile_url)
        self.assertEqual(profile_response.status_code, status.HTTP_200_OK)
        self.assertEqual(profile_response.data['email'], 'patient@example.com')

        update_response = self.client.patch(
            self.profile_url,
            {'phone_number': '+919999999999'},
            format='json',
        )
        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data['phone_number'], '+919999999999')

    def test_login_invalid_credentials(self):
        self.client.post(self.register_url, self.patient_payload, format='json')
        response = self.client.post(
            self.login_url,
            {'email': 'patient@example.com', 'password': 'WrongPassword!'},
            format='json',
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_token_refresh_and_logout_blacklist(self):
        reg_response = self.client.post(self.register_url, self.patient_payload, format='json')
        access = reg_response.data['access']
        refresh = reg_response.data['refresh']

        refresh_response = self.client.post(
            self.refresh_url,
            {'refresh': refresh},
            format='json',
        )
        self.assertEqual(refresh_response.status_code, status.HTTP_200_OK)
        new_refresh = refresh_response.data['refresh']

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        logout_response = self.client.post(
            self.logout_url,
            {'refresh': new_refresh},
            format='json',
        )
        self.assertEqual(logout_response.status_code, status.HTTP_200_OK)

        reuse_response = self.client.post(
            self.refresh_url,
            {'refresh': new_refresh},
            format='json',
        )
        self.assertEqual(reuse_response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_invalid_phone_number_rejected_on_register_and_profile(self):
        res_reg = self.client.post(
            self.register_url,
            {**self.patient_payload, 'email': 'badphone@example.com', 'phone_number': 'abc'},
            format='json',
        )
        self.assertEqual(res_reg.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('phone_number', res_reg.data)

        reg_ok = self.client.post(self.register_url, self.patient_payload, format='json')
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {reg_ok.data['access']}")
        res_profile = self.client.patch(
            self.profile_url,
            {'phone_number': 'abc'},
            format='json',
        )
        self.assertEqual(res_profile.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('phone_number', res_profile.data)

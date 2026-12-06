from django.test import TestCase
from django.urls import reverse

from .models import AppUser, Barangay


class AccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.barangay = Barangay.objects.create(
            name="Mabolo", city="Cebu City", is_pilot=True
        )
        cls.resident = AppUser.objects.create_user(
            email="resident@example.com",
            password="Strong#Pass123",
            full_name="Resident One",
            barangay=cls.barangay,
        )
        cls.second = AppUser.objects.create_user(
            email="second@example.com",
            password="Strong#Pass123",
            full_name="Second User",
            barangay=cls.barangay,
        )

    def registration_data(self, **overrides):
        data = {
            "full_name": "New Person",
            "email": "new@example.com",
            "phone": "",
            "barangay": self.barangay.pk,
            "password1": "Strong#Pass123",
            "password2": "Strong#Pass123",
        }
        data.update(overrides)
        return data

    def test_valid_registration_hashes_password(self):
        response = self.client.post(reverse("register"), self.registration_data())
        self.assertRedirects(response, reverse("login"))
        user = AppUser.objects.get(email="new@example.com")
        self.assertNotEqual(user.password, "Strong#Pass123")
        self.assertTrue(user.check_password("Strong#Pass123"))

    def test_duplicate_email_is_rejected(self):
        response = self.client.post(
            reverse("register"),
            self.registration_data(email="RESIDENT@example.com"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AppUser.objects.filter(email__iexact="resident@example.com").count(), 1)

    def test_password_mismatch_is_rejected(self):
        response = self.client.post(
            reverse("register"), self.registration_data(password2="Different#Pass1")
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(AppUser.objects.filter(email="new@example.com").exists())

    def test_invalid_login_shows_error(self):
        response = self.client.post(
            reverse("login"),
            {"username": "resident@example.com", "password": "wrong-password"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Invalid email or password")

    def test_profile_requires_login(self):
        url = reverse("profile")
        response = self.client.get(url)
        self.assertRedirects(
            response, f"{reverse('login')}?next={url}", fetch_redirect_response=False
        )

    def test_resident_cannot_open_admin_dashboard(self):
        self.client.force_login(self.resident)
        response = self.client.get(reverse("admin_dashboard"))
        self.assertRedirects(
            response, reverse("dashboard"), fetch_redirect_response=False
        )

    def test_profile_edit_changes_only_own_record(self):
        self.client.force_login(self.resident)
        self.client.post(
            reverse("profile_edit"),
            {
                "full_name": "Renamed Resident",
                "email": "resident@example.com",
                "phone": "",
                "barangay": self.resident.barangay_id,
            },
        )
        self.resident.refresh_from_db()
        self.second.refresh_from_db()
        self.assertEqual(self.resident.full_name, "Renamed Resident")
        self.assertEqual(self.second.full_name, "Second User")

    def test_profile_email_cannot_duplicate_another_account(self):
        self.client.force_login(self.resident)
        response = self.client.post(
            reverse("profile_edit"),
            {
                "full_name": "Resident One",
                "email": "second@example.com",
                "phone": "",
                "barangay": self.barangay.pk,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already exists")
        self.resident.refresh_from_db()
        self.assertEqual(self.resident.email, "resident@example.com")

    def test_profile_edit_can_change_barangay(self):
        new_barangay = Barangay.objects.create(
            name="Lahug", city="Cebu City", is_pilot=True
        )
        self.client.force_login(self.resident)
        self.client.post(
            reverse("profile_edit"),
            {
                "full_name": "Resident One",
                "email": "resident@example.com",
                "phone": "",
                "barangay": new_barangay.pk,
            },
        )
        self.resident.refresh_from_db()
        self.assertEqual(self.resident.barangay, new_barangay)

    def test_password_change_requires_login(self):
        url = reverse("password_change")
        response = self.client.get(url)
        self.assertRedirects(
            response, f"{reverse('login')}?next={url}", fetch_redirect_response=False
        )

    def test_user_can_change_own_password(self):
        self.client.force_login(self.resident)
        response = self.client.post(
            reverse("password_change"),
            {
                "old_password": "Strong#Pass123",
                "new_password1": "Another#Pass456",
                "new_password2": "Another#Pass456",
            },
        )
        self.assertRedirects(response, reverse("profile"))
        self.resident.refresh_from_db()
        self.assertTrue(self.resident.check_password("Another#Pass456"))

    def test_wrong_old_password_is_rejected(self):
        self.client.force_login(self.resident)
        response = self.client.post(
            reverse("password_change"),
            {
                "old_password": "wrong-password",
                "new_password1": "Another#Pass456",
                "new_password2": "Another#Pass456",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.resident.refresh_from_db()
        self.assertTrue(self.resident.check_password("Strong#Pass123"))
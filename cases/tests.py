import tempfile
from io import BytesIO

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from accounts.models import AppUser, Barangay

from .models import AnimalCase, CasePhoto, CaseStatusHistory

TEMP_MEDIA = tempfile.mkdtemp()


def make_image(name="photo.jpg"):
    buffer = BytesIO()
    Image.new("RGB", (20, 20), "white").save(buffer, "JPEG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/jpeg")


def make_case(reporter, barangay, **overrides):
    data = {
        "reporter": reporter,
        "barangay": barangay,
        "case_type": "needs_help",
        "animal_type": "dog",
        "description": "A dog needs help near the road.",
        "urgency_level": "medium",
        "latitude": "10.318000",
        "longitude": "123.915000",
    }
    data.update(overrides)
    case = AnimalCase.objects.create(**data)
    CaseStatusHistory.objects.create(
        case=case, changed_by=reporter, old_status=None, new_status=case.status
    )
    return case


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class CaseTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.barangay = Barangay.objects.create(
            name="Mabolo", city="Cebu City", is_pilot=True
        )
        cls.owner = AppUser.objects.create_user(
            email="owner@example.com",
            password="Strong#Pass123",
            full_name="Owner One",
            barangay=cls.barangay,
        )
        cls.other = AppUser.objects.create_user(
            email="other@example.com",
            password="Strong#Pass123",
            full_name="Other Two",
            barangay=cls.barangay,
        )
        cls.admin = AppUser.objects.create_user(
            email="admin@example.com",
            password="Strong#Pass123",
            full_name="Admin Three",
            barangay=cls.barangay,
            role=AppUser.Role.ADMIN,
        )

    def payload(self, **overrides):
        data = {
            "barangay": self.barangay.pk,
            "case_type": "lost",
            "animal_type": "cat",
            "urgency_level": "high",
            "description": "A grey cat is lost near the church.",
            "latitude": "10.318000",
            "longitude": "123.915000",
            "address_note": "Near the church",
            "photos": make_image(),
        }
        data.update(overrides)
        return data


class CaseCreateTests(CaseTestBase):
    def test_valid_case_is_saved_with_history_and_photo(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("case_create"), self.payload())
        case = AnimalCase.objects.get()
        self.assertRedirects(response, case.get_absolute_url())
        self.assertEqual(case.reporter, self.owner)
        self.assertEqual(case.status, AnimalCase.Status.OPEN)
        self.assertEqual(case.status_history.count(), 1)
        self.assertEqual(CasePhoto.objects.filter(case=case).count(), 1)

    def test_short_description_is_rejected(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("case_create"), self.payload(description="short")
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AnimalCase.objects.count(), 0)
        self.assertIn("description", response.context["form"].errors)

    def test_case_without_photo_is_rejected(self):
        self.client.force_login(self.owner)
        data = self.payload()
        del data["photos"]
        response = self.client.post(reverse("case_create"), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AnimalCase.objects.count(), 0)
        self.assertIn("photos", response.context["form"].errors)

    def test_pin_outside_pilot_area_is_rejected(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("case_create"),
            self.payload(latitude="14.599500", longitude="120.984200"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AnimalCase.objects.count(), 0)

    def test_daily_post_limit_is_enforced(self):
        for _ in range(10):
            make_case(self.owner, self.barangay)
        self.client.force_login(self.owner)
        response = self.client.post(reverse("case_create"), self.payload())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AnimalCase.objects.count(), 10)

    def test_admin_cannot_post_cases(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("case_create"))
        self.assertRedirects(
            response, reverse("dashboard"), fetch_redirect_response=False
        )


class CaseAccessTests(CaseTestBase):
    def setUp(self):
        self.case = make_case(self.owner, self.barangay)

    def test_login_required_for_case_pages(self):
        urls = [
            reverse("case_list"),
            reverse("case_create"),
            reverse("case_community"),
            reverse("case_detail", args=[self.case.pk]),
            reverse("case_edit", args=[self.case.pk]),
        ]
        for url in urls:
            response = self.client.get(url)
            self.assertRedirects(
                response,
                f"{reverse('login')}?next={url}",
                fetch_redirect_response=False,
            )

    def test_other_user_cannot_edit_case(self):
        self.client.force_login(self.other)
        url = reverse("case_edit", args=[self.case.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(
            self.client.post(url, self.payload(description="Changed text here")).status_code,
            404,
        )
        self.case.refresh_from_db()
        self.assertNotEqual(self.case.description, "Changed text here")

    def test_other_user_cannot_delete_case(self):
        self.client.force_login(self.other)
        response = self.client.post(reverse("case_delete", args=[self.case.pk]))
        self.assertEqual(response.status_code, 404)
        self.case.refresh_from_db()
        self.assertFalse(self.case.is_hidden)

    def test_other_user_cannot_change_status(self):
        self.client.force_login(self.other)
        self.client.post(
            reverse("case_status", args=[self.case.pk]), {"status": "being_handled"}
        )
        self.case.refresh_from_db()
        self.assertEqual(self.case.status, AnimalCase.Status.OPEN)

    def test_other_user_cannot_moderate_case(self):
        self.client.force_login(self.other)
        self.client.post(reverse("case_moderate", args=[self.case.pk]))
        self.case.refresh_from_db()
        self.assertFalse(self.case.is_hidden)

    def test_unknown_case_returns_404(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("case_detail", args=[99999]))
        self.assertEqual(response.status_code, 404)

    def test_hidden_case_is_404_for_users_but_visible_to_admin(self):
        self.case.is_hidden = True
        self.case.save(update_fields=["is_hidden"])
        url = reverse("case_detail", args=[self.case.pk])
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(url).status_code, 200)


class CaseStatusAndDeleteTests(CaseTestBase):
    def setUp(self):
        self.case = make_case(self.owner, self.barangay)
        self.client.force_login(self.owner)
        self.status_url = reverse("case_status", args=[self.case.pk])

    def test_status_moves_forward_and_records_history(self):
        self.client.post(self.status_url, {"status": "being_handled"})
        self.client.post(self.status_url, {"status": "resolved"})
        self.case.refresh_from_db()
        self.assertEqual(self.case.status, AnimalCase.Status.RESOLVED)
        self.assertIsNotNone(self.case.resolved_at)
        self.assertEqual(self.case.status_history.count(), 3)

    def test_status_cannot_skip_a_step(self):
        self.client.post(self.status_url, {"status": "resolved"})
        self.case.refresh_from_db()
        self.assertEqual(self.case.status, AnimalCase.Status.OPEN)
        self.assertEqual(self.case.status_history.count(), 1)

    def test_status_change_rejects_get(self):
        response = self.client.get(self.status_url)
        self.assertEqual(response.status_code, 405)

    def test_resolved_case_cannot_be_edited(self):
        self.case.status = AnimalCase.Status.RESOLVED
        self.case.save(update_fields=["status"])
        response = self.client.get(reverse("case_edit", args=[self.case.pk]))
        self.assertRedirects(
            response, self.case.get_absolute_url(), fetch_redirect_response=False
        )

    def test_admin_can_reopen_resolved_case(self):
        self.case.status = AnimalCase.Status.RESOLVED
        self.case.save(update_fields=["status"])
        self.client.force_login(self.admin)
        self.client.post(self.status_url, {"status": "open"})
        self.case.refresh_from_db()
        self.assertEqual(self.case.status, AnimalCase.Status.OPEN)

    def test_delete_asks_for_confirmation_then_soft_deletes(self):
        url = reverse("case_delete", args=[self.case.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.case.refresh_from_db()
        self.assertFalse(self.case.is_hidden)
        self.client.post(url)
        self.case.refresh_from_db()
        self.assertTrue(self.case.is_hidden)
        self.assertTrue(AnimalCase.objects.filter(pk=self.case.pk).exists())

class BarangayPinTests(CaseTestBase):
    def setUp(self):
        self.barangay.center_latitude = "10.316000"
        self.barangay.center_longitude = "123.915000"
        self.barangay.radius_km = "1.50"
        self.barangay.save()
        self.client.force_login(self.owner)

    def test_pin_near_barangay_center_is_accepted(self):
        self.client.post(reverse("case_create"), self.payload())
        self.assertEqual(AnimalCase.objects.count(), 1)

    def test_pin_in_city_but_far_from_barangay_is_rejected(self):
        response = self.client.post(
            reverse("case_create"),
            self.payload(latitude="10.440000", longitude="123.800000"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AnimalCase.objects.count(), 0)
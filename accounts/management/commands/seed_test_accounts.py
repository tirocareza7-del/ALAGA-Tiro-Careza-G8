from django.core.management.base import BaseCommand

from accounts.models import AppUser, Barangay

ACCOUNTS = [
    ("admin.test@example.com", "Test Admin", AppUser.Role.ADMIN),
    ("resident.test@example.com", "Test Resident", AppUser.Role.USER),
]
PASSWORD = "Test@12345"


class Command(BaseCommand):
    help = "Create throwaway test accounts (safe to run twice)."

    def handle(self, *args, **options):
        barangay = Barangay.objects.filter(is_pilot=True).first()
        if barangay is None:
            self.stdout.write("Run seed_barangays first.")
            return
        for email, name, role in ACCOUNTS:
            if AppUser.objects.filter(email=email).exists():
                self.stdout.write(f"Already exists: {email}")
                continue
            AppUser.objects.create_user(
                email=email,
                password=PASSWORD,
                full_name=name,
                barangay=barangay,
                role=role,
                is_verified=True,
            )
            self.stdout.write(f"Created: {email}")
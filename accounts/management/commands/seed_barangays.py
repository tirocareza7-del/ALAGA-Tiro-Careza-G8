from django.core.management.base import BaseCommand

from accounts.models import Barangay

PILOT_BARANGAYS = {
    "Lahug": ("10.333000", "123.906000"),
    "Guadalupe": ("10.322000", "123.897000"),
    "Mabolo": ("10.316000", "123.915000"),
}


class Command(BaseCommand):
    help = "Create or update the pilot barangays (safe to run twice)."

    def handle(self, *args, **options):
        for name, (lat, lng) in PILOT_BARANGAYS.items():
            _, created = Barangay.objects.update_or_create(
                name=name,
                defaults={
                    "city": "Cebu City",
                    "is_pilot": True,
                    "center_latitude": lat,
                    "center_longitude": lng,
                    "radius_km": "1.50",
                },
            )
            self.stdout.write(f"{'Created' if created else 'Updated'}: {name}")
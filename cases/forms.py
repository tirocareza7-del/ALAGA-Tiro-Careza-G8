import math

from django import forms
from django.utils import timezone

from accounts.models import Barangay

from .models import AnimalCase, CasePhoto

MAX_PHOTOS = 3
MAX_PHOTO_MB = 5
MAX_CASES_PER_DAY = 10
PILOT_MIN_LAT, PILOT_MAX_LAT = 10.20, 10.50
PILOT_MIN_LNG, PILOT_MAX_LNG = 123.70, 124.00


def distance_km(lat1, lng1, lat2, lng2):
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def add_bootstrap_classes(form):
    for field in form.fields.values():
        css = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
        field.widget.attrs["class"] = css


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput())
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            return [single(d, initial) for d in data if d]
        return [single(data, initial)] if data else []


class CaseForm(forms.ModelForm):
    barangay = forms.ModelChoiceField(
        queryset=Barangay.objects.filter(is_pilot=True),
        empty_label="Select a barangay",
    )
    photos = MultipleImageField(
        required=False,
        label="Photos",
        help_text=(
            f"A case needs 1 to {MAX_PHOTOS} photos (max {MAX_PHOTO_MB} MB each). "
            "To pick several at once, hold Ctrl (or Shift) while clicking the photos."
        ),
    )
    remove_photos = forms.ModelMultipleChoiceField(
        queryset=CasePhoto.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = AnimalCase
        fields = [
            "barangay", "case_type", "animal_type", "urgency_level",
            "description", "latitude", "longitude", "address_note",
        ]
        labels = {
            "case_type": "What happened?",
            "animal_type": "Animal",
            "urgency_level": "Urgency",
            "address_note": "Landmark or address hint",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "latitude": forms.NumberInput(attrs={"step": "0.000001"}),
            "longitude": forms.NumberInput(attrs={"step": "0.000001"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        add_bootstrap_classes(self)
        self.fields["case_type"].choices = [("", "Select...")] + list(
            AnimalCase.CaseType.choices
        )
        self.fields["animal_type"].choices = [("", "Select...")] + list(
            AnimalCase.AnimalType.choices
        )
        self.fields["urgency_level"].choices = [("", "Select...")] + list(
            AnimalCase.Urgency.choices
        )
        if self.instance.pk:
            self.fields["remove_photos"].queryset = self.instance.photos.all()
        else:
            del self.fields["remove_photos"]
            if user:
                self.fields["barangay"].initial = user.barangay_id

    def clean_description(self):
        text = self.cleaned_data["description"].strip()
        if len(text) < 10:
            raise forms.ValidationError(
                "Please describe the situation in at least 10 characters."
            )
        return text

    def clean_photos(self):
        photos = [p for p in (self.cleaned_data.get("photos") or []) if p]
        for p in photos:
            if p.size > MAX_PHOTO_MB * 1024 * 1024:
                raise forms.ValidationError(
                    f"'{p.name}' is larger than {MAX_PHOTO_MB} MB."
                )
        return photos

    def clean(self):
        cleaned = super().clean()

        lat, lng = cleaned.get("latitude"), cleaned.get("longitude")
        barangay = cleaned.get("barangay")
        if lat is not None and lng is not None:
            inside_city = (
                PILOT_MIN_LAT <= float(lat) <= PILOT_MAX_LAT
                and PILOT_MIN_LNG <= float(lng) <= PILOT_MAX_LNG
            )
            if not inside_city:
                self.add_error(
                    "latitude",
                    "The pin must be inside the pilot area (Cebu City). "
                    "Click the map to place it.",
                )
            elif (
                barangay is not None
                and barangay.center_latitude is not None
                and barangay.center_longitude is not None
            ):
                away = distance_km(
                    float(lat),
                    float(lng),
                    float(barangay.center_latitude),
                    float(barangay.center_longitude),
                )
                if away > float(barangay.radius_km):
                    self.add_error(
                        "latitude",
                        f"The pin must be within {barangay.radius_km} km of "
                        f"{barangay.name}. Click the map to place it.",
                    )

        if "photos" in cleaned:
            editing = bool(self.instance.pk)
            removed = len(cleaned.get("remove_photos") or [])
            kept = self.instance.photos.count() - removed if editing else 0
            total = kept + len(cleaned["photos"])
            if total < 1:
                self.add_error(
                    "photos",
                    "A case must keep at least 1 photo."
                    if editing
                    else "Please upload at least 1 photo.",
                )
            elif total > MAX_PHOTOS:
                self.add_error(
                    "photos", f"A case can have at most {MAX_PHOTOS} photos."
                )

        if self.user and not self.instance.pk:
            start_of_day = timezone.localtime().replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            posted_today = AnimalCase.objects.filter(
                reporter=self.user, posted_at__gte=start_of_day
            ).count()
            if posted_today >= MAX_CASES_PER_DAY:
                raise forms.ValidationError(
                    f"You have reached the limit of {MAX_CASES_PER_DAY} case posts per day."
                )
        return cleaned


class CaseFilterForm(forms.Form):
    q = forms.CharField(required=False, label="Search", widget=forms.TextInput(
        attrs={"placeholder": "Search descriptions..."}))
    case_type = forms.ChoiceField(
        required=False, label="Type",
        choices=[("", "All types")] + list(AnimalCase.CaseType.choices))
    urgency_level = forms.ChoiceField(
        required=False, label="Urgency",
        choices=[("", "Any urgency")] + list(AnimalCase.Urgency.choices))
    status = forms.ChoiceField(
        required=False, label="Status",
        choices=[("", "Any status")] + list(AnimalCase.Status.choices))
    barangay = forms.ModelChoiceField(
        required=False, label="Barangay", empty_label="All barangays",
        queryset=Barangay.objects.filter(is_pilot=True))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = (
                "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            )
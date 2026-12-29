import secrets
import string
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

class Movie(models.Model):
    title = models.CharField(max_length=180)
    slug = models.SlugField(unique=True)
    synopsis = models.TextField()
    poster_url = models.URLField(blank=True)
    backdrop_url = models.URLField(blank=True)
    genre = models.CharField(max_length=120, blank=True)
    runtime_minutes = models.PositiveSmallIntegerField(default=120)
    age_rating = models.CharField(max_length=12, default="PG-13")
    release_date = models.DateField(null=True, blank=True)
    is_published = models.BooleanField(default=False)
    featured = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-featured", "title"]
    def __str__(self):
        return self.title

class Hall(models.Model):
    name = models.CharField(max_length=80, unique=True)
    is_active = models.BooleanField(default=True)
    class Meta:
        ordering = ["name"]
    def __str__(self):
        return self.name

class Seat(models.Model):
    class Tier(models.TextChoices):
        NORMAL = "NORMAL", "Normal"
        PREMIUM = "PREMIUM", "Premium"
        VIP = "VIP", "VIP"
    hall = models.ForeignKey(Hall, on_delete=models.CASCADE, related_name="seats")
    row = models.CharField(max_length=2)
    number = models.PositiveSmallIntegerField()
    tier = models.CharField(max_length=10, choices=Tier.choices)
    price = models.PositiveIntegerField(help_text="Price in Tanzanian shillings (TZS).")
    class Meta:
        ordering = ["row", "number"]
        constraints = [
            models.UniqueConstraint(fields=["hall","row","number"], name="unique_physical_seat"),
            models.CheckConstraint(condition=Q(number__gte=1), name="seat_number_positive"),
            models.CheckConstraint(condition=Q(price__gt=0), name="seat_price_positive"),
        ]
    def __str__(self):
        return f"{self.hall} · {self.row}{self.number}"

class Screening(models.Model):
    movie = models.ForeignKey(Movie, on_delete=models.PROTECT, related_name="screenings")
    hall = models.ForeignKey(Hall, on_delete=models.PROTECT, related_name="screenings")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    is_published = models.BooleanField(default=False)
    class Meta:
        ordering = ["starts_at"]
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=models.F("starts_at")), name="screening_end_after_start")]
        indexes = [models.Index(fields=["is_published","starts_at"],name="cinema_scre_is_pub_9e2a34_idx")]
    def clean(self):
        super().clean()
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at":"Screening must end after it starts."})
        if self.hall_id and self.starts_at and self.ends_at:
            conflicts = Screening.objects.filter(
                hall_id=self.hall_id, starts_at__lt=self.ends_at, ends_at__gt=self.starts_at
            ).exclude(pk=self.pk)
            if conflicts.exists():
                raise ValidationError("This hall already has a screening during the selected time.")
    def __str__(self):
        return f"{self.movie} · {timezone.localtime(self.starts_at):%d %b %Y %H:%M}"

def reservation_reference():
    alphabet = string.ascii_uppercase + string.digits
    return "CV-" + "".join(secrets.choice(alphabet) for _ in range(10))

def booking_reference():
    alphabet = string.ascii_uppercase + string.digits
    return "CVB-" + "".join(secrets.choice(alphabet) for _ in range(10))

class Reservation(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Confirmed"
        CANCELLED = "CANCELLED", "Cancelled"
    reference = models.CharField(max_length=13, unique=True, default=reservation_reference, editable=False)
    booking_reference = models.CharField(max_length=14, default=booking_reference, editable=False, db_index=True)
    screening = models.ForeignKey(Screening, on_delete=models.PROTECT, related_name="reservations")
    seat = models.ForeignKey(Seat, on_delete=models.PROTECT, related_name="reservations")
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reservations")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.CONFIRMED)
    price_snapshot = models.PositiveIntegerField(help_text="Price snapshot in TZS.")
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["screening","seat"], condition=Q(status="CONFIRMED"), name="unique_active_screening_seat"),
            models.CheckConstraint(condition=Q(price_snapshot__gt=0), name="reservation_price_positive"),
        ]
        indexes = [models.Index(fields=["customer","created_at"],name="cinema_res_customer_9e8d37_idx")]
    def clean(self):
        super().clean()
        if self.screening_id and self.seat_id and self.screening.hall_id != self.seat.hall_id:
            raise ValidationError({"seat":"This seat does not belong to the screening hall."})
    def __str__(self):
        return f"{self.reference} · {self.seat} · {self.status}"

from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from .models import Hall, Movie, Reservation, Screening, Seat

User = get_user_model()

class CinemaFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="viewer",password="a-strong-test-password")
        self.movie = Movie.objects.create(title="Test Film",slug="test-film",synopsis="A test synopsis.",is_published=True)
        self.hall = Hall.objects.create(name="Test Hall")
        self.seat = Seat.objects.create(hall=self.hall,row="A",number=1,tier=Seat.Tier.NORMAL,price=8000)
        self.screening = Screening.objects.create(
            movie=self.movie,hall=self.hall,starts_at=timezone.now()+timedelta(days=2),
            ends_at=timezone.now()+timedelta(days=2,hours=2),is_published=True
        )

    def test_home_lists_published_movie(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response,"Test Film")

    def test_private_seat_map_requires_login(self):
        response = self.client.get(reverse("seat_selection",args=[self.screening.pk]))
        self.assertEqual(response.status_code,302)
        self.assertIn(reverse("login"),response.url)

    def test_authenticated_customer_can_reserve_a_seat(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("seat_selection",args=[self.screening.pk]),{"seats":[self.seat.pk]})
        self.assertEqual(response.status_code,302)
        reservation = Reservation.objects.get(screening=self.screening,seat=self.seat)
        self.assertEqual(reservation.customer,self.user)
        self.assertEqual(reservation.price_snapshot,8000)
        self.assertEqual(response.url,reverse("reservation_detail",args=[reservation.reference]))

    def test_database_prevents_duplicate_active_reservation(self):
        Reservation.objects.create(screening=self.screening,seat=self.seat,customer=self.user,price_snapshot=8000)
        other = User.objects.create_user(username="other",password="another-strong-password")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Reservation.objects.create(screening=self.screening,seat=self.seat,customer=other,price_snapshot=8000)

    def test_cancelled_seat_can_be_reserved_again(self):
        first = Reservation.objects.create(screening=self.screening,seat=self.seat,customer=self.user,price_snapshot=8000)
        first.status=Reservation.Status.CANCELLED
        first.cancelled_at=timezone.now()
        first.save(update_fields=["status","cancelled_at"])
        other = User.objects.create_user(username="other",password="another-strong-password")
        second = Reservation.objects.create(screening=self.screening,seat=self.seat,customer=other,price_snapshot=8000)
        self.assertNotEqual(first.pk,second.pk)

    def test_reservation_reference_is_not_sequential(self):
        first = Reservation.objects.create(screening=self.screening,seat=self.seat,customer=self.user,price_snapshot=8000)
        self.assertTrue(first.reference.startswith("CV-"))
        self.assertEqual(len(first.reference),13)

    def test_customer_can_register_and_is_logged_in(self):
        response = self.client.post(reverse("signup"), {
            "username": "newviewer",
            "email": "viewer@example.test",
            "password1": "V3ry$trong!UniquePassword",
            "password2": "V3ry$trong!UniquePassword",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username="newviewer", email="viewer@example.test").exists())
        self.assertIn("_auth_user_id", self.client.session)

    def test_customer_cannot_view_another_customers_reservation(self):
        reservation = Reservation.objects.create(
            screening=self.screening, seat=self.seat, customer=self.user, price_snapshot=8000
        )
        other = User.objects.create_user(username="intruder", password="another-strong-password")
        self.client.force_login(other)
        response = self.client.get(reverse("reservation_detail", args=[reservation.reference]))
        self.assertEqual(response.status_code, 404)

    def test_same_hall_cannot_have_overlapping_screenings(self):
        from django.core.exceptions import ValidationError
        overlapping = Screening(
            movie=self.movie, hall=self.hall,
            starts_at=self.screening.starts_at + timedelta(minutes=30),
            ends_at=self.screening.ends_at + timedelta(hours=1),
        )
        with self.assertRaises(ValidationError):
            overlapping.full_clean()

    def test_bootstrap_command_creates_exact_121_seat_layout(self):
        call_command("bootstrap_hall", verbosity=0)
        hall = Hall.objects.get(name="Grand Hall")
        self.assertEqual(hall.seats.count(), 121)
        self.assertEqual(hall.seats.filter(tier=Seat.Tier.NORMAL, price=8000).count(), 55)
        self.assertEqual(hall.seats.filter(tier=Seat.Tier.PREMIUM, price=12000).count(), 33)
        self.assertEqual(hall.seats.filter(tier=Seat.Tier.VIP, price=18000).count(), 33)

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
        self.second_seat = Seat.objects.create(hall=self.hall,row="A",number=2,tier=Seat.Tier.NORMAL,price=8000)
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

    def test_multi_seat_selection_creates_one_grouped_booking(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("seat_selection", args=[self.screening.pk]), {
            "seats": [self.seat.pk, self.second_seat.pk]
        })
        self.assertEqual(response.status_code, 302)
        reservations = Reservation.objects.filter(customer=self.user)
        self.assertEqual(reservations.count(), 2)
        self.assertEqual(reservations.values("booking_reference").distinct().count(), 1)
        detail = self.client.get(response.url)
        self.assertContains(detail, "A1")
        self.assertContains(detail, "A2")
        self.assertContains(detail, "TZS 16000")

    def test_cancelling_grouped_booking_releases_every_seat(self):
        self.client.force_login(self.user)
        self.client.post(reverse("seat_selection", args=[self.screening.pk]), {
            "seats": [self.seat.pk, self.second_seat.pk]
        })
        first = Reservation.objects.get(customer=self.user, seat=self.seat)
        self.client.post(reverse("reservation_detail", args=[first.reference]))
        self.assertEqual(
            Reservation.objects.filter(customer=self.user, status=Reservation.Status.CANCELLED).count(), 2
        )
        self.assertEqual(
            Reservation.objects.filter(customer=self.user, status=Reservation.Status.CONFIRMED).count(), 0
        )

    def test_customer_history_displays_grouped_booking_once(self):
        self.client.force_login(self.user)
        self.client.post(reverse("seat_selection", args=[self.screening.pk]), {
            "seats": [self.seat.pk, self.second_seat.pk]
        })
        response = self.client.get(reverse("my_reservations"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["reservations"]), 1)
        self.assertEqual(response.context["reservations"][0].booking_count, 2)

    def test_staff_dashboard_is_restricted_to_staff(self):
        response = self.client.get(reverse("staff_dashboard"))
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.user)
        response = self.client.get(reverse("staff_dashboard"))
        self.assertEqual(response.status_code, 302)
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        response = self.client.get(reverse("staff_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Staff")

    def test_staff_can_create_a_film_from_the_console(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.client.force_login(self.user)
        response = self.client.post(reverse("staff_movie_create"), {
            "title": "Midnight Signal",
            "slug": "midnight-signal",
            "synopsis": "A late-night mystery.",
            "genre": "Thriller",
            "runtime_minutes": 110,
            "age_rating": "16",
            "is_published": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Movie.objects.filter(slug="midnight-signal", is_published=True).exists())

    def test_staff_can_schedule_a_screening(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.client.force_login(self.user)
        response = self.client.post(reverse("staff_screening_create"), {
            "movie": self.movie.pk,
            "hall": self.hall.pk,
            "starts_at": "2027-01-10T18:00",
            "ends_at": "2027-01-10T20:00",
            "is_published": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Screening.objects.filter(
            movie=self.movie, hall=self.hall, starts_at__date="2027-01-10", is_published=True
        ).exists())

    def test_staff_can_edit_a_screening(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.client.force_login(self.user)
        response = self.client.post(reverse("staff_screening_update", args=[self.screening.pk]), {
            "movie": self.movie.pk,
            "hall": self.hall.pk,
            "starts_at": "2027-01-11T18:00",
            "ends_at": "2027-01-11T20:00",
            "is_published": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.screening.refresh_from_db()
        self.assertEqual(timezone.localtime(self.screening.starts_at).date().isoformat(), "2027-01-11")
        self.assertTrue(self.screening.is_published)

    def test_staff_can_search_grouped_bookings(self):
        self.client.force_login(self.user)
        self.client.post(reverse("seat_selection", args=[self.screening.pk]), {
            "seats": [self.seat.pk, self.second_seat.pk]
        })
        group_ref = Reservation.objects.filter(customer=self.user).first().booking_reference
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        response = self.client.get(reverse("staff_reservations"), {"q": group_ref})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["bookings"]), 1)
        self.assertEqual(response.context["bookings"][0].booking_count, 2)

    def test_staff_ledger_search_by_seat_reference_keeps_whole_booking(self):
        self.client.force_login(self.user)
        self.client.post(reverse("seat_selection", args=[self.screening.pk]), {
            "seats": [self.seat.pk, self.second_seat.pk]
        })
        seat_reference = Reservation.objects.get(customer=self.user, seat=self.seat).reference
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        response = self.client.get(reverse("staff_reservations"), {"q": seat_reference})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["bookings"]), 1)
        self.assertEqual(response.context["bookings"][0].booking_count, 2)

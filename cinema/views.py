from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from .forms import CustomerCreationForm
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import Movie, Reservation, Screening

def home(request):
    movies = Movie.objects.filter(is_published=True)
    featured = movies.filter(featured=True).first() or movies.first()
    upcoming = Screening.objects.filter(
        is_published=True, starts_at__gte=timezone.now(), movie__is_published=True, hall__is_active=True
    ).select_related("movie","hall")[:6]
    return render(request,"cinema/home.html",{
        "featured":featured,
        "movies":movies.exclude(pk=featured.pk if featured else None)[:8],
        "upcoming":upcoming,
    })

def movie_detail(request,slug):
    movie = get_object_or_404(Movie,slug=slug,is_published=True)
    screenings = movie.screenings.filter(
        is_published=True,starts_at__gte=timezone.now(),hall__is_active=True
    ).select_related("hall").order_by("starts_at")
    return render(request,"cinema/movie_detail.html",{"movie":movie,"screenings":screenings})

def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = CustomerCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your Cineverse account is ready.")
        return redirect("home")
    return render(request, "registration/signup.html", {"form": form})

@login_required
def my_reservations(request):
    reservations = Reservation.objects.filter(customer=request.user).select_related(
        "screening__movie", "screening__hall", "seat"
    )
    return render(request, "cinema/my_reservations.html", {"reservations": reservations})

@login_required
def seat_selection(request,screening_id):
    screening = get_object_or_404(
        Screening.objects.select_related("movie","hall"),
        pk=screening_id,is_published=True,starts_at__gt=timezone.now(),hall__is_active=True
    )
    seats = list(screening.hall.seats.all())
    active_ids = set(screening.reservations.filter(status=Reservation.Status.CONFIRMED).values_list("seat_id",flat=True))
    if request.method == "POST":
        try:
            requested_ids = {int(value) for value in request.POST.getlist("seats")}
        except (TypeError,ValueError):
            requested_ids = set()
        chosen = [seat for seat in seats if seat.pk in requested_ids]
        if not chosen or len(chosen) != len(requested_ids):
            messages.error(request,"Select one or more valid seats.")
            return redirect("seat_selection",screening_id=screening.pk)
        if requested_ids & active_ids:
            messages.error(request,"One or more selected seats are no longer available. Please choose again.")
            return redirect("seat_selection",screening_id=screening.pk)
        try:
            with transaction.atomic():
                locked_screening = Screening.objects.select_for_update().get(pk=screening.pk)
                if locked_screening.starts_at <= timezone.now():
                    messages.error(request,"This screening has already started.")
                    return redirect("home")
                created = []
                for seat in chosen:
                    created.append(Reservation.objects.create(
                        screening=locked_screening,seat=seat,customer=request.user,price_snapshot=seat.price
                    ))
        except IntegrityError:
            messages.error(request,"A seat was just reserved by another customer. Review availability and try again.")
            return redirect("seat_selection",screening_id=screening.pk)
        messages.success(request,"Your reservation is confirmed. Payment is due at the cinema.")
        return redirect("reservation_detail",reference=created[0].reference)
    return render(request,"cinema/seat_selection.html",{
        "screening":screening,"seats":seats,"occupied_ids":active_ids,
    })

@login_required
def reservation_detail(request,reference):
    reservation = get_object_or_404(
        Reservation.objects.select_related("screening__movie","screening__hall","seat","customer"),
        reference=reference,customer=request.user
    )
    if request.method == "POST" and reservation.status == Reservation.Status.CONFIRMED:
        with transaction.atomic():
            locked = Reservation.objects.select_for_update().get(pk=reservation.pk)
            if locked.status == Reservation.Status.CONFIRMED:
                if locked.screening.starts_at <= timezone.now():
                    messages.error(request,"A reservation cannot be cancelled after the screening has started.")
                else:
                    locked.status=Reservation.Status.CANCELLED
                    locked.cancelled_at=timezone.now()
                    locked.save(update_fields=["status","cancelled_at"])
                    messages.success(request,"Reservation cancelled. The seat is available again.")
        return redirect("reservation_detail",reference=reference)
    return render(request,"cinema/reservation_detail.html",{"reservation":reservation})

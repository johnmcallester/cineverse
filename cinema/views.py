from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from .forms import CustomerCreationForm, StaffMovieForm, StaffScreeningForm
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils.timezone import localdate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .models import Hall, Movie, Reservation, Screening, booking_reference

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
    records = Reservation.objects.filter(customer=request.user).select_related(
        "screening__movie", "screening__hall", "seat"
    )
    reservations = []
    seen = set()
    for item in records:
        key = item.booking_reference or item.reference
        if key in seen:
            continue
        seen.add(key)
        group = [item] if not item.booking_reference else list(
            records.filter(booking_reference=item.booking_reference).order_by("seat__row","seat__number")
        )
        item.booking_seats = [entry.seat for entry in group]
        item.booking_total = sum(entry.price_snapshot for entry in group)
        item.booking_count = len(group)
        reservations.append(item)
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
                group_reference = booking_reference()
                for seat in chosen:
                    created.append(Reservation.objects.create(
                        screening=locked_screening,seat=seat,customer=request.user,
                        price_snapshot=seat.price,booking_reference=group_reference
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
    if reservation.booking_reference:
        group = Reservation.objects.filter(
            customer=request.user, booking_reference=reservation.booking_reference
        ).select_related("screening__movie","screening__hall","seat").order_by("seat__row","seat__number")
    else:
        group = Reservation.objects.filter(pk=reservation.pk).select_related(
            "screening__movie","screening__hall","seat"
        )
    if request.method == "POST" and group.filter(status=Reservation.Status.CONFIRMED).exists():
        with transaction.atomic():
            locked_group = list(group.select_for_update())
            if locked_group and locked_group[0].screening.starts_at <= timezone.now():
                messages.error(request,"A reservation cannot be cancelled after the screening has started.")
            else:
                for item in locked_group:
                    if item.status == Reservation.Status.CONFIRMED:
                        item.status = Reservation.Status.CANCELLED
                        item.cancelled_at = timezone.now()
                        item.save(update_fields=["status","cancelled_at"])
                messages.success(request,"Booking cancelled. All seats in this booking are available again.")
        return redirect("reservation_detail",reference=reference)
    reservations = list(group)
    return render(request,"cinema/reservation_detail.html",{
        "reservation":reservation,
        "reservations":reservations,
        "total_price":sum(item.price_snapshot for item in reservations),
    })

def staff_required(view_func):
    return user_passes_test(lambda user: user.is_authenticated and user.is_staff)(view_func)

@staff_required
def staff_dashboard(request):
    today = localdate()
    today_screenings = Screening.objects.filter(
        starts_at__date=today
    ).select_related("movie", "hall").order_by("starts_at")
    upcoming_screenings = Screening.objects.filter(
        starts_at__gte=timezone.now()
    ).select_related("movie", "hall").order_by("starts_at")[:12]
    recent_records = Reservation.objects.select_related(
        "customer", "screening__movie", "screening__hall", "seat"
    ).order_by("-created_at")
    recent_reservations = []
    seen_bookings = set()
    for item in recent_records:
        key = item.booking_reference or item.reference
        if key in seen_bookings:
            continue
        seen_bookings.add(key)
        group = list(recent_records.filter(booking_reference=item.booking_reference)) if item.booking_reference else [item]
        item.booking_seats = [entry.seat for entry in group]
        item.booking_count = len(group)
        item.booking_total = sum(entry.price_snapshot for entry in group)
        recent_reservations.append(item)
        if len(recent_reservations) == 10:
            break
    context = {
        "published_movies": Movie.objects.filter(is_published=True).count(),
        "movies": Movie.objects.all(),
        "total_movies": Movie.objects.count(),
        "active_screenings": Screening.objects.filter(
            is_published=True, starts_at__gte=timezone.now(),
            movie__is_published=True, hall__is_active=True
        ).count(),
        "confirmed_reservations": Reservation.objects.filter(
            status=Reservation.Status.CONFIRMED
        ).values("booking_reference").distinct().count(),
        "today_screenings": today_screenings,
        "upcoming_screenings": upcoming_screenings,
        "recent_reservations": recent_reservations,
        "today": today,
    }
    return render(request, "staff/dashboard.html", context)

@staff_required
def staff_movie_create(request):
    form = StaffMovieForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        movie = form.save()
        messages.success(request, f"{movie.title} was saved to the catalogue.")
        return redirect("staff_dashboard")
    return render(request, "staff/form.html", {
        "form": form, "page_title": "Add a film", "eyebrow": "CATALOGUE MANAGEMENT",
        "back_url": "staff_dashboard", "submit_label": "Save film",
    })

@staff_required
def staff_movie_update(request, movie_id):
    movie = get_object_or_404(Movie, pk=movie_id)
    form = StaffMovieForm(request.POST or None, instance=movie)
    if request.method == "POST" and form.is_valid():
        movie = form.save()
        messages.success(request, f"{movie.title} was updated.")
        return redirect("staff_dashboard")
    return render(request, "staff/form.html", {
        "form": form, "page_title": "Edit film", "eyebrow": "CATALOGUE MANAGEMENT",
        "back_url": "staff_dashboard", "submit_label": "Save changes",
    })

@staff_required
def staff_screening_create(request):
    form = StaffScreeningForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        screening = form.save()
        messages.success(request, f"Screening for {screening.movie.title} was created.")
        return redirect("staff_dashboard")
    return render(request, "staff/form.html", {
        "form": form, "page_title": "Schedule a screening", "eyebrow": "SHOWTIME MANAGEMENT",
        "back_url": "staff_dashboard", "submit_label": "Create screening",
    })


@staff_required
def staff_screening_update(request, screening_id):
    screening = get_object_or_404(Screening.objects.select_related("movie", "hall"), pk=screening_id)
    form = StaffScreeningForm(request.POST or None, instance=screening)
    if request.method == "POST" and form.is_valid():
        screening = form.save()
        messages.success(request, f"Screening for {screening.movie.title} was updated.")
        return redirect("staff_dashboard")
    return render(request, "staff/form.html", {
        "form": form, "page_title": "Edit screening", "eyebrow": "SHOWTIME MANAGEMENT",
        "back_url": "staff_dashboard", "submit_label": "Save screening",
    })

@staff_required
def staff_reservations(request):
    status = request.GET.get("status", "")
    query = request.GET.get("q", "").strip()
    all_records = Reservation.objects.select_related(
        "customer", "screening__movie", "screening__hall", "seat"
    )
    records = all_records
    if status in Reservation.Status.values:
        records = records.filter(status=status)
    if query:
        records = records.filter(
            Q(reference__icontains=query) |
            Q(booking_reference__icontains=query) |
            Q(customer__username__icontains=query) |
            Q(customer__email__icontains=query) |
            Q(screening__movie__title__icontains=query)
        )
    records = records.order_by("-created_at")
    bookings = []
    seen = set()
    for item in records:
        key = item.booking_reference or item.reference
        if key in seen:
            continue
        seen.add(key)
        group = list(all_records.filter(booking_reference=item.booking_reference)) if item.booking_reference else [item]
        item.booking_seats = [entry.seat for entry in group]
        item.booking_count = len(group)
        item.booking_total = sum(entry.price_snapshot for entry in group)
        bookings.append(item)
    return render(request, "staff/reservations.html", {
        "bookings": bookings, "query": query, "selected_status": status,
        "status_choices": Reservation.Status.choices,
    })

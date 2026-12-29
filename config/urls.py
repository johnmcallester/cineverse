from django.contrib import admin
from django.urls import include, path
from django.conf import settings
from django.conf.urls.static import static
from cinema import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("staff/", views.staff_dashboard, name="staff_dashboard"),
    path("staff/films/new/", views.staff_movie_create, name="staff_movie_create"),
    path("staff/films/<int:movie_id>/edit/", views.staff_movie_update, name="staff_movie_update"),
    path("staff/screenings/new/", views.staff_screening_create, name="staff_screening_create"),
    path("staff/screenings/<int:screening_id>/edit/", views.staff_screening_update, name="staff_screening_update"),
    path("staff/reservations/", views.staff_reservations, name="staff_reservations"),
    path("", views.home, name="home"),
    path("accounts/signup/", views.signup, name="signup"),
    path("account/reservations/", views.my_reservations, name="my_reservations"),
    path("films/<slug:slug>/", views.movie_detail, name="movie_detail"),
    path("screenings/<int:screening_id>/seats/", views.seat_selection, name="seat_selection"),
    path("reservations/<str:reference>/", views.reservation_detail, name="reservation_detail"),
    path("accounts/", include("django.contrib.auth.urls")),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

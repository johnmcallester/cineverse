from django.contrib import admin
from .models import Hall, Movie, Reservation, Screening, Seat

class SeatInline(admin.TabularInline):
    model = Seat
    extra = 0

@admin.register(Hall)
class HallAdmin(admin.ModelAdmin):
    list_display = ("name","is_active","seat_count")
    list_filter = ("is_active",)
    search_fields = ("name",)
    inlines = [SeatInline]
    @admin.display(description="Seats")
    def seat_count(self, obj):
        return obj.seats.count()

@admin.register(Movie)
class MovieAdmin(admin.ModelAdmin):
    list_display = ("title","genre","runtime_minutes","is_published","featured")
    list_filter = ("is_published","featured","genre")
    search_fields = ("title","synopsis")
    prepopulated_fields = {"slug":("title",)}
    list_editable = ("is_published","featured")

@admin.register(Screening)
class ScreeningAdmin(admin.ModelAdmin):
    list_display = ("movie","hall","starts_at","ends_at","is_published")
    list_filter = ("is_published","hall","starts_at")
    autocomplete_fields = ("movie","hall")
    date_hierarchy = "starts_at"

@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ("reference","customer","screening","seat","status","price_snapshot","created_at")
    list_filter = ("status","created_at")
    search_fields = ("reference","customer__username","customer__email")
    readonly_fields = ("reference","screening","seat","customer","price_snapshot","created_at","cancelled_at")

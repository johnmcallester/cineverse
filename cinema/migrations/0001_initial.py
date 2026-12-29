import django.db.models.deletion
import django.db.models
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q
import cinema.models

class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="Hall",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("name",models.CharField(max_length=80,unique=True)),
            ("is_active",models.BooleanField(default=True)),
        ],options={"ordering":["name"]}),
        migrations.CreateModel(name="Movie",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("title",models.CharField(max_length=180)),
            ("slug",models.SlugField(unique=True)),
            ("synopsis",models.TextField()),
            ("poster_url",models.URLField(blank=True)),
            ("backdrop_url",models.URLField(blank=True)),
            ("genre",models.CharField(blank=True,max_length=120)),
            ("runtime_minutes",models.PositiveSmallIntegerField(default=120)),
            ("age_rating",models.CharField(default="PG-13",max_length=12)),
            ("release_date",models.DateField(blank=True,null=True)),
            ("is_published",models.BooleanField(default=False)),
            ("featured",models.BooleanField(default=False)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
        ],options={"ordering":["-featured","title"]}),
        migrations.CreateModel(name="Seat",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("row",models.CharField(max_length=2)),
            ("number",models.PositiveSmallIntegerField()),
            ("tier",models.CharField(choices=[("NORMAL","Normal"),("PREMIUM","Premium"),("VIP","VIP")],max_length=10)),
            ("price",models.PositiveIntegerField(help_text="Price in Tanzanian shillings (TZS).")),
            ("hall",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="seats",to="cinema.hall")),
        ],options={"ordering":["row","number"]}),
        migrations.CreateModel(name="Screening",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("starts_at",models.DateTimeField()),
            ("ends_at",models.DateTimeField()),
            ("is_published",models.BooleanField(default=False)),
            ("hall",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="screenings",to="cinema.hall")),
            ("movie",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="screenings",to="cinema.movie")),
        ],options={"ordering":["starts_at"]}),
        migrations.CreateModel(name="Reservation",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("reference",models.CharField(default=cinema.models.reservation_reference,editable=False,max_length=13,unique=True)),
            ("booking_reference",models.CharField(db_index=True,default=cinema.models.booking_reference,editable=False,max_length=14)),
            ("status",models.CharField(choices=[("CONFIRMED","Confirmed"),("CANCELLED","Cancelled")],default="CONFIRMED",max_length=12)),
            ("price_snapshot",models.PositiveIntegerField(help_text="Price snapshot in TZS.")),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("cancelled_at",models.DateTimeField(blank=True,null=True)),
            ("customer",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="reservations",to=settings.AUTH_USER_MODEL)),
            ("screening",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="reservations",to="cinema.screening")),
            ("seat",models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,related_name="reservations",to="cinema.seat")),
        ],options={"ordering":["-created_at"]}),
        migrations.AddConstraint(model_name="seat",constraint=models.UniqueConstraint(fields=("hall","row","number"),name="unique_physical_seat")),
        migrations.AddConstraint(model_name="seat",constraint=models.CheckConstraint(condition=Q(number__gte=1),name="seat_number_positive")),
        migrations.AddConstraint(model_name="seat",constraint=models.CheckConstraint(condition=Q(price__gt=0),name="seat_price_positive")),
        migrations.AddConstraint(model_name="screening",constraint=models.CheckConstraint(condition=Q(ends_at__gt=models.F("starts_at")),name="screening_end_after_start")),
        migrations.AddIndex(model_name="screening",index=models.Index(fields=["is_published","starts_at"],name="cinema_scre_is_pub_9e2a34_idx")),
        migrations.AddConstraint(model_name="reservation",constraint=models.UniqueConstraint(fields=("screening","seat"),condition=Q(status="CONFIRMED"),name="unique_active_screening_seat")),
        migrations.AddConstraint(model_name="reservation",constraint=models.CheckConstraint(condition=Q(price_snapshot__gt=0),name="reservation_price_positive")),
        migrations.AddIndex(model_name="reservation",index=models.Index(fields=["customer","created_at"],name="cinema_res_customer_9e8d37_idx")),
    ]

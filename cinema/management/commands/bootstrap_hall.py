from django.core.management.base import BaseCommand
from cinema.models import Hall, Seat

class Command(BaseCommand):
    help = "Create the initial 121-seat Cineverse hall. Safe to run more than once."

    def handle(self, *args, **options):
        hall, _ = Hall.objects.get_or_create(name="Grand Hall")
        tiers = {
            **{row: (Seat.Tier.NORMAL, 8000) for row in "ABCDE"},
            **{row: (Seat.Tier.PREMIUM, 12000) for row in "FGH"},
            **{row: (Seat.Tier.VIP, 18000) for row in "IJK"},
        }
        created = 0
        for row, (tier, price) in tiers.items():
            for number in range(1, 12):
                _, was_created = Seat.objects.get_or_create(
                    hall=hall, row=row, number=number,
                    defaults={"tier": tier, "price": price},
                )
                created += int(was_created)
        self.stdout.write(self.style.SUCCESS(
            f"{hall.name}: {hall.seats.count()} seats total; {created} created in this run."
        ))

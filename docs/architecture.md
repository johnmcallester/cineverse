# Cineverse architecture

## Application shape

Cineverse is a server-rendered Django application. Django owns routing, authentication, validation, persistence, authorization, and HTML rendering. The browser uses semantic HTML, custom CSS, and small vanilla JavaScript enhancements. There is no frontend framework or separate API service.

## Domain model

- **Movie**: editorial film catalogue data. Unpublished films are never exposed publicly.
- **Hall**: a physical auditorium.
- **Seat**: permanent inventory belonging to exactly one hall. A seat has a row, number, tier, and current list price.
- **Screening**: a scheduled showing of one movie in one hall.
- **Reservation**: a customer's claim to one physical seat for one screening. The reservation stores a price snapshot so later seat-price changes do not rewrite history.

## Invariants

1. A physical seat is unique within its hall by (hall, row, number).
2. A screening must end after it starts.
3. Screenings in the same hall must not overlap; model validation enforces this in administrative forms and application code.
4. A reservation's seat must belong to the screening's hall; model validation enforces this at form-validation boundaries, and the customer booking flow only offers seats from that hall.
5. A database conditional unique constraint allows at most one CONFIRMED reservation for a (screening, seat) pair. CANCELLED records remain for audit/history and no longer occupy the seat.
6. Reservation creation is atomic. The database constraint is the final concurrency guard; a conflicting transaction is rolled back and the customer is asked to select again.
7. Customers can only read or cancel reservations belonging to their own account.
8. Payment is collected at the cinema. price_snapshot records the amount due at reservation time; it is not a payment ledger.

## Initial inventory

Run `python manage.py bootstrap_hall` after migrations. It creates the Grand Hall with 121 seats:
- Rows A–E: NORMAL, 55 seats, TZS 8,000 each.
- Rows F–H: PREMIUM, 33 seats, TZS 12,000 each.
- Rows I–K: VIP, 33 seats, TZS 18,000 each.

The command is idempotent and does not overwrite existing seat pricing.

## Staff operations

Authenticated users with `is_staff=True` can use the staff console to add/edit films, create/edit screenings, review today's programme and upcoming showtimes, and search/filter the grouped booking ledger. The Django Admin remains available for advanced user, hall, seat, and reservation administration.

Multi-seat selections are committed atomically as one booking group. Each seat remains a separate reservation row for inventory integrity, but all rows share one customer-facing booking reference. The customer history lists each booking once; the booking ticket shows every seat and the combined amount due. Cancelling a booking cancels all of its seats together.

## Main routes

| Route | Purpose |
| --- | --- |
| `/` | Film discovery and upcoming showtimes |
| `/films/<slug>/` | Film information and upcoming sessions |
| `/screenings/<id>/seats/` | Authenticated seat selection and reservation |
| `/reservations/<reference>/` | Owner-only reservation detail and cancellation |
| `/account/reservations/` | Customer reservation history |
| `/accounts/signup/` | Customer registration |
| `/accounts/login/` | Sign in |
| `/admin/` | Staff administration |

## Verification

CI checks Django's system checks, verifies that migrations are committed, applies migrations on SQLite, and runs the automated test suite on Python 3.14 / Django 6.1.4.

## Deliberate exclusions in this iteration

- Online payment processing or payment-provider credentials.
- Seat holds with an expiry timer. A reservation is committed only when the booking POST succeeds.
- Multi-cinema tenancy, loyalty points, ticket QR scanning, and third-party movie catalogue synchronization.

# Booking Conflict Resolution

## Symptoms
Users see `409 Conflict: booking overlaps an existing reservation for resource R-102` when they create or move a booking. The worker log shows `ERROR booking.conflict resource=R-102 window=2026-03-14T09:00/10:00`.

## Confirm the overlap
Query the reservations table for the resource and time window:

```sql
SELECT id, starts_at, ends_at, status
FROM reservations
WHERE resource_id = 'R-102'
  AND starts_at < '2026-03-14T10:00:00Z'
  AND ends_at > '2026-03-14T09:00:00Z'
  AND status <> 'cancelled';
```

Any returned row is a real conflict. Cancelled bookings never block a new one.

## Fix a stale hold
A hold left by a crashed client can block a slot for 15 minutes. Check the `holds` table for rows with `expires_at` in the past, then run the cleanup job:

```bash
./bin/run-job expire-holds --dry-run
./bin/run-job expire-holds
```

## Move a booking
1. Cancel the existing booking first.
2. Create the new booking with the new window.
3. Do not edit `starts_at` in place. An in-place edit skips the conflict check.

## When the conflict remains
If the query returns no rows but the API still returns 409, the cache may hold an old availability view. Clear it for the resource and retry:

```bash
curl -X DELETE https://api.example.internal/v1/cache/availability/R-102
```

Escalate to support with the booking ID, the resource ID, and the `X-Request-Id` response header.

# Incident Severity Levels

## Levels
- **SEV1**: Customer-facing outage or data loss in progress. Page the on-call engineer immediately and open a bridge call.
- **SEV2**: A major feature is degraded for many users, with no workaround. Page the on-call engineer within 15 minutes.
- **SEV3**: A minor feature is degraded, or a workaround exists. Handle during working hours and create a ticket.
- **SEV4**: A cosmetic issue or an internal tooling problem with no user impact.

## Choose the level
Start from the impact, not the cause. Ask three questions:
1. Are customers unable to complete a core task?
2. Is any data being lost, corrupted, or exposed?
3. How many users are affected, and is a workaround documented?

If the answers are unclear, choose the higher level and downgrade later. Downgrading is cheap; a late page is not.

## Declare and record
Open an incident channel named `inc-<yyyymmdd>-<short-name>`, post the level in the first message, and name an incident commander. Record the start time in UTC:

```text
[INC] SEV2 declared 2026-03-14T09:12Z. Impact: booking confirmations delayed. IC: @jdoe
```

## Update cadence
- SEV1: update every 15 minutes.
- SEV2: update every 30 minutes.
- SEV3 and SEV4: update when the status changes.

## Change the level
Post the new level and the reason in the incident channel, and update the status page to match. Only the incident commander changes the level.

## Close
Mark the incident resolved when the impact ends, not when the root cause is known. Schedule a blameless review within five business days for SEV1 and SEV2.

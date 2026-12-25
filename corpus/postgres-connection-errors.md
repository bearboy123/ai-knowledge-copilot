# PostgreSQL Connection Errors

## Symptoms
The API logs one of these messages:

- `FATAL: sorry, too many clients already`
- `connection to server at "db.internal" (10.0.4.12), port 5432 failed: Connection timed out`
- `FATAL: password authentication failed for user "app"`

## Too many clients
The server allows `max_connections` sessions, and many may be idle. Count them by state:

```sql
SELECT state, count(*) FROM pg_stat_activity GROUP BY state;
```

Fix the application first. Lower the pool size per instance, and make sure connections are returned after each request. Raising `max_connections` costs memory, so treat it as the last step.

## Timeouts
A timeout means the network path or a firewall blocked the connection. Test it from the same host:

```bash
pg_isready -h db.internal -p 5432 -t 5
```

Check that the security group allows port 5432 from the application subnet.

## Authentication failures
- Confirm the role exists with `\du app` in `psql`.
- Check that the secret the application reads matches the password in the secret store. A rotated password often leaves an old value in a pod environment.
- Restart the pods after changing the secret. Environment variables do not reload on their own.

## Pool exhaustion in the application
If the logs show `timeout acquiring connection from pool`, a request holds a connection too long. Look for queries that run outside a transaction, or for slow calls made while a connection is open.

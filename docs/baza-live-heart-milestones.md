# Baza Vibe Live Heart Milestones

This feature adds a cumulative, server-authoritative heart counter to Baza Vibe Live.

## Behavior

- The total never resets.
- The visible progress bar is `total % 1000`.
- Every crossed 1,000-heart boundary queues a cinematic burst, then the progress bar resumes from zero.
- Reaching 2,000, 3,000, and later milestones does not reset the cumulative total.
- Reactions are batched on the client and persisted through an authenticated Supabase RPC.
- LiveKit data packets carry viewer batches to the host and carry authoritative totals back to viewers.
- The database uses idempotency keys, a per-user rate limit, and 32 counter shards to reduce contention.
- Animation uses CSS transforms/opacity and is isolated from the camera video element.

## Deployment sequence

1. Review the migration in `supabase/migrations/`.
2. Apply it to a non-production Supabase environment first.
3. Run `supabase test db` with the pgTAP test in `supabase/tests/`.
4. Deploy the feature branch to a private preview.
5. Test on Android with one host and at least two viewer accounts.
6. Only after approval, apply the migration to production and release the app code.

## Manual acceptance checks

- 999 -> 1,000: one explosion; total remains 1,000; progress returns to 0/1,000.
- 1,999 -> 2,000: second explosion; total remains 2,000; progress returns to 0/1,000.
- 2,500: total is 2,500; progress is 500/1,000.
- Reconnect a viewer: total and progress restore from the database.
- Retry the same idempotency key: total does not increment twice.
- Rapid taps: camera remains responsive; no synchronous rendering loop is run per tap.
- Reduced-motion preference: no particle burst is forced.

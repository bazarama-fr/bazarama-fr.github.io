# Baza Vibe Live Heart Milestones

This feature adds a cumulative, server-authoritative heart counter to Baza Vibe Live.

## Behavior

- The total never resets.
- The visible progress bar is `total % 1000`.
- Every crossed 1,000-heart boundary queues a cinematic burst, then the progress bar resumes from zero.
- Reaching 2,000, 3,000, and later milestones does not reset the cumulative total.
- Reactions are batched on the client and persisted through an authenticated Supabase RPC.
- Each viewer submits their own batch through the authenticated Supabase RPC, so the database attributes hearts to the real sender rather than the host.
- A lightweight LiveKit refresh signal asks the host to read the authoritative total from Supabase and broadcast it to viewers. Refresh signals are debounced.
- The database uses idempotency keys, a per-user rate limit, and 32 counter shards to reduce contention.
- Animation uses CSS transforms/opacity and is isolated from the camera video element.

## Deployment and verification status

- The additive database migration has been applied to the configured Supabase project.
- Database assertions passed: internal tables exist, RLS is enabled, the write RPC pins an empty `search_path`, and `anon` cannot execute the write RPC or read the counter table.
- A transactional RPC smoke test accepted a batch, confirmed the cumulative total, confirmed duplicate idempotency, and confirmed rate limiting. The transaction was rolled back; no test hearts were retained.
- The application changes remain isolated on `feature/live-heart-milestones-20261219`; they have not been merged into the working redesign branch or `main`.

## Remaining release sequence

1. Deploy this feature branch to a private preview or merge it into the agreed test branch.
2. Test on Android with one host and at least two viewer accounts.
3. Verify 999 -> 1,000 -> 1,999 -> 2,000, reconnection, and rapid taps while checking that the camera never freezes.
4. Only after those checks pass, release the app code. The database migration is already present in the configured Supabase project.

## Manual acceptance checks

- 999 -> 1,000: one explosion; total remains 1,000; progress returns to 0/1,000.
- 1,999 -> 2,000: second explosion; total remains 2,000; progress returns to 0/1,000.
- 2,500: total is 2,500; progress is 500/1,000.
- Reconnect a viewer: total and progress restore from the database.
- Retry the same idempotency key: total does not increment twice.
- Rapid taps: camera remains responsive; no synchronous rendering loop is run per tap.
- Reduced-motion preference: no particle burst is forced.

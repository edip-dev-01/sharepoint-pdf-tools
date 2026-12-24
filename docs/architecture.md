# Architecture and roadmap

## Current boundary

The policy evaluator remains a non-authoritative planner. A synthetic-only local
runner now exercises real PDF greyscale and a restricted plain MSG renderer; an
optional Office adapter and mock frontend are present. See README for exact
working, unverified and unsupported portions. No trusted connector or sandbox
exists, so untrusted operation is refused.

## Policy contract

Every metadata field is tri-state: true, false or unknown. Runtime values other
than exact booleans are unknown. Unknown fields always deny. Held, record, signed
or protected inputs always deny. Retention must explicitly permit the operation;
source read, destination write, destination access compatibility, destination
policy compatibility and operation authorization must all explicitly permit it.
Destination access compatibility means the derivative will not broaden access.
An existing destination denies the plan. All checks apply to PDF conversion and
greyscale. The greyscale path is intended for PDF inputs; format validation is not
yet implemented. Reasons are fixed codes, not caller-supplied text.

Default and only supported mode: create a separate derivative, preserving the
original. Overwrite, delete and in-place new-version requests are denied. No
operation deletes a source. A derivative is not a way around retention or access
restrictions. No allow decision here proves real policy authorization.

## Production flow (not implemented)

1. A least-privilege SharePoint connector obtains authoritative source version,
   retention, hold, record, protection, signature and access metadata. Missing,
   conflicting, unsupported or unavailable metadata fails closed.
2. Evaluate policy for source, operation and destination. Bind an authorized job
   to source version, actor authorization and a short-lived policy snapshot.
3. Run a locally hosted PDF engine in an isolated worker. Do not send documents to
   an external conversion service. Validate fidelity, greyscale colour handling,
   accessibility and absence of unsafe active content before publication.
4. Revalidate policy and source version immediately before a conditional,
   create-only derivative write. Refuse name collisions; never overwrite or
   delete an original. Apply access and retention controls before output becomes
   visible. Abort safely if this cannot be guaranteed.
5. Store only allowlisted metadata: internal opaque job/source/version references,
   operation, policy revision, decision/reason codes, timestamps and outcome.
   Do not log document content, text, filenames, URLs, tokens or arbitrary errors.
   Protect and retain the audit trail separately. The current summary is not a
   durable, tamper-evident or complete audit implementation.

## Milestones

- [x] Derivative-only planner and synthetic policy regression tests.
- [ ] Threat model and authoritative policy-field mapping; permission review.
- [ ] Local PDF engine evaluation, fidelity tests, sandbox and license review.
- [ ] SharePoint connector with least privilege and no embedded credentials.
- [ ] Race-safe conditional writes, audit storage, idempotency and failure tests.
- [ ] Optional in-place **new version** only after explicit opt-in and authorized,
      fresh policy checks, preserving prior versions. Never deletion or destructive
      overwrite. Held, record, protected and signed cases stay denied.

Deployment and compliance assessment are outside this prototype. See engines.md
for selections and separate licensing obligations; MIT covers original code only.

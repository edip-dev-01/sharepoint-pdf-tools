# Security

This is a non-executing prototype, not a security boundary or production system.
Only synthetic metadata belongs in tests and examples. Never submit documents,
credentials, tenant identifiers, access tokens or identifying operational logs.

Report vulnerabilities privately through GitHub private vulnerability reporting
if enabled. If unavailable, open a minimal issue requesting a private contact
without exploit details or sensitive data. There is no response-time SLA.
Only the latest main branch is maintained at this prototype stage.

Caller-provided policy metadata may be stale or incorrect. The evaluator rejects
unknown and non-boolean checks; it cannot discover policy, verify authorization,
detect signatures or enforce remote permissions. Do not treat an allowed plan as
an execution token. A future executor must obtain fresh authoritative policy and
access checks, bind them to source version and destination, and recheck immediately
before a conditional write.

No credentials are stored, no telemetry is sent, and no document content is read
or logged by this scaffold. Audit summaries expose only fixed policy reason codes
and plan properties. Future audit systems need restricted access, retention and
integrity controls; content, names and URLs must stay out of logs.

Future conversion must run locally in an isolated, resource-limited worker with
restricted network access and controlled temporary-file cleanup. Engine selection,
patching, output validation, accessibility and license review remain open work.
No compliance certification is provided.

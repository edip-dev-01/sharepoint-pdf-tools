# Security

Synthetic-only development prototype, not an authorization or sandbox boundary.
Never process real, confidential or untrusted documents. The public entrypoint
refuses operation without explicit synthetic acknowledgement and refuses unknown
policy fields. Acknowledgement cannot prove input provenance. Internal worker and
adapter modules are test implementation details, not safe service entrypoints.

The local runner uses a fixed argv, no shell, one worker, a 30-second timeout and
private temporary directory. Inputs are capped at 4 MiB, output checked at 16 MiB;
PDFs at 20 pages and 1440 points per dimension. These are application checks, not
hard OS quotas: parsing can allocate memory before bounds are known; output/temp
can grow before checks. There is NO verified network or filesystem isolation.
The unavailable Docker daemon is not started/configured by this project. Office
is refused by the public runner because process-tree containment is unavailable.

No macros are intentionally executed and no external resources are intentionally
fetched. PDF forms/actions/names/annotations, encrypted PDFs, complex Office
content and rich MSG bodies are rejected. This is not comprehensive malware,
signature or protection detection. Never use it to bypass rights or encryption.

Caller booleans, extension checks and UI confirmations are not trusted policy.
A future server must obtain authoritative permissions, retention/hold/record,
signature/protection status and destination policy; unknown or unsupported checks
must deny. Recheck source version and policy before create-only publication.
Destination ACL/retention setup, atomic publication, symlink/race defense,
idempotency and durable content-free audit are still integration requirements.

Errors returned by the public runner are fixed codes; do not publish raw parser
logs, filenames or document content. Tests use generated synthetic fixtures only.
Do not submit tenant data, credentials or operational transcripts in issues.
Report security concerns through private vulnerability reporting if available,
otherwise request a private contact with no sensitive details. No response SLA
or compliance certification is provided.

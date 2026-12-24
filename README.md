# SharePoint PDF Tools

An early, policy-first scaffold for PDF conversion and greyscale derivatives.
**It plans operations only. It does not connect to SharePoint or convert files.**

## Working today

- Pure Python standard-library policy evaluator (Python 3.10+).
- Derivative-first plans that preserve the original; overwrite and deletion refused.
- Fail-closed retention, hold, record, protection, signature, access, destination
  and authorization checks. Unknown or malformed metadata denies the plan.
- Synthetic unit tests and a content-free audit summary.

Run from the repository root:

~~~sh
python -m unittest discover -s tests -v
~~~

Use sharepoint_pdf_tools.policy.plan with a PolicyMetadata snapshot and
Operation.PDF or Operation.GREYSCALE. All checks default to unknown (denied).
An allowed plan is **not** authority to execute: metadata is caller-supplied and
not independently verified. No file or network operations are performed.

## Not implemented

PDF engine, format detection, SharePoint connector, authentication, durable audit
storage, policy discovery, execution, deployment and in-place version creation.
There is no external conversion service, telemetry or credential storage.
No live documents or sensitive examples are included. No compliance certification
or government compliance is claimed.

See [architecture and roadmap](docs/architecture.md) and [security](SECURITY.md).
The original scaffold is MIT licensed. Any future PDF engine requires separate
license compatibility review, including redistribution and service-use terms.

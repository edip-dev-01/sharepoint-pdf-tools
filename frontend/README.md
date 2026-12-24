# PDF Tools — SPFx development scaffold

**Mock-only, not deployable. No backend calls, policy approvals, conversion or SharePoint writes occur. No tenant configuration or credentials are included.**

## Implemented

- ListView command-set adapter and manifest: PDF and greyscale commands.
- Document-library registration (list template 101) at `ClientSideExtension.ListViewCommandSet`: this combined location exposes the command set in **both CommandBar and ContextMenu**, rather than a surface-specific suffix. XML is source configuration only; nothing has been registered live.
- Both commands use shared multi-select validation, single confirmation and per-file outcomes. Selection is snapshotted before confirmation.
- Empty selections hide commands; execution independently guards empty selection. Maximum 100 items; folders, unknown item types and missing metadata block.
- PDF demo eligibility: DOCX, XLSX, PPTX, MSG. Greyscale: PDF only. These filename-extension checks are demo UX, **not MIME detection, engine capability claims, security checks or authoritative policy decisions**.
- Mixed batches report blocked files while confirming eligible files only. Cancellation performs no simulation. Mock errors are isolated per file. Outcomes: blocked, cancelled, mock-only or error—never converted/success.
- Browser text dialogs display mock warnings and every file outcome. Duplicate execution is guarded. No HTML interpolation, telemetry, persistence, content reads, output writes or network transport.

## Local checks

From this directory:

~~~sh
npm ci --ignore-scripts --no-audit --no-fund
npm run typecheck
npm test
~~~

Only pinned TypeScript is installed into this directory's node_modules; no global packages. Lockfile included. Build emits ignored CommonJS into lib/. Tests use Node's built-in runner and synthetic metadata only.

Verified 2026-12-24 on Windows, Node 24.18.0 / npm 12.0.2:

- Local install: passed (one package).
- npm run typecheck: passed.
- npm run build (via npm test): passed.
- npm test: **11 passed, 0 failed**.

## Exact limitations / next integration gate

This is a lightweight SPFx-shaped **source scaffold**, not a generated production SPFx project. types/spfx-dev.d.ts supplies a narrow compile-only API contract. Microsoft SPFx SDK/runtime, bundler, package-solution configuration, app package and dev-server setup are absent. The build/typecheck above does **not** establish compatibility with a real SPFx SDK or produce an sppkg. Node 24 here is the local test runtime, not a declared supported SPFx runtime.

No live tenant, browser integration, deployment, SDK-schema validation or SPFx runtime test was performed. Browser dialogs need accessibility and large-batch UX review before production. Tests exercise shared workflow and static registration, not the live ListView host.

Future authorized integration must select an official SPFx release and supported Node toolchain, replace compile-only declarations with real SDK dependencies, wire a bundler and solution package, and validate both surfaces in a test tenant. No tenant URLs are required for current checks. Do not deploy this scaffold.

Backend integration must independently establish authoritative permissions, retention, holds, records, signatures, protection, destination access/policy, source-version freshness and collision-safe derivative-only publication. UI validation is never authorization. Mock transport is intentionally not wired to any local prototype backend. Originals are not changed; no output is created.

# Optional synthetic Office adapter

API: `sharepoint_pdf_tools.office.convert_office(source: Path, destination: Path) -> Path`.
Creates a new local PDF, never overwrites a destination, and preserves the source.
Failures raise `OfficeError` with a fixed content-free `.code`.
This low-level internal adapter is not policy authorization or a production
executor. The caller owns authorization, source/version binding, isolated
execution, trusted local paths, output validation and safe publication. Only
synthetic documents are permitted. No SharePoint connection, installation or
network service is performed. Engine stdout/stderr is discarded.

## Engine and formats

Operator-installed LibreOffice is discovered only at conventional Program Files,
/usr/bin or macOS application paths. There is no caller-controlled executable,
shell command, filter or command-line option. Missing engine fails closed with
`engine_unavailable`; there is no fallback or fabricated output. Fixed Writer,
Calc and Impress filters handle .docx, .xlsx and .pptx. Old .doc/.xls/.ppt binary
formats, macro-enabled formats and all other extensions are unsupported.
Encrypted Office compound files are not OOXML ZIPs and are rejected; password
unlocking is never attempted.

Preflight reads the same bounded snapshot staged for conversion. It allows a
small list of XML package parts and internal relationship types. It rejects
macros, embedded objects/media, digital-signature parts, external or unknown
relationships, protection declarations, formulas, fields/DDE, hyperlinks, custom
XML and other complex content. ZIP paths, duplicate/case-colliding names, methods,
symlinks, encryption flags, sizes and expansion ratios are checked. XML must be
UTF-8 without DTD/entity declarations, comments or CDATA. Many ordinary valid
documents are intentionally rejected. This is not full OOXML schema validation
or proof that a document is harmless.

## Bounds and isolation limitations

- Input: 4 MiB; 128 ZIP members; 2 MiB/member; 8 MiB expanded; 200:1 ratio.
- Output: 16 MiB, PDF header and EOF check only, not PDF sanitization.
- Temporary tree: 48 MiB and 2,048 entries, monitored every 50 ms.
- Engine deadline: 30 seconds, then termination and up to 5 seconds wait.
- Unique temporary profile, fixed staged filename, exclusive destination creation
  and temporary-directory cleanup on normal success/failure.

**Headless flags and a separate profile are NOT a sandbox.** Polling is a
best-effort tripwire, not a hard disk/memory/CPU quota: an engine may overshoot
between polls or write outside the tree. POSIX termination kills the process
group; Windows termination kills only the launcher and cannot guarantee child
cleanup. The caller must supply an isolated no-network worker with OS-enforced
resource/process-tree limits (including Windows Job Objects), restricted account,
private quota-limited filesystem and trusted engine/environment. No such worker
is implemented here; do not run hostile, live or sensitive documents through
this adapter. Shutdown or lingering processes may prevent cleanup.

Destination parents must exist and be trusted. Exclusive creation prevents
overwrite but is not transactional publication: a partial file may be visible
during writing. Use private staging and separately verified publication. ACL
inheritance and retained metadata are not guaranteed.

## Fidelity and license

LibreOffice rendering can differ from Microsoft Office: fonts, pagination,
spreadsheet print areas, slide layouts, accessibility and metadata may change.
Many advanced features are rejected outright. No PDF/A, accessibility, visual
equivalence or compliance certification is claimed. Validate output with an
independent PDF parser and visual tests before authorized publication.

LibreOffice is a separate engine with MPL 2.0 / LGPL 3+ licensing and bundled
third-party notices; this repository MIT license does not license the engine.
Review the exact build, component licenses, notices and source obligations before
redistribution. See https://www.libreoffice.org/about-us/licenses/. No binary is
bundled.

## Verification

Run `python -m unittest discover -s tests -p test_office.py -v`.
Fixtures are synthetic OOXML ZIPs only. Mock-engine tests verify adapter mechanics,
not rendering. The integration test converts all three synthetic formats only
when a conventional LibreOffice installation exists; otherwise it skips.
Development host: no detected LibreOffice, no usable Docker daemon; real rendering
is **unproven here**.

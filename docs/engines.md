# Engine decision and licenses

This prototype selects a permissive PDF stack rather than Ghostscript/PyMuPDF
(AGPL/commercial licensing requires a different distribution/service decision).
It intentionally rasterizes PDF, sacrificing text/tags/vector fidelity; it does
not claim lossless colour conversion or preservation of accessibility.

- pypdfium2: Apache-2.0 / BSD-3-Clause choices for helper code; PDFium BSD-style
  plus bundled third-party notices. Retain the wheel's licenses/notice inventory.
- pypdf: BSD-3-Clause; structural inspection only, never decryption.
- Pillow 13: MIT-CMU (installed package metadata) and bundled codec licenses.
- ReportLab: BSD-style license; PDF rendering, not browser HTML rendering.
- extract-msg: GPL-3.0. This is an optional functional lane in the prototype but
  included in requirements for testing. Import/distribution obligations require
  GPL-compatible distribution review; MIT on original files does NOT relicense
  extract-msg or make a combined product MIT-only. Do not ship a closed-source
  combined build on the basis of this repository's MIT file.
- LibreOffice: MPL-2.0 / LGPL-3.0+ project licensing and third-party components;
  separately installed optional executable, not bundled. See docs/office.md.
- TypeScript development compiler: Apache-2.0. Real Microsoft SPFx SDK has not
  been installed or licensed/distributed by this source scaffold.

Transitive MSG dependencies include RTFDE/oletools and crypto-related packages.
No decryption API is called; protected content stays unsupported. The large
parser dependency surface is another reason this is synthetic-only. Pinning is
not a security review. requirements.txt pins direct engines, requirements-lock.txt
records the tested Windows environment; platform-specific transitive resolution
can differ. Review complete installed LICENSE/NOTICE files, vulnerabilities,
redistribution and service obligations before adopting any engine. No legal
compatibility or production approval is implied.

Installed-engine verification: real PDFium raster greyscale tested with a generated
red PDF and output DeviceGray/equal RGB channels. Plain MSG rendering is tested
with a mocked parser, not a real valid MSG fixture. LibreOffice unavailable.

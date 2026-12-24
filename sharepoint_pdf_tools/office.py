"""Optional LibreOffice adapter for small, synthetic, inert OOXML fixtures only.

Not a sandbox or authorization boundary. See docs/office.md before calling.
"""
from __future__ import annotations

import io
import os
from pathlib import Path
import re
import signal
import stat
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET
import zipfile

MAX_INPUT_BYTES = 4 * 1024 * 1024
MAX_EXPANDED_BYTES = 8 * 1024 * 1024
MAX_PART_BYTES = 2 * 1024 * 1024
MAX_PARTS = 128
MAX_OUTPUT_BYTES = 16 * 1024 * 1024
MAX_TEMP_BYTES = 48 * 1024 * 1024
TIMEOUT_SECONDS = 30
POLL_SECONDS = 0.05

REL_NS = 'http://schemas.openxmlformats.org/package/2006/relationships'
CT_NS = 'http://schemas.openxmlformats.org/package/2006/content-types'
OFFICE_NS = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
MAIN = {
    '.docx': ('word/document.xml', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml', 'writer_pdf_Export'),
    '.xlsx': ('xl/workbook.xml', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml', 'calc_pdf_Export'),
    '.pptx': ('ppt/presentation.xml', 'application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml', 'impress_pdf_Export'),
}
# Deliberately small subset: no images, fonts, embedded objects, scripts or custom XML.
PART_PATTERN = re.compile(r'(?:word/(?:document|styles|settings|fontTable|numbering)\.xml|xl/(?:workbook|styles|sharedStrings)\.xml|xl/worksheets/sheet[1-9][0-9]*\.xml|ppt/presentation\.xml|ppt/(?:slides/slide|slideLayouts/slideLayout|slideMasters/slideMaster)[1-9][0-9]*\.xml|(?:word|xl|ppt)/theme/theme[1-9][0-9]*\.xml|docProps/(?:core|app)\.xml)\Z')
REL_TYPES = {OFFICE_NS + n for n in ('officeDocument', 'styles', 'settings', 'fontTable', 'numbering', 'worksheet', 'sharedStrings', 'theme', 'slide', 'slideLayout', 'slideMaster', 'extended-properties')}
REL_TYPES.add('http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties')
BANNED_ELEMENTS = {'fldSimple', 'fldChar', 'instrText', 'altChunk', 'object', 'OLEObject', 'control', 'controls', 'externalLink', 'externalReferences', 'externalData', 'hyperlink', 'hlinkClick', 'hlinkHover', 'attachedTemplate', 'dataBinding', 'f', 'definedName', 'connection', 'queryTable', 'webPr', 'documentProtection', 'sheetProtection', 'workbookProtection', 'fileSharing', 'modifyVerifier', 'contentPart', 'videoFile', 'audioFile', 'snd', 'graphicData'}


class OfficeError(RuntimeError):
    """Fixed, content-free failure code; never contains an engine diagnostic."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def find_libreoffice() -> Path | None:
    """Discover only conventional install locations (never caller commands/PATH)."""
    candidates = (
        Path('C:/Program Files/LibreOffice/program/soffice.com'),
        Path('C:/Program Files/LibreOffice/program/soffice.exe'),
        Path('/usr/bin/libreoffice'), Path('/usr/bin/soffice'),
        Path('/Applications/LibreOffice.app/Contents/MacOS/soffice'),
    )
    return next((p for p in candidates if p.is_file()), None)


def _xml(data: bytes) -> ET.Element:
    # Only UTF-8 XML: forbids UTF-16 tricks and DTD/entity processing entirely.
    try:
        value = data.decode('utf-8-sig')
        if '<!' in value or '\x00' in value:
            raise OfficeError('unsafe_xml')
        root = ET.fromstring(value)
        for element in root.iter():
            namespace = element.tag[1:].split('}', 1)[0] if element.tag.startswith('{') else ''
            allowed_namespaces = {REL_NS, CT_NS,
                'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
                'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
                'http://schemas.openxmlformats.org/presentationml/2006/main',
                'http://schemas.openxmlformats.org/drawingml/2006/main',
                'http://schemas.openxmlformats.org/package/2006/metadata/core-properties',
                'http://schemas.openxmlformats.org/officeDocument/2006/extended-properties',
                'http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes',
                'http://purl.org/dc/elements/1.1/', 'http://purl.org/dc/terms/'}
            if namespace not in allowed_namespaces:
                raise OfficeError('unsupported_xml')
            if element.tag.rsplit('}', 1)[-1] in BANNED_ELEMENTS:
                raise OfficeError('unsupported_active_content')
            if element.tag != '{' + REL_NS + '}Relationship' and any(v.lower().startswith(('http:', 'https:', 'file:', 'ftp:')) for v in element.attrib.values()):
                raise OfficeError('unsupported_reference')
        return root
    except (UnicodeError, ET.ParseError):
        raise OfficeError('invalid_xml') from None


def preflight_ooxml(data: bytes, suffix: str) -> None:
    """Validate a bounded, intentionally restrictive OOXML subset in memory."""
    if suffix not in MAIN:
        raise OfficeError('unsupported_format')
    if len(data) > MAX_INPUT_BYTES:
        raise OfficeError('input_limit')
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if not infos or len(infos) > MAX_PARTS:
                raise OfficeError('zip_limit')
            names = {i.filename for i in infos}
            if len(names) != len(infos) or len({n.lower() for n in names}) != len(names):
                raise OfficeError('invalid_package')
            total = 0
            roots = {}
            for info in infos:
                name = info.filename
                if (info.flag_bits & 1 or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                        or stat.S_ISLNK(info.external_attr >> 16)):
                    raise OfficeError('unsupported_zip')
                if (not name or len(name) > 200 or '\\' in name or ':' in name or '%' in name
                        or any(p in ('', '.', '..') for p in name.split('/')) or name.startswith('/')):
                    raise OfficeError('invalid_package')
                rel = name == '_rels/.rels' or ('/_rels/' in name and name.endswith('.xml.rels'))
                if name != '[Content_Types].xml' and not rel and not PART_PATTERN.fullmatch(name):
                    raise OfficeError('unsupported_part')
                if rel and name != '_rels/.rels':
                    parent, leaf = name.split('/_rels/', 1)
                    if not PART_PATTERN.fullmatch(parent + '/' + leaf[:-5]):
                        raise OfficeError('unsupported_part')
                total += info.file_size
                if info.file_size > MAX_PART_BYTES or total > MAX_EXPANDED_BYTES or info.file_size > max(1, info.compress_size) * 200:
                    raise OfficeError('zip_limit')
                with archive.open(info) as member:
                    payload = member.read(MAX_PART_BYTES + 1)
                if len(payload) != info.file_size or len(payload) > MAX_PART_BYTES:
                    raise OfficeError('zip_limit')
                roots[name] = _xml(payload)
            main, content_type, _ = MAIN[suffix]
            if not {main, '[Content_Types].xml', '_rels/.rels'} <= names:
                raise OfficeError('invalid_package')
            types = roots['[Content_Types].xml']
            if types.tag != '{' + CT_NS + '}Types':
                raise OfficeError('invalid_package')
            main_declared = False
            for node in types:
                kind = node.get('ContentType', '')
                if any(x in kind.lower() for x in ('macro', 'signature', 'ole', 'encrypted', 'vba')):
                    raise OfficeError('unsupported_part')
                if node.tag == '{' + CT_NS + '}Override':
                    if node.get('PartName', '')[1:] not in names or not node.get('PartName', '').startswith('/'):
                        raise OfficeError('invalid_package')
                    if node.get('PartName') == '/' + main:
                        main_declared = kind == content_type
                elif node.tag != '{' + CT_NS + '}Default':
                    raise OfficeError('invalid_package')
                if not (kind.endswith('+xml') or kind == 'application/xml'):
                    raise OfficeError('unsupported_part')
            if not main_declared:
                raise OfficeError('invalid_package')
            office_targets = []
            for name, root in roots.items():
                if not name.endswith('.rels'):
                    continue
                if root.tag != '{' + REL_NS + '}Relationships':
                    raise OfficeError('invalid_package')
                base = '' if name == '_rels/.rels' else name.split('/_rels/', 1)[0] + '/'
                ids = set()
                for rel in root:
                    if rel.tag != '{' + REL_NS + '}Relationship' or not rel.get('Id') or rel.get('Id') in ids:
                        raise OfficeError('invalid_package')
                    ids.add(rel.get('Id'))
                    target = rel.get('Target', '')
                    if rel.get('TargetMode', 'Internal') != 'Internal' or rel.get('Type') not in REL_TYPES:
                        raise OfficeError('unsupported_relationship')
                    if not target or any(x in target for x in (':', '\\', '%', '?', '#')) or target.startswith('/'):
                        raise OfficeError('unsupported_relationship')
                    parts = []
                    for part in (base + target).split('/'):
                        if part == '..':
                            if not parts:
                                raise OfficeError('invalid_package')
                            parts.pop()
                        elif part not in ('', '.'):
                            parts.append(part)
                    resolved = '/'.join(parts)
                    if resolved not in names:
                        raise OfficeError('invalid_package')
                    if name == '_rels/.rels' and rel.get('Type') == OFFICE_NS + 'officeDocument':
                        office_targets.append(resolved)
            if office_targets != [main]:
                raise OfficeError('invalid_package')
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError) as error:
        if isinstance(error, OfficeError):
            raise
        raise OfficeError('invalid_package') from None


def _temp_size(root: Path) -> int:
    total = 0
    count = 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        count += len(dirs) + len(files)
        if count > 2048:
            raise OfficeError('temp_limit')
        for name in dirs + files:
            item = Path(directory) / name
            metadata = item.lstat()
            if stat.S_ISLNK(metadata.st_mode):
                raise OfficeError('unsafe_temp')
            total += metadata.st_size
            if total > MAX_TEMP_BYTES:
                raise OfficeError('temp_limit')
    return total


def _stop(process: subprocess.Popen) -> None:
    if os.name == 'posix':
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    elif process.poll() is None:
        process.kill()
    process.wait(timeout=5)


def _run_engine(engine: Path, source: Path, output: Path, profile: Path, root: Path, pdf_filter: str) -> None:
    args = [str(engine), '-env:UserInstallation=' + profile.as_uri(), '--headless', '--nologo',
            '--nodefault', '--nofirststartwizard', '--norestore', '--convert-to',
            'pdf:' + pdf_filter, '--outdir', str(output), str(source)]
    environment = os.environ.copy()
    environment.update({'TMPDIR': str(root), 'TMP': str(root), 'TEMP': str(root)})
    try:
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, shell=False, cwd=root, env=environment,
                                   start_new_session=(os.name == 'posix'))
    except OSError:
        raise OfficeError('engine_unavailable') from None
    try:
        deadline = time.monotonic() + TIMEOUT_SECONDS
        while process.poll() is None:
            if time.monotonic() >= deadline:
                raise OfficeError('engine_timeout')
            _temp_size(root)
            candidate = output / 'input.pdf'
            if candidate.exists() and candidate.stat().st_size > MAX_OUTPUT_BYTES:
                raise OfficeError('output_limit')
            time.sleep(POLL_SECONDS)
        _temp_size(root)
        if process.returncode != 0:
            raise OfficeError('engine_failed')
    finally:
        _stop(process)


def convert_office(source: Path, destination: Path) -> Path:
    """Convert an authorized synthetic fixture; create-only destination, return Path.

    Caller owns policy, isolation, OS quotas, trusted filesystem and PDF validation.
    Raises OfficeError with a fixed .code; no engine output is retained.
    """
    source, destination = Path(source), Path(destination)
    suffix = source.suffix.lower()
    if suffix not in MAIN:
        raise OfficeError('unsupported_format')
    if destination.suffix.lower() != '.pdf':
        raise OfficeError('invalid_destination')
    try:
        if source.is_symlink() or not source.is_file():
            raise OfficeError('invalid_source')
        if destination.exists() or destination.is_symlink():
            raise OfficeError('destination_exists')
        with source.open('rb') as stream:
            data = stream.read(MAX_INPUT_BYTES + 1)
        preflight_ooxml(data, suffix)
        engine = find_libreoffice()
        if engine is None:
            raise OfficeError('engine_unavailable')
        with tempfile.TemporaryDirectory(prefix='synthetic-office-') as temporary:
            root = Path(temporary).resolve()
            staged = root / ('input' + suffix)
            staged.write_bytes(data)
            output = root / 'output'
            output.mkdir()
            _run_engine(engine, staged, output, root / 'profile', root, MAIN[suffix][2])
            result = output / 'input.pdf'
            if result.is_symlink() or not result.is_file():
                raise OfficeError('invalid_output')
            with result.open('rb') as stream:
                pdf = stream.read(MAX_OUTPUT_BYTES + 1)
            if len(pdf) > MAX_OUTPUT_BYTES:
                raise OfficeError('output_limit')
            if not pdf.startswith(b'%PDF-') or b'%%EOF' not in pdf[-1024:]:
                raise OfficeError('invalid_output')
            created = False
            try:
                with destination.open('xb') as stream:
                    created = True
                    stream.write(pdf)
            except BaseException:
                if created:
                    destination.unlink(missing_ok=True)
                raise
        return destination
    except FileExistsError:
        raise OfficeError('destination_exists') from None
    except OSError:
        raise OfficeError('io_error') from None

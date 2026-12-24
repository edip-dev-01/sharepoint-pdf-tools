"""Synthetic OOXML only. Real-engine integration skips when not installed."""
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock
import zipfile

from sharepoint_pdf_tools import office


def fixture(suffix='.docx', changes=None):
    main, kind, _ = office.MAIN[suffix]
    relationship = office.OFFICE_NS
    parts = {
        '[Content_Types].xml': f'<Types xmlns="{office.CT_NS}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/{main}" ContentType="{kind}"/></Types>',
        '_rels/.rels': f'<Relationships xmlns="{office.REL_NS}"><Relationship Id="rId1" Type="{relationship}officeDocument" Target="{main}"/></Relationships>',
    }
    if suffix == '.docx':
        parts[main] = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Synthetic example</w:t></w:r></w:p></w:body></w:document>'
    elif suffix == '.xlsx':
        ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
        parts[main] = f'<workbook xmlns="{ns}" xmlns:r="{relationship[:-1]}"><sheets><sheet name="Synthetic" sheetId="1" r:id="rId1"/></sheets></workbook>'
        parts['xl/worksheets/sheet1.xml'] = f'<worksheet xmlns="{ns}"><sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>Synthetic example</t></is></c></row></sheetData></worksheet>'
        parts['xl/_rels/workbook.xml.rels'] = f'<Relationships xmlns="{office.REL_NS}"><Relationship Id="rId1" Type="{relationship}worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
    else:
        ns = 'http://schemas.openxmlformats.org/presentationml/2006/main'
        parts[main] = f'<p:presentation xmlns:p="{ns}" xmlns:r="{relationship[:-1]}"><p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst><p:sldSz cx="9144000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>'
        parts['ppt/slides/slide1.xml'] = f'<p:sld xmlns:p="{ns}"><p:cSld name="Synthetic"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"/></p:clrMapOvr></p:sld>'
        parts['ppt/_rels/presentation.xml.rels'] = f'<Relationships xmlns="{office.REL_NS}"><Relationship Id="rId1" Type="{relationship}slide" Target="slides/slide1.xml"/></Relationships>'
    # Declare non-main content types needed by real importers.
    if suffix != '.docx':
        extra, extra_kind = (('xl/worksheets/sheet1.xml', 'spreadsheetml.worksheet') if suffix == '.xlsx' else ('ppt/slides/slide1.xml', 'presentationml.slide'))
        parts['[Content_Types].xml'] = parts['[Content_Types].xml'].replace('</Types>', f'<Override PartName="/{extra}" ContentType="application/vnd.openxmlformats-officedocument.{extra_kind}+xml"/></Types>')
    parts.update(changes or {})
    data = io.BytesIO()
    with zipfile.ZipFile(data, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, value in parts.items():
            archive.writestr(name, value)
    return data.getvalue()


class OfficeTests(unittest.TestCase):
    def test_three_synthetic_formats(self):
        for suffix in office.MAIN:
            office.preflight_ooxml(fixture(suffix), suffix)

    def test_legacy_macro_formats_denied(self):
        for suffix in ('.doc', '.xls', '.ppt', '.docm', '.xlsm', '.pptm', '.odt'):
            with self.assertRaisesRegex(office.OfficeError, 'unsupported_format'):
                office.preflight_ooxml(b'', suffix)

    def test_risky_parts_denied(self):
        for name in ('word/vbaProject.bin', 'word/embeddings/oleObject1.bin', '_xmlsignatures/sig1.xml', 'EncryptionInfo', 'word/media/image.png', '../word/document.xml', '/absolute.xml', 'word/documentXxml'):
            with self.subTest(name=name), self.assertRaises(office.OfficeError):
                office.preflight_ooxml(fixture(changes={name: '<x/>'}), '.docx')

    def test_external_and_unknown_relationships_denied(self):
        for target, mode, kind in [('https://example.invalid/x', 'External', 'officeDocument'), ('file:///x', 'Internal', 'officeDocument'), ('../x', 'Internal', 'officeDocument'), ('word/document.xml', 'Internal', 'oleObject')]:
            rel = f'<Relationships xmlns="{office.REL_NS}"><Relationship Id="r1" Type="{office.OFFICE_NS}{kind}" Target="{target}" TargetMode="{mode}"/></Relationships>'
            with self.assertRaises(office.OfficeError):
                office.preflight_ooxml(fixture(changes={'_rels/.rels': rel}), '.docx')

    def test_dtd_entities_utf16_fields_formulas_denied(self):
        for xml in ('<!DOCTYPE x [<!ENTITY e "test">]><x>&e;</x>', '<x><instrText>DDE</instrText></x>', '<x><f>1+1</f></x>', '<x/>'.encode('utf-16'), '<x><!-- comment --></x>', '<x><documentProtection/></x>'):
            with self.assertRaises(office.OfficeError):
                office.preflight_ooxml(fixture(changes={'word/document.xml': xml}), '.docx')

    def test_invalid_and_size_limits(self):
        with self.assertRaises(office.OfficeError):
            office.preflight_ooxml(b'not a zip', '.docx')
        for constant, limit in [('MAX_INPUT_BYTES', 10), ('MAX_PART_BYTES', 10), ('MAX_EXPANDED_BYTES', 10), ('MAX_PARTS', 1)]:
            with patch.object(office, constant, limit), self.assertRaises(office.OfficeError):
                office.preflight_ooxml(fixture(), '.docx')
        with self.assertRaisesRegex(office.OfficeError, 'zip_limit'):
            office.preflight_ooxml(fixture(changes={'word/document.xml': '<x>' + 'a' * 100000 + '</x>'}), '.docx')

    def test_missing_engine_and_no_destination(self):
        with tempfile.TemporaryDirectory() as temp:
            source, dest = Path(temp) / 'test.docx', Path(temp) / 'test.pdf'
            source.write_bytes(fixture())
            with patch.object(office, 'find_libreoffice', return_value=None), self.assertRaisesRegex(office.OfficeError, 'engine_unavailable'):
                office.convert_office(source, dest)
            self.assertFalse(dest.exists())
            self.assertEqual(source.read_bytes(), fixture())

    def test_create_only_and_output_checks(self):
        with tempfile.TemporaryDirectory() as temp:
            source, dest = Path(temp) / 'test.docx', Path(temp) / 'test.pdf'
            source.write_bytes(fixture())
            def fake(engine, staged, output, profile, root, pdf_filter):
                self.assertEqual(staged.name, 'input.docx')
                self.assertEqual(pdf_filter, 'writer_pdf_Export')
                (output / 'input.pdf').write_bytes(b'%PDF-1.7\nsynthetic\n%%EOF')
            with patch.object(office, 'find_libreoffice', return_value=Path('/fake')), patch.object(office, '_run_engine', side_effect=fake):
                self.assertEqual(office.convert_office(source, dest), dest)
                original = dest.read_bytes()
                with self.assertRaisesRegex(office.OfficeError, 'destination_exists'):
                    office.convert_office(source, dest)
                self.assertEqual(dest.read_bytes(), original)
                dest.unlink()
                with patch.object(office, 'MAX_OUTPUT_BYTES', 4), self.assertRaisesRegex(office.OfficeError, 'output_limit'):
                    office.convert_office(source, dest)
                self.assertFalse(dest.exists())
            with patch.object(office, 'find_libreoffice', return_value=Path('/fake')), patch.object(office, '_run_engine'), self.assertRaisesRegex(office.OfficeError, 'invalid_output'):
                office.convert_office(source, dest)

    def test_timeout_and_fixed_command(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            process = Mock()
            process.poll.return_value = None
            with patch.object(office.subprocess, 'Popen', return_value=process) as spawn, patch.object(office, '_stop') as stop, patch.object(office, 'TIMEOUT_SECONDS', 0):
                with self.assertRaisesRegex(office.OfficeError, 'engine_timeout'):
                    office._run_engine(Path('/trusted/soffice'), root / 'input.docx', root, root / 'profile', root, 'writer_pdf_Export')
                self.assertFalse(spawn.call_args.kwargs['shell'])
                self.assertEqual(spawn.call_args.kwargs['stdout'], office.subprocess.DEVNULL)
                stop.assert_called_once_with(process)

    def test_temp_limit(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / 'data').write_bytes(b'synthetic')
            with patch.object(office, 'MAX_TEMP_BYTES', 1), self.assertRaisesRegex(office.OfficeError, 'temp_limit'):
                office._temp_size(Path(temp))

    @unittest.skipUnless(office.find_libreoffice(), 'LibreOffice not installed; no real-engine proof')
    def test_real_engine_synthetic_formats(self):
        with tempfile.TemporaryDirectory() as temp:
            for suffix in office.MAIN:
                with self.subTest(suffix=suffix):
                    source = Path(temp) / ('synthetic' + suffix)
                    destination = Path(temp) / (suffix[1:] + '.pdf')
                    source.write_bytes(fixture(suffix))
                    office.convert_office(source, destination)
                    self.assertTrue(destination.read_bytes().startswith(b'%PDF-'))


if __name__ == '__main__':
    unittest.main()

import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from dataclasses import replace
from sharepoint_pdf_tools.local import convert
from sharepoint_pdf_tools.worker import message
from sharepoint_pdf_tools.policy import Operation, PolicyMetadata
from test_policy import permitted


class LocalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / 'synthetic.pdf'
        from reportlab.pdfgen import canvas
        c = canvas.Canvas(str(self.source), pagesize=(200, 200))
        c.setFillColorRGB(1, 0, 0)
        c.rect(0, 0, 200, 200, fill=1)
        c.showPage()
        c.save()

    def run_conversion(self, **kwargs):
        return convert(self.source, self.root / 'result', Operation.GREYSCALE,
                       kwargs.pop('metadata', permitted()), **kwargs)

    def test_real_pdfium_greyscale_and_original_unchanged(self):
        from pypdf import PdfReader
        import pypdfium2
        before = hashlib.sha256(self.source.read_bytes()).digest()
        result = self.run_conversion(synthetic_only=True)
        self.assertEqual(result['status'], 'converted_synthetic')
        output = self.root / 'result/derivative.pdf'
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).digest(), before)
        pdf = PdfReader(output)
        images = pdf.pages[0]['/Resources']['/XObject'].get_object()
        self.assertTrue(all(obj.get_object()['/ColorSpace'] == '/DeviceGray' for obj in images.values()))
        with pypdfium2.PdfDocument(output) as doc:
            image = doc[0].render().to_pil().convert('RGB')
            r, g, b = image.getpixel((100, 100))
            self.assertEqual(r, g)
            self.assertEqual(g, b)
        self.assertEqual(self.run_conversion(synthetic_only=True)['code'], 'destination_exists')

    def test_untrusted_always_refused(self):
        self.assertEqual(self.run_conversion()['code'], 'untrusted_isolation_unavailable')

    def test_unknown_policy_refused(self):
        self.assertEqual(self.run_conversion(synthetic_only=True, metadata=PolicyMetadata())['code'], 'policy_denied')

    def test_signed_policy_refused(self):
        self.assertEqual(self.run_conversion(synthetic_only=True, metadata=replace(permitted(), signed=True))['code'], 'policy_denied')

    def test_attachments_opt_in_explicitly_unsupported(self):
        self.assertEqual(self.run_conversion(synthetic_only=True, convert_attachments=True)['code'], 'attachment_conversion_not_implemented')

    def test_encrypted_pdf_refused(self):
        from pypdf import PdfWriter
        writer = PdfWriter()
        writer.add_blank_page(100, 100)
        writer.encrypt('synthetic-password')
        writer.write(self.source)
        self.assertEqual(self.run_conversion(synthetic_only=True)['status'], 'failed')
        self.assertFalse((self.root / 'result').exists())

    def test_timeout_reports_failure(self):
        import subprocess
        with patch('sharepoint_pdf_tools.local.subprocess.run', side_effect=subprocess.TimeoutExpired('worker', 30)):
            self.assertEqual(self.run_conversion(synthetic_only=True)['code'], 'timeout')

    def test_plain_message_rendering_mock_parser_only(self):
        from pypdf import PdfReader
        msg = MagicMock()
        msg.classType = 'IPM.Note'
        msg.htmlBody = None
        msg.rtfBody = None
        msg.body = 'Synthetic message body'
        msg.sender = 'sender@example.invalid'
        msg.to = 'recipient@example.invalid'
        msg.cc = ''
        msg.date = '2000-01-01'
        msg.subject = 'Synthetic subject'
        attachment = MagicMock()
        attachment.cid = None
        attachment.hidden = False
        attachment.longFilename = 'synthetic.txt'
        msg.attachments = [attachment]
        msg.__enter__.return_value = msg
        with patch('extract_msg.openMsg', return_value=msg):
            message(self.root / 'synthetic.msg', self.root / 'message.pdf')
            text = ''.join(p.extract_text() for p in PdfReader(self.root / 'message.pdf').pages)
            for value in ('Synthetic message body', 'Synthetic subject', 'synthetic.txt', 'sender@example.invalid'):
                self.assertIn(value, text)
            msg.htmlBody = b'<img src="cid:synthetic">'
            with self.assertRaises(ValueError):
                message(self.root / 'synthetic.msg', self.root / 'rich.pdf')

    def test_invalid_message_is_not_success(self):
        self.source = self.root / 'invalid.msg'
        self.source.write_bytes(b'synthetic invalid message')
        outcome = convert(self.source, self.root / 'result', Operation.PDF, permitted(), synthetic_only=True)
        self.assertEqual(outcome['status'], 'failed')

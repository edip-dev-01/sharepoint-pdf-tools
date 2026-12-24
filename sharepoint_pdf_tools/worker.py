"""Internal synthetic-fixture worker. NOT a sandbox; never pass real documents."""
from pathlib import Path
import io
import json
import sys
from xml.sax.saxutils import escape

MAX_BYTES = 4 * 1024 * 1024


def greyscale(source, destination):
    from pypdf import PdfReader
    import pypdfium2 as pdfium
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    reader = PdfReader(source)
    if reader.is_encrypted:
        raise ValueError('encrypted')
    root = reader.trailer['/Root']
    if any(k in root for k in ('/AcroForm', '/OpenAction', '/AA', '/Names')):
        raise ValueError('unsupported_pdf_features')
    if not 0 < len(reader.pages) <= 20:
        raise ValueError('page_limit')
    for page in reader.pages:
        if '/Annots' in page or '/AA' in page:
            raise ValueError('unsupported_pdf_features')
    with pdfium.PdfDocument(source) as doc:
        out = canvas.Canvas(str(destination))
        for page in doc:
            width, height = page.get_size()
            if not (0 < width <= 1440 and 0 < height <= 1440):
                raise ValueError('page_size_limit')
            bitmap = page.render(scale=1.5)
            image = bitmap.to_pil().convert('L')
            out.setPageSize((width, height))
            out.drawImage(ImageReader(image), 0, 0, width, height)
            out.showPage()
            image.close()
            bitmap.close()
            page.close()
        out.save()


def message(source, destination):
    # A deliberately strict plain-body subset. HTML/RTF and inline images are
    # rejected rather than flattened or silently omitted.
    import extract_msg
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    with extract_msg.openMsg(str(source)) as msg:
        if msg.classType != 'IPM.Note':
            raise ValueError('unsupported_message_class')
        if msg.htmlBody or msg.rtfBody:
            raise ValueError('rich_message_not_supported')
        if not msg.body:
            raise ValueError('missing_body')
        attachments = msg.attachments
        if len(attachments) > 20:
            raise ValueError('attachment_limit')
        styles = getSampleStyleSheet()
        story = []
        def add(value):
            value = str(value or '')
            if len(value) > 100000 or any(ord(c) > 126 and c not in '\r\n\t' for c in value):
                raise ValueError('unsupported_text')
            for line in value.splitlines() or ['']:
                story.append(Paragraph(escape(line) or ' ', styles['Normal']))
        for key, value in [('From', msg.sender), ('To', msg.to), ('Cc', msg.cc),
                           ('Date', msg.date), ('Subject', msg.subject)]:
            add(key + ': ' + str(value or ''))
        story.append(Spacer(1, 12))
        add(msg.body)
        add('Attachments (original bytes retained in source MSG; not converted):')
        for attachment in attachments:
            # Do not load or execute attachments. Unsupported inline/embedded
            # semantics cannot be represented faithfully in this subset.
            if getattr(attachment, 'cid', None) or getattr(attachment, 'hidden', False):
                raise ValueError('inline_message_not_supported')
            add(attachment.longFilename or attachment.shortFilename or 'Unnamed attachment')
        SimpleDocTemplate(str(destination)).build(story)


def main():
    source, destination = Path(sys.argv[2]), Path(sys.argv[3])
    try:
        if source.stat().st_size > MAX_BYTES:
            raise ValueError('input_limit')
        if sys.argv[1] == 'greyscale' and source.suffix.lower() == '.pdf':
            greyscale(source, destination)
        elif sys.argv[1] == 'pdf' and source.suffix.lower() == '.msg':
            message(source, destination)
        elif sys.argv[1] == 'pdf':
            from .office import convert_office
            convert_office(source, destination)
        else:
            raise ValueError('unsupported_format')
        if not destination.is_file() or destination.stat().st_size > 16 * 1024 * 1024:
            raise ValueError('output_limit')
    except Exception:
        # No raw parser diagnostics or document content in logs.
        print(json.dumps({'status': 'failed', 'code': 'conversion_refused_or_failed'}))
        return 1
    print(json.dumps({'status': 'converted_synthetic'}))
    return 0


if __name__ == '__main__':
    sys.exit(main())

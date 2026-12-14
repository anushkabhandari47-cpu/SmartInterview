import pytest
import pymupdf
from docx import Document
import shutil
import subprocess

from app.rag.ingester import DocumentTextExtractionError, KnowledgeIngester


@pytest.fixture
def ingester():
    return KnowledgeIngester(db=None, vector_store=object())


def test_extracts_supported_pdf_docx_txt_and_md(tmp_path, ingester):
    pdf_path = tmp_path / "notes.pdf"
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Readable technical notes with enough text to index successfully.")
    pdf.save(pdf_path)
    pdf.close()

    docx_path = tmp_path / "notes.docx"
    docx = Document()
    docx.add_paragraph("Readable DOCX notes with enough text to index successfully.")
    docx.save(docx_path)

    txt_path = tmp_path / "notes.txt"
    txt_path.write_text("Readable TXT notes with enough text to index successfully.", encoding="utf-8")
    md_path = tmp_path / "notes.md"
    md_path.write_text("Readable MD notes with enough text to index successfully.", encoding="utf-8")

    for path in (pdf_path, docx_path, txt_path, md_path):
        assert len(ingester.extract_file_content(path)) >= 30


def test_empty_and_malformed_documents_have_specific_errors(tmp_path, ingester):
    empty_text = tmp_path / "empty.txt"
    empty_text.write_bytes(b"")
    with pytest.raises(DocumentTextExtractionError, match="text document is empty"):
        ingester.extract_file_content(empty_text)

    malformed_pdf = tmp_path / "malformed.pdf"
    malformed_pdf.write_bytes(b"not a PDF")
    with pytest.raises(DocumentTextExtractionError, match="PDF is malformed or unreadable"):
        ingester.extract_file_content(malformed_pdf)

    malformed_docx = tmp_path / "malformed.docx"
    malformed_docx.write_bytes(b"not a DOCX")
    with pytest.raises(DocumentTextExtractionError, match="DOCX is malformed or unreadable"):
        ingester.extract_file_content(malformed_docx)

    protected_docx = tmp_path / "protected.docx"
    protected_docx.write_bytes(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"encrypted")
    with pytest.raises(DocumentTextExtractionError, match="DOCX appears to be password-protected"):
        ingester.extract_file_content(protected_docx)


def _make_image_pdf(path, page_count=1):
    doc = pymupdf.open()
    for _ in range(page_count):
        page = doc.new_page()
        page.insert_image(
            pymupdf.Rect(72, 72, 200, 200),
            pixmap=pymupdf.Pixmap(pymupdf.csRGB, 1, 1, b"\xff\xff\xff", 0),
        )
    doc.save(path)
    doc.close()


def test_text_pdf_never_invokes_ocr(tmp_path, ingester, monkeypatch):
    path = tmp_path / "text.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "This PDF already has selectable text and is ready for indexing.")
    doc.save(path)
    doc.close()
    monkeypatch.setattr(ingester, "_tesseract_command", lambda: pytest.fail("OCR should be skipped"))
    assert "selectable text" in ingester.extract_file_content(path)


def test_scanned_multipage_pdf_uses_ocr_in_page_order(tmp_path, ingester, monkeypatch):
    path = tmp_path / "scanned.pdf"
    _make_image_pdf(path, page_count=2)
    monkeypatch.setattr(ingester, "_tesseract_command", lambda: ("tesseract", None))
    monkeypatch.setattr(
        ingester,
        "_ocr_pdf_page",
        lambda page, page_number, executable, tessdata, timeout: (
            "First scanned page has enough recognized words for ingestion." if page_number == 1
            else "Second scanned page follows the first in the output."
        ),
    )
    text = ingester.extract_file_content(path)
    assert text.index("First scanned page") < text.index("Second scanned page")


def test_mixed_text_and_image_pdf_combines_native_and_ocr_text(tmp_path, ingester, monkeypatch):
    path = tmp_path / "mixed.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Native selectable heading")
    page.insert_image(
        pymupdf.Rect(72, 100, 200, 220),
        pixmap=pymupdf.Pixmap(pymupdf.csRGB, 1, 1, b"\xff\xff\xff", 0),
    )
    doc.save(path)
    doc.close()
    monkeypatch.setattr(ingester, "_tesseract_command", lambda: ("tesseract", None))
    monkeypatch.setattr(
        ingester,
        "_ocr_pdf_page",
        lambda *args: "Native selectable heading\nScanned inset contains additional indexed notes.",
    )
    text = ingester.extract_file_content(path)
    assert text.count("Native selectable heading") == 1
    assert "Scanned inset contains additional indexed notes" in text


def test_unreadable_scan_returns_clear_error(tmp_path, ingester, monkeypatch):
    path = tmp_path / "unreadable.pdf"
    _make_image_pdf(path)
    monkeypatch.setattr(ingester, "_tesseract_command", lambda: ("tesseract", None))
    monkeypatch.setattr(ingester, "_ocr_pdf_page", lambda *args: "")
    with pytest.raises(DocumentTextExtractionError, match="OCR could not read meaningful text"):
        ingester.extract_file_content(path)


def test_scanned_pdf_reports_missing_tesseract(tmp_path, ingester, monkeypatch):
    path = tmp_path / "scanned-no-ocr.pdf"
    _make_image_pdf(path)
    monkeypatch.setattr(ingester, "_tesseract_command", lambda: (_ for _ in ()).throw(
        DocumentTextExtractionError("Tesseract OCR is not installed or not on PATH.")
    ))
    with pytest.raises(DocumentTextExtractionError, match="Tesseract OCR is not installed"):
        ingester.extract_file_content(path)


def test_ocr_timeout_is_reported_with_page_number(tmp_path, ingester, monkeypatch):
    path = tmp_path / "timeout.pdf"
    _make_image_pdf(path)
    with pymupdf.open(stream=path.read_bytes(), filetype="pdf") as document:
        def timeout(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="tesseract", timeout=kwargs["timeout"])

        monkeypatch.setattr("app.rag.ingester.subprocess.run", timeout)
        with pytest.raises(DocumentTextExtractionError, match="OCR timed out on PDF page 1"):
            ingester._ocr_pdf_page(document[0], 1, "tesseract", None, 1)


def test_pdf_page_count_limit_is_enforced_before_ocr(tmp_path, ingester):
    path = tmp_path / "too-many-pages.pdf"
    doc = pymupdf.open()
    for _ in range(101):
        doc.new_page()
    doc.save(path)
    doc.close()
    with pytest.raises(DocumentTextExtractionError, match="upload limit is 100 pages"):
        ingester.extract_file_content(path)


def test_real_tesseract_scanned_pdf_ocr_when_installed(tmp_path, ingester):
    executable = shutil.which("tesseract")
    if not executable:
        pytest.skip("Tesseract OCR executable is not installed")
    language_check = subprocess.run([executable, "--list-langs"], capture_output=True, timeout=10)
    if language_check.returncode or b"eng" not in language_check.stdout:
        pytest.skip("Tesseract English language data is not installed")

    source = pymupdf.open()
    page = source.new_page()
    page.insert_text((72, 72), "Scanned page OCR verification text", fontsize=24)
    pixmap = page.get_pixmap(dpi=200, alpha=False)
    scanned = pymupdf.open()
    scanned_page = scanned.new_page()
    scanned_page.insert_image(scanned_page.rect, pixmap=pixmap)
    path = tmp_path / "real-scanned.pdf"
    scanned.save(path)
    scanned.close()
    source.close()
    text = ingester.extract_file_content(path)
    assert "verification" in text.lower()


def test_scanned_and_password_protected_pdfs_are_not_silently_indexed(tmp_path, ingester, monkeypatch):
    empty_path = tmp_path / "empty.pdf"
    empty = pymupdf.open()
    empty.new_page()
    empty.save(empty_path)
    empty.close()
    with pytest.raises(DocumentTextExtractionError, match="PDF is empty or contains no extractable text"):
        ingester.extract_file_content(empty_path)

    scanned_path = tmp_path / "scanned.pdf"
    _make_image_pdf(scanned_path)
    monkeypatch.setattr(ingester, "_tesseract_command", lambda: (_ for _ in ()).throw(
        DocumentTextExtractionError("Tesseract OCR is not installed or not on PATH.")
    ))
    with pytest.raises(DocumentTextExtractionError, match="Tesseract OCR is not installed"):
        ingester.extract_file_content(scanned_path)

    protected_path = tmp_path / "protected.pdf"
    protected = pymupdf.open()
    protected.new_page().insert_text((72, 72), "Password protected document")
    protected.save(
        protected_path,
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="owner-password",
        user_pw="user-password",
    )
    protected.close()
    with pytest.raises(DocumentTextExtractionError, match="password-protected"):
        ingester.extract_file_content(protected_path)


def test_binary_text_and_unsupported_extensions_are_rejected(tmp_path, ingester):
    binary_text = tmp_path / "binary.txt"
    binary_text.write_bytes(b"\x00\x01\x02")
    with pytest.raises(DocumentTextExtractionError, match="binary data"):
        ingester.extract_file_content(binary_text)

    unsupported = tmp_path / "notes.pptx"
    unsupported.write_bytes(b"placeholder")
    with pytest.raises(DocumentTextExtractionError, match="Supported formats are PDF, DOCX, TXT, and MD"):
        ingester.extract_file_content(unsupported)

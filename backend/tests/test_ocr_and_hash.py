from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter

from app.ocr.base import ReceiptIngestError
from app.ocr.file_store import ingest_receipt_file, sha256_file_bytes
from app.ocr.tesseract_reader import TesseractOcrReader

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "receipts"
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


def _upload(filename: str, data: bytes, content_type: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(filename=filename, data=data, content_type=content_type)


def _tesseract_available() -> bool:
    return Path(TESSERACT_CMD).exists()


def _write_sample_png(path: Path) -> None:
    image = Image.new("RGB", (900, 220), "white")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.load_default(size=36)
    except TypeError:
        font = ImageFont.load_default()
    draw.text((24, 80), "UBER TRIP 2026-12-05 Total INR 1850.00", fill="black", font=font)
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG")


def _text_pdf_bytes(text: str) -> bytes:
    # Minimal one-page PDF with a text content stream.
    stream = f"BT /F1 12 Tf 50 700 Td ({text}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        b"4 0 obj << /Length %d >> stream\n" % len(stream) + stream + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(pdf))
        pdf.extend(obj)
    xref_start = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("latin-1"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("latin-1"))
    pdf.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_start}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(pdf)


def _blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


@pytest.fixture(scope="module", autouse=True)
def sample_png() -> Path:
    path = FIXTURES_DIR / "receipt_sample.png"
    if not path.exists():
        _write_sample_png(path)
    return path


def test_same_bytes_different_names_have_same_hash() -> None:
    data = b"receipt-bytes-123"

    assert sha256_file_bytes(data) == sha256_file_bytes(data)
    assert len(sha256_file_bytes(data)) == 64
    assert sha256_file_bytes(data) == sha256_file_bytes(data)


def test_empty_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ReceiptIngestError):
        ingest_receipt_file(
            _upload("receipt.jpg", b"", "image/jpeg"),
            upload_dir=tmp_path,
        )


def test_exe_upload_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ReceiptIngestError):
        ingest_receipt_file(
            _upload("notepad.exe", b"MZ", "application/octet-stream"),
            upload_dir=tmp_path,
        )


def test_oversize_upload_is_rejected(tmp_path: Path) -> None:
    data = b"a" * (10 * 1024 * 1024 + 1)
    with pytest.raises(ReceiptIngestError):
        ingest_receipt_file(
            _upload("receipt.jpg", data, "image/jpeg"),
            upload_dir=tmp_path,
            max_upload_mb=10,
        )


def test_saved_path_stays_inside_upload_dir(tmp_path: Path) -> None:
    ingested = ingest_receipt_file(
        _upload("receipt.pdf", _text_pdf_bytes("UBER 1850"), "application/pdf"),
        upload_dir=tmp_path,
    )

    stored = tmp_path / Path(ingested.receipt_path).name
    assert stored.exists()
    assert stored.resolve().is_relative_to(tmp_path.resolve())
    assert ingested.receipt_hash == sha256_file_bytes(_text_pdf_bytes("UBER 1850"))


def test_path_traversal_filename_cannot_escape_upload_dir(tmp_path: Path) -> None:
    ingested = ingest_receipt_file(
        _upload("../secret.jpg", _png_bytes(), "image/jpeg"),
        upload_dir=tmp_path,
        ocr_reader=_StubOcr("UBER TRIP"),
    )

    stored = tmp_path / Path(ingested.receipt_path).name
    assert stored.exists()
    assert stored.resolve().is_relative_to(tmp_path.resolve())
    assert "secret" not in stored.name
    assert stored.suffix == ".jpg"


def test_same_bytes_keep_hash_when_filename_changes(tmp_path: Path) -> None:
    data = _text_pdf_bytes("TAJ CAFE 4800")
    first = ingest_receipt_file(
        _upload("one.pdf", data, "application/pdf"),
        upload_dir=tmp_path,
    )
    second = ingest_receipt_file(
        _upload("two.pdf", data, "application/pdf"),
        upload_dir=tmp_path,
    )

    assert first.receipt_hash == second.receipt_hash
    assert first.receipt_path != second.receipt_path


def test_text_pdf_returns_extracted_text(tmp_path: Path) -> None:
    ingested = ingest_receipt_file(
        _upload("receipt.pdf", _text_pdf_bytes("UBER TRIP TOTAL 1850"), "application/pdf"),
        upload_dir=tmp_path,
    )

    assert "UBER" in ingested.raw_text
    assert ingested.raw_text.strip()


def test_blank_pdf_keeps_file_and_returns_extract_error(tmp_path: Path) -> None:
    ingested = ingest_receipt_file(
        _upload("scan.pdf", _blank_pdf_bytes(), "application/pdf"),
        upload_dir=tmp_path,
    )

    stored = tmp_path / Path(ingested.receipt_path).name
    assert stored.exists()
    assert ingested.raw_text == ""
    assert ingested.extract_error
    assert "paste the receipt text instead" in ingested.extract_error


def test_jpeg_mime_with_jpg_suffix_is_accepted(tmp_path: Path) -> None:
    ingested = ingest_receipt_file(
        _upload("receipt.jpg", _png_bytes(), "image/jpeg"),
        upload_dir=tmp_path,
        ocr_reader=_StubOcr("HOTEL TAJ"),
    )

    assert ingested.raw_text == "HOTEL TAJ"


def test_generic_or_missing_mime_is_accepted_when_suffix_allowed(tmp_path: Path) -> None:
    octet = ingest_receipt_file(
        _upload("receipt.png", _png_bytes(), "application/octet-stream"),
        upload_dir=tmp_path,
        ocr_reader=_StubOcr("UBER TRIP"),
    )
    missing = ingest_receipt_file(
        _upload("receipt.png", _png_bytes(), None),
        upload_dir=tmp_path,
        ocr_reader=_StubOcr("UBER TRIP"),
    )

    assert octet.raw_text == "UBER TRIP"
    assert missing.raw_text == "UBER TRIP"


@pytest.mark.skipif(not _tesseract_available(), reason="Tesseract is not installed")
def test_image_ocr_returns_text_when_tesseract_installed(sample_png: Path, tmp_path: Path) -> None:
    ingested = ingest_receipt_file(
        _upload("receipt_sample.png", sample_png.read_bytes(), "image/png"),
        upload_dir=tmp_path,
        ocr_reader=TesseractOcrReader(TESSERACT_CMD),
    )

    assert ingested.raw_text.strip()
    assert ingested.receipt_hash == sha256_file_bytes(sample_png.read_bytes())


class _StubOcr:
    def __init__(self, text: str) -> None:
        self.text = text

    def read(self, file_path: str) -> str:
        return self.text


def _png_bytes() -> bytes:
    image = Image.new("RGB", (20, 20), "white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()

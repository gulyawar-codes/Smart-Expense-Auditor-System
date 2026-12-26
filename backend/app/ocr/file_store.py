import hashlib
import uuid
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import BACKEND_DIR, Settings, get_settings
from app.ocr.base import IOcrReader, ReceiptIngestError
from app.ocr.tesseract_reader import TesseractOcrReader

ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
ALLOWED_MIME_TYPES = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/pdf",
}
GENERIC_MIME_TYPES = {
    "application/octet-stream",
    "binary/octet-stream",
}
PDF_EMPTY_TEXT_ERROR = "PDF has no extractable text; paste the receipt text instead"


@dataclass(frozen=True)
class IngestedReceipt:
    raw_text: str
    receipt_path: str
    receipt_hash: str
    extract_error: str | None = None


def sha256_file_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resolve_upload_dir(upload_dir: str | Path) -> Path:
    path = Path(upload_dir)
    if not path.is_absolute():
        path = BACKEND_DIR / path
    return path


def save_upload(data: bytes, suffix: str, upload_dir: str | Path) -> str:
    directory = resolve_upload_dir(upload_dir)
    directory.mkdir(parents=True, exist_ok=True)

    normalized_suffix = suffix.lower() if suffix.startswith(".") else f".{suffix.lower()}"
    stored_name = f"{uuid.uuid4().hex}{normalized_suffix}"
    stored_path = directory / stored_name
    stored_path.write_bytes(data)

    relative_dir = Path(upload_dir).name if Path(upload_dir).is_absolute() else Path(upload_dir).as_posix()
    return f"{relative_dir}/{stored_name}"


def ingest_receipt_file(
    upload: object,
    *,
    settings: Settings | None = None,
    upload_dir: str | Path | None = None,
    max_upload_mb: int | None = None,
    ocr_reader: IOcrReader | None = None,
) -> IngestedReceipt:
    active_settings = settings or get_settings()
    data, filename, content_type = _read_upload(upload)
    suffix = _suffix_from_filename(filename)
    _validate_upload(
        data=data,
        suffix=suffix,
        content_type=content_type,
        max_upload_mb=max_upload_mb if max_upload_mb is not None else active_settings.max_upload_mb,
    )

    receipt_hash = sha256_file_bytes(data)
    target_dir = upload_dir if upload_dir is not None else active_settings.upload_dir
    receipt_path = save_upload(data, suffix, target_dir)
    stored_file = resolve_upload_dir(target_dir) / Path(receipt_path).name

    extract_error: str | None = None
    try:
        if suffix == ".pdf":
            raw_text = _extract_pdf_text(data)
        else:
            reader = ocr_reader or TesseractOcrReader(active_settings.tesseract_cmd)
            raw_text = reader.read(str(stored_file))
    except Exception as exc:
        raw_text = ""
        extract_error = str(exc).strip() or "Could not read receipt text"

    return IngestedReceipt(
        raw_text=raw_text,
        receipt_path=receipt_path,
        receipt_hash=receipt_hash,
        extract_error=extract_error,
    )


def _read_upload(upload: object) -> tuple[bytes, str, str | None]:
    if isinstance(upload, (bytes, bytearray)):
        raise ReceiptIngestError("Upload filename is required")

    filename = str(getattr(upload, "filename", "") or "")
    content_type = getattr(upload, "content_type", None)
    if content_type is not None:
        content_type = str(content_type)

    if hasattr(upload, "data") and isinstance(upload.data, (bytes, bytearray)):
        data = bytes(upload.data)
    elif hasattr(upload, "file") and hasattr(upload.file, "read"):
        data = upload.file.read()
        if hasattr(upload.file, "seek"):
            upload.file.seek(0)
    elif hasattr(upload, "read"):
        data = upload.read()
    else:
        raise ReceiptIngestError("Upload body is missing")

    if isinstance(data, str):
        data = data.encode("utf-8")
    if not isinstance(data, (bytes, bytearray)):
        raise ReceiptIngestError("Upload body is missing")
    return bytes(data), filename, content_type


def _suffix_from_filename(filename: str) -> str:
    if not filename or not filename.strip():
        raise ReceiptIngestError("Upload filename is required")
    name = Path(filename.replace("\\", "/")).name
    suffix = Path(name).suffix.lower()
    if not suffix:
        raise ReceiptIngestError("Upload file type is not allowed")
    return suffix


def _validate_upload(
    data: bytes,
    suffix: str,
    content_type: str | None,
    max_upload_mb: int,
) -> None:
    if not data:
        raise ReceiptIngestError("Upload body is empty")

    max_bytes = max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise ReceiptIngestError(f"Upload exceeds {max_upload_mb} MB")

    if suffix not in ALLOWED_SUFFIXES:
        raise ReceiptIngestError("Upload file type is not allowed")

    if content_type:
        mime = content_type.split(";")[0].strip().lower()
        if mime and mime not in ALLOWED_MIME_TYPES and mime not in GENERIC_MIME_TYPES:
            raise ReceiptIngestError("Upload file type is not allowed")


def _extract_pdf_text(data: bytes) -> str:
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as exc:
                raise ReceiptIngestError(
                    "Unable to extract PDF text; paste the receipt text instead"
                ) from exc
        pages = [page.extract_text() or "" for page in reader.pages]
    except ReceiptIngestError:
        raise
    except (PdfReadError, Exception) as exc:
        raise ReceiptIngestError(
            "Unable to extract PDF text; paste the receipt text instead"
        ) from exc

    combined = "\n".join(part.strip() for part in pages if part and part.strip()).strip()
    if not combined:
        raise ReceiptIngestError(PDF_EMPTY_TEXT_ERROR)
    return combined

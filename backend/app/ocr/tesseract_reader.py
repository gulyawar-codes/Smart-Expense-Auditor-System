from pathlib import Path

from PIL import Image, UnidentifiedImageError

from app.ocr.base import IOcrReader, ReceiptIngestError

TESSERACT_SETUP_HINT = (
    "Tesseract is not installed or TESSERACT_CMD is not set. "
    "Install Tesseract OCR and set TESSERACT_CMD, or paste the receipt text instead."
)


class TesseractOcrReader(IOcrReader):
    def __init__(self, tesseract_cmd: str = "") -> None:
        self.tesseract_cmd = (tesseract_cmd or "").strip()

    def read(self, file_path: str) -> str:
        try:
            import pytesseract
        except ImportError as exc:
            raise ReceiptIngestError(TESSERACT_SETUP_HINT) from exc

        if self.tesseract_cmd:
            pytesseract.pytesseract.tesseract_cmd = self.tesseract_cmd

        path = Path(file_path)
        try:
            with Image.open(path) as image:
                text = pytesseract.image_to_string(image)
        except UnidentifiedImageError as exc:
            raise ReceiptIngestError("Receipt image could not be opened") from exc
        except pytesseract.TesseractNotFoundError as exc:
            raise ReceiptIngestError(TESSERACT_SETUP_HINT) from exc
        except OSError as exc:
            raise ReceiptIngestError(TESSERACT_SETUP_HINT) from exc

        cleaned = (text or "").strip()
        if not cleaned:
            raise ReceiptIngestError("OCR returned no text")
        return cleaned

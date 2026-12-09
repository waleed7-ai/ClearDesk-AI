from pathlib import Path

import pymupdf
from pydantic import BaseModel

from src.config import settings


class DocumentProcessingError(Exception):
    """Raised when a document cannot be processed."""


class DocumentResult(BaseModel):
    filename: str
    file_type: str
    text: str
    page_count: int
    character_count: int
    truncated: bool = False


class DocumentProcessor:

    SUPPORTED_TYPES = {".pdf", ".txt"}

    def __init__(self):
        self.max_size_bytes = (
            settings.max_upload_size_mb * 1024 * 1024
        )

        self.max_chars = settings.max_document_chars

    def process(
        self,
        filename: str,
        file_bytes: bytes
    ) -> DocumentResult:

        extension = Path(filename).suffix.lower()

        if extension not in self.SUPPORTED_TYPES:
            raise DocumentProcessingError(
                "Unsupported file type. "
                "Please upload a PDF or TXT file."
            )

        if not file_bytes:
            raise DocumentProcessingError(
                "The uploaded file is empty."
            )

        if len(file_bytes) > self.max_size_bytes:
            raise DocumentProcessingError(
                f"File exceeds the "
                f"{settings.max_upload_size_mb} MB limit."
            )

        if extension == ".pdf":
            text, page_count = self._extract_pdf(
                file_bytes
            )
        else:
            text, page_count = self._extract_txt(
                file_bytes
            )

        text = text.strip()

        if not text:
            raise DocumentProcessingError(
                "No readable text was found. "
                "Scanned documents may require OCR."
            )

        truncated = len(text) > self.max_chars

        if truncated:
            text = text[:self.max_chars]

        return DocumentResult(
            filename=Path(filename).name,
            file_type=extension.lstrip("."),
            text=text,
            page_count=page_count,
            character_count=len(text),
            truncated=truncated
        )

    def _extract_pdf(self, file_bytes: bytes):

        try:
            with pymupdf.open(
                stream=file_bytes,
                filetype="pdf"
            ) as document:

                if document.needs_pass:
                    raise DocumentProcessingError(
                        "Password-protected PDFs "
                        "are not supported."
                    )

                page_count = len(document)

                if page_count > 100:
                    raise DocumentProcessingError(
                        "PDF exceeds the 100-page limit."
                    )

                pages = []

                for page in document:
                    pages.append(
                        page.get_text(sort=True)
                    )

                return "\n\n".join(pages), page_count

        except DocumentProcessingError:
            raise

        except Exception as error:
            raise DocumentProcessingError(
                "The PDF could not be read. "
                "It may be corrupted or invalid."
            ) from error

    def _extract_txt(self, file_bytes: bytes):

        try:
            text = file_bytes.decode("utf-8-sig")
            return text, 1

        except UnicodeDecodeError as error:
            raise DocumentProcessingError(
                "Text files must use UTF-8 encoding."
            ) from error


document_processor = DocumentProcessor()
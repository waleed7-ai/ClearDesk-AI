import pymupdf
import pytest

from src.document_processor import (
    DocumentProcessor,
    DocumentProcessingError
)


@pytest.fixture
def processor():
    return DocumentProcessor()


def test_text_extraction(processor):

    result = processor.process(
        "request.txt",
        b"Employee requires access to the finance system."
    )

    assert "finance system" in result.text
    assert result.file_type == "txt"
    assert result.page_count == 1
    assert result.truncated is False


def test_pdf_extraction(processor):

    with pymupdf.open() as document:

        page = document.new_page()

        page.insert_text(
            (72, 72),
            "Synthetic employee access request"
        )

        pdf_bytes = document.tobytes()

    result = processor.process(
        "request.pdf",
        pdf_bytes
    )

    assert "employee access request" in result.text
    assert result.file_type == "pdf"
    assert result.page_count == 1


def test_unsupported_file_type(processor):

    with pytest.raises(DocumentProcessingError):
        processor.process(
            "request.exe",
            b"invalid content"
        )


def test_empty_file(processor):

    with pytest.raises(DocumentProcessingError):
        processor.process("request.txt", b"")


def test_blank_document(processor):

    with pytest.raises(DocumentProcessingError):
        processor.process("request.txt", b"   ")


def test_corrupted_pdf(processor):

    with pytest.raises(DocumentProcessingError):
        processor.process(
            "request.pdf",
            b"not a valid PDF"
        )


def test_file_size_limit(processor):

    processor.max_size_bytes = 10

    with pytest.raises(DocumentProcessingError):
        processor.process(
            "request.txt",
            b"A" * 11
        )


def test_text_truncation(processor):

    processor.max_chars = 20

    result = processor.process(
        "request.txt",
        b"A" * 100
    )

    assert result.truncated is True
    assert result.character_count == 20


def test_invalid_text_encoding(processor):

    with pytest.raises(DocumentProcessingError):
        processor.process(
            "request.txt",
            b"\xff\xfe\xff"
        )


def test_pdf_without_text(processor):

    with pymupdf.open() as document:
        document.new_page()
        pdf_bytes = document.tobytes()

    with pytest.raises(DocumentProcessingError):
        processor.process(
            "blank.pdf",
            pdf_bytes
        )

from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from docx import Document


def extract_document_text(filename: str, content: bytes) -> str:
    """Extract text from PDF and DOCX documents."""

    extension = Path(filename).suffix.lower()

    try:
        if extension == ".pdf":
            reader = PdfReader(BytesIO(content))
            pages = [
                page.extract_text() or ""
                for page in reader.pages
            ]
            text = "\n".join(pages)

        elif extension == ".docx":
            document = Document(BytesIO(content))

            parts = [
                paragraph.text
                for paragraph in document.paragraphs
                if paragraph.text.strip()
            ]

            for table in document.tables:
                for row in table.rows:
                    row_text = " | ".join(
                        cell.text.strip()
                        for cell in row.cells
                    )
                    if row_text.strip():
                        parts.append(row_text)

            text = "\n".join(parts)

        else:
            raise ValueError(
                "Only PDF and DOCX files are supported."
            )

    except ValueError:
        raise

    except Exception as exc:
        raise ValueError(
            "Could not read the document. Check whether it is valid."
        ) from exc

    text = "\n".join(
        line.strip()
        for line in text.splitlines()
        if line.strip()
    )

    if not text:
        raise ValueError(
            "No readable text found in the document."
        )

    return text

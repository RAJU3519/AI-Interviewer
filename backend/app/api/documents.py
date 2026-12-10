
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.services.document_service import extract_document_text
from app.rag.indexing_service import index_document
from app.services.storage_service import (
    data_directory,
    storage_is_configured,
    upload_object,
)


router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

STORAGE_DIR = data_directory() / "documents"


@router.post("/extract")
async def upload_document(file: UploadFile = File(...)):

    filename = Path(file.filename or "").name
    extension = Path(filename).suffix.lower()

    if extension not in [".pdf", ".docx"]:
        raise HTTPException(
            status_code=415,
            detail="Only PDF and DOCX files are supported."
        )

    content = await file.read(MAX_FILE_SIZE + 1)
    await file.close()

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds the 10 MB limit."
        )

    try:
        extracted_text = extract_document_text(
            filename,
            content
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    document_id = str(uuid4())

    text_bytes = extracted_text.encode("utf-8")

    if storage_is_configured():
        await upload_object(
            f"documents/{document_id}.txt",
            text_bytes,
            content_type="text/plain; charset=utf-8",
        )
    else:
        # Local development fallback. Vercel production must configure
        # Supabase Storage because serverless filesystems are temporary.
        STORAGE_DIR.mkdir(parents=True, exist_ok=True)
        text_file = STORAGE_DIR / f"{document_id}.txt"
        text_file.write_bytes(text_bytes)

    return {
        "message": "Document uploaded and processed successfully.",
        "document_id": document_id,
        "filename": filename,
        "file_type": extension,
        "character_count": len(extracted_text),
        "text_preview": extracted_text[:1200]
    }


@router.post("/{document_id}/index")
async def index_uploaded_document(document_id: str):

    try:
        result = await index_document(document_id)

        return result

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except RuntimeError:
        raise HTTPException(
            status_code=502,
            detail="Document indexing failed."
        )


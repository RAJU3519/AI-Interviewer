
from pathlib import Path
from uuid import UUID

from app.rag.chunking_service import chunk_text
from app.rag.vector_store import FAISSVectorStore
from app.services.embedding_service import generate_embeddings
from app.services.storage_service import (
    data_directory,
    storage_is_configured,
    sync_object_to_path,
    upload_object,
)


DATA_DIR = data_directory()
DOCUMENTS_DIR = DATA_DIR / "documents"
VECTOR_STORE_DIR = DATA_DIR / "vector_store"

EMBEDDING_DIMENSION = 768
EMBEDDING_BATCH_SIZE = 16


async def index_document(document_id: str) -> dict:
    """
    Read an uploaded document, split it into chunks,
    generate embeddings and store them in FAISS.
    """

    try:
        document_id = str(UUID(document_id))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid document ID.") from exc

    document_path = DOCUMENTS_DIR / f"{document_id}.txt"

    if storage_is_configured():
        downloaded = await sync_object_to_path(
            f"documents/{document_id}.txt",
            document_path,
            missing_ok=True,
        )
        if not downloaded:
            raise FileNotFoundError("Document not found.")
    elif not document_path.exists():
        raise FileNotFoundError("Document not found.")

    text = document_path.read_text(encoding="utf-8")

    chunks = chunk_text(
        text,
        chunk_size=1000,
        overlap=150
    )

    if not chunks:
        raise ValueError("Document contains no readable text.")

    index_path = VECTOR_STORE_DIR / "index.faiss"
    metadata_path = VECTOR_STORE_DIR / "metadata.json"

    if storage_is_configured():
        await sync_object_to_path(
            "vector_store/index.faiss", index_path, missing_ok=True
        )
        await sync_object_to_path(
            "vector_store/metadata.json", metadata_path, missing_ok=True
        )

    if index_path.exists() != metadata_path.exists():
        raise RuntimeError("Vector store files are incomplete.")

    if index_path.exists():
        store = FAISSVectorStore.load(VECTOR_STORE_DIR)

        already_indexed = any(
            item.get("document_id") == document_id
            for item in store.metadata
        )

        if already_indexed:
            raise ValueError("Document has already been indexed.")

    else:
        store = FAISSVectorStore(
            dimension=EMBEDDING_DIMENSION
        )

    embeddings = []

    # Generate embeddings in batches to limit memory usage.
    for start in range(0, len(chunks), EMBEDDING_BATCH_SIZE):

        batch = chunks[start:start + EMBEDDING_BATCH_SIZE]

        batch_embeddings = await generate_embeddings(batch, task_type="RETRIEVAL_DOCUMENT")

        embeddings.extend(batch_embeddings)

    if len(embeddings) != len(chunks):
        raise RuntimeError("Embedding count does not match chunk count.")

    metadata = [
        {
            "document_id": document_id,
            "chunk_id": f"{document_id}_{i}",
            "chunk_index": i,
            "text": chunk
        }
        for i, chunk in enumerate(chunks)
    ]

    store.add_embeddings(
        embeddings=embeddings,
        metadatas=metadata
    )

    store.save(VECTOR_STORE_DIR)

    if storage_is_configured():
        await upload_object(
            "vector_store/index.faiss",
            index_path.read_bytes(),
            content_type="application/octet-stream",
        )
        await upload_object(
            "vector_store/metadata.json",
            metadata_path.read_bytes(),
            content_type="application/json",
        )

    return {
        "document_id": document_id,
        "chunk_count": len(chunks),
        "embedding_count": len(embeddings),
        "embedding_dimension": EMBEDDING_DIMENSION,
        "total_vectors_in_store": store.size,
        "message": "Document indexed successfully."
    }

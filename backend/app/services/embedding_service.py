import math
import os

import httpx


EMBEDDING_MODEL = "gemini-embedding-001"
EMBEDDING_DIMENSION = 768
GEMINI_EMBED_URL = (
    "https://generativelanguage.googleapis.com/v1beta/"
    f"models/{EMBEDDING_MODEL}:batchEmbedContents"
)


class EmbeddingServiceError(RuntimeError):
    """Raised when cloud embedding generation fails."""


async def generate_embeddings(
    texts: list[str],
    task_type: str = "RETRIEVAL_DOCUMENT",
) -> list[list[float]]:
    """
    Generate Gemini embeddings for document chunks or search queries.

    Use RETRIEVAL_DOCUMENT for indexed chunks and RETRIEVAL_QUERY for
    user questions so the model can optimize each side of retrieval.
    """
    if not texts:
        raise ValueError("At least one text is required.")

    normalized_texts = []
    for text in texts:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("All input texts must be non-empty strings.")
        normalized_texts.append(text.strip())

    if task_type not in {"RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"}:
        raise ValueError("Unsupported embedding task type.")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise EmbeddingServiceError(
            "GEMINI_API_KEY is not configured on the backend."
        )

    requests = [
        {
            "model": f"models/{EMBEDDING_MODEL}",
            "content": {"parts": [{"text": text}]},
            "taskType": task_type,
            "outputDimensionality": EMBEDDING_DIMENSION,
        }
        for text in normalized_texts
    ]

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                GEMINI_EMBED_URL,
                headers={"x-goog-api-key": api_key},
                json={"requests": requests},
            )
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        raise EmbeddingServiceError(
            f"Could not generate Gemini embeddings: {exc}"
        ) from exc

    raw_embeddings = data.get("embeddings")
    if not isinstance(raw_embeddings, list):
        raise EmbeddingServiceError(
            "Invalid embedding response from Gemini."
        )

    if len(raw_embeddings) != len(normalized_texts):
        raise EmbeddingServiceError(
            "Embedding count does not match input text count."
        )

    results = []
    for item in raw_embeddings:
        vector = item.get("values") if isinstance(item, dict) else None
        if not isinstance(vector, list) or len(vector) != EMBEDDING_DIMENSION:
            raise EmbeddingServiceError(
                f"Expected a {EMBEDDING_DIMENSION}-dimensional embedding."
            )

        try:
            values = [float(value) for value in vector]
        except (TypeError, ValueError) as exc:
            raise EmbeddingServiceError(
                "Embedding contains non-numeric values."
            ) from exc

        if not all(math.isfinite(value) for value in values):
            raise EmbeddingServiceError(
                "Embedding contains invalid numerical values."
            )
        results.append(values)

    return results

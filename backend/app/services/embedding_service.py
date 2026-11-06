
import math

import httpx


OLLAMA_EMBED_URL = "http://localhost:11434/api/embed"
EMBEDDING_MODEL = "all-minilm"


class EmbeddingServiceError(RuntimeError):
    """Raised when embedding generation fails."""


async def generate_embeddings(
    texts: list[str]
) -> list[list[float]]:
    """
    Generate vector embeddings for a batch of texts using Ollama.

    Returns one numerical vector for each input text.
    """

    if not texts:
        raise ValueError("At least one text is required.")

    normalized_texts = []

    for text in texts:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("All input texts must be non-empty strings.")

        normalized_texts.append(text.strip())

    payload = {
        "model": EMBEDDING_MODEL,
        "input": normalized_texts
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                OLLAMA_EMBED_URL,
                json=payload
            )

            response.raise_for_status()
            data = response.json()

    except httpx.HTTPError as exc:
        raise EmbeddingServiceError(
            f"Could not generate embeddings: {exc}"
        ) from exc

    vectors = data.get("embeddings")

    if not isinstance(vectors, list):
        raise EmbeddingServiceError(
            "Invalid embedding response from Ollama."
        )

    if len(vectors) != len(normalized_texts):
        raise EmbeddingServiceError(
            "Number of embeddings does not match input texts."
        )

    results = []

    expected_dimension = None

    for vector in vectors:

        if not isinstance(vector, list) or not vector:
            raise EmbeddingServiceError(
                "Received an empty or invalid embedding."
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

        if expected_dimension is None:
            expected_dimension = len(values)

        elif len(values) != expected_dimension:
            raise EmbeddingServiceError(
                "Embedding dimensions are inconsistent."
            )

        results.append(values)

    return results

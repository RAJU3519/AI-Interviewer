

import math
import re
from collections import Counter
from pathlib import Path

from app.rag.vector_store import FAISSVectorStore
from app.rag.indexing_service import VECTOR_STORE_DIR
from app.services.embedding_service import generate_embeddings
from app.services.storage_service import (
    storage_is_configured,
    sync_object_to_path,
)


TOKEN_PATTERN = re.compile(
    r"c\+\+|stt/tts|[a-z0-9]+",
    re.IGNORECASE
)


def tokenize(text: str) -> list[str]:
    """Tokenize text while preserving technical terms."""

    tokens = TOKEN_PATTERN.findall(text.casefold())

    normalized = []

    for token in tokens:

        if token.endswith("ies") and len(token) > 4:
            token = token[:-3] + "y"

        elif token.endswith("s") and len(token) > 4:
            token = token[:-1]

        normalized.append(token)

    return normalized


def bm25_scores(
    query: str,
    documents: list[str]
) -> list[float]:
    """Calculate BM25 scores for a list of documents."""

    if not documents:
        return []

    query_tokens = tokenize(query)

    tokenized_docs = [
        tokenize(document)
        for document in documents
    ]

    document_lengths = [
        len(tokens) for tokens in tokenized_docs
    ]

    total_docs = len(documents)

    avg_length = (
        sum(document_lengths) / total_docs
        if total_docs else 0
    )

    document_frequency = Counter()

    for tokens in tokenized_docs:
        document_frequency.update(set(tokens))

    k1 = 1.5
    b = 0.75

    scores = []

    for tokens, length in zip(
        tokenized_docs,
        document_lengths
    ):

        frequencies = Counter(tokens)
        score = 0.0

        for term in query_tokens:

            tf = frequencies.get(term, 0)

            if tf == 0:
                continue

            df = document_frequency[term]

            idf = math.log(
                1 + (
                    total_docs - df + 0.5
                ) / (
                    df + 0.5
                )
            )

            denominator = (
                tf + k1 * (
                    1 - b + b * length / max(avg_length, 1)
                )
            )

            score += (
                idf * tf * (k1 + 1) / denominator
            )

        scores.append(score)

    return scores


async def retrieve_relevant_chunks(
    query: str,
    top_k: int = 5,
    document_id: str | None = None
) -> list[dict]:
    """
    Hybrid retrieval using dense FAISS search,
    BM25 lexical scoring and reciprocal rank fusion.
    """

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    index_path = Path(VECTOR_STORE_DIR) / "index.faiss"
    metadata_path = Path(VECTOR_STORE_DIR) / "metadata.json"

    if storage_is_configured():
        await sync_object_to_path(
            "vector_store/index.faiss", index_path, missing_ok=True
        )
        await sync_object_to_path(
            "vector_store/metadata.json", metadata_path, missing_ok=True
        )

    if not index_path.exists() or not metadata_path.exists():
        raise FileNotFoundError("Vector store not found.")

    store = FAISSVectorStore.load(VECTOR_STORE_DIR)

    if store.size == 0:
        return []

    embeddings = await generate_embeddings([query.strip()], task_type="RETRIEVAL_QUERY")

    query_embedding = embeddings[0]

    # Retrieve all vectors in the requested document scope.
    dense_results = store.search(
        query_embedding=query_embedding,
        top_k=store.size,
        document_id=document_id
    )

    if not dense_results:
        return []

    documents = [
        item["metadata"]["text"]
        for item in dense_results
    ]

    lexical_scores = bm25_scores(
        query=query,
        documents=documents
    )

    # Dense results already have descending similarity ranking.
    dense_ranks = {
        i: i + 1
        for i in range(len(dense_results))
    }

    lexical_order = sorted(
        range(len(dense_results)),
        key=lambda i: (
            lexical_scores[i],
            -i
        ),
        reverse=True
    )

    lexical_ranks = {
        index: rank + 1
        for rank, index in enumerate(lexical_order)
    }

    # Weighted Reciprocal Rank Fusion.
    # Dense weight = 0.4; lexical weight = 0.6.
    fused_results = []

    for i, result in enumerate(dense_results):

        dense_rank = dense_ranks[i]
        lexical_rank = lexical_ranks[i]

        hybrid_score = (
            0.4 / (60 + dense_rank)
            +
            0.6 / (60 + lexical_rank)
        )

        fused_results.append({
            **result,
            "dense_score": result["score"],
            "lexical_score": lexical_scores[i],
            "hybrid_score": hybrid_score
        })

    fused_results.sort(
        key=lambda item: item["hybrid_score"],
        reverse=True
    )

    return fused_results[:top_k]

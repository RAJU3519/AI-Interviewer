
import json
from pathlib import Path

import faiss
import numpy as np


class FAISSVectorStore:
    """
    Vector store using FAISS inner-product search.

    All vectors are normalized before insertion,
    so inner product represents cosine similarity.
    """

    def __init__(self, dimension: int = 384):
        if dimension <= 0:
            raise ValueError("Dimension must be positive.")

        self.dimension = dimension

        self.index = faiss.IndexFlatIP(dimension)

        # Metadata at position i belongs to vector at position i.
        self.metadata: list[dict] = []

    @property
    def size(self) -> int:
        return self.index.ntotal

    def add_embeddings(
        self,
        embeddings: list[list[float]],
        metadatas: list[dict]
    ) -> None:

        if not embeddings:
            raise ValueError("At least one embedding is required.")

        if len(embeddings) != len(metadatas):
            raise ValueError(
                "Number of embeddings must match number of metadata records."
            )

        if not all(isinstance(item, dict) for item in metadatas):
            raise ValueError("Every metadata record must be a dictionary.")

        vectors = np.asarray(
            embeddings,
            dtype=np.float32
        )

        if vectors.ndim != 2:
            raise ValueError("Embeddings must be a 2D array.")

        if vectors.shape[1] != self.dimension:
            raise ValueError(
                f"Expected {self.dimension} dimensions, "
                f"received {vectors.shape[1]}."
            )

        if not np.isfinite(vectors).all():
            raise ValueError("Embeddings contain invalid values.")

        vectors = np.ascontiguousarray(vectors)

        norms = np.linalg.norm(vectors, axis=1)

        if np.any(norms <= 1e-12):
            raise ValueError("Zero vectors cannot be indexed.")

        # Normalize each vector for cosine similarity.
        faiss.normalize_L2(vectors)

        self.index.add(vectors)

        self.metadata.extend(
            dict(item) for item in metadatas
        )

    def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        document_id: str | None = None
    ) -> list[dict]:

        if top_k <= 0:
            raise ValueError("top_k must be positive.")

        if self.size == 0:
            return []

        query = np.asarray(
            query_embedding,
            dtype=np.float32
        )

        if query.ndim != 1 or len(query) != self.dimension:
            raise ValueError(
                f"Query must contain exactly {self.dimension} values."
            )

        if not np.isfinite(query).all():
            raise ValueError("Query contains invalid values.")

        query = np.ascontiguousarray(query.reshape(1, -1))

        if np.linalg.norm(query) <= 1e-12:
            raise ValueError("Query vector cannot be zero.")

        faiss.normalize_L2(query)

        # When filtering by document, inspect all matches
        # before applying the metadata filter.
        fetch_k = (
            self.size
            if document_id is not None
            else min(top_k, self.size)
        )

        scores, indices = self.index.search(query, fetch_k)

        results = []

        for score, index_id in zip(scores[0], indices[0]):

            if index_id < 0:
                continue

            metadata = self.metadata[index_id]

            if (
                document_id is not None
                and metadata.get("document_id") != document_id
            ):
                continue

            results.append({
                "score": float(score),
                "metadata": dict(metadata)
            })

            if len(results) >= top_k:
                break

        return results

    def save(self, directory: str | Path) -> None:

        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)

        index_path = directory / "index.faiss"
        metadata_path = directory / "metadata.json"

        payload = {
            "dimension": self.dimension,
            "metadata": self.metadata
        }

        # Validate metadata serialization before writing.
        serialized = json.dumps(
            payload,
            ensure_ascii=False
        )

        faiss.write_index(
            self.index,
            str(index_path)
        )

        metadata_path.write_text(
            serialized,
            encoding="utf-8"
        )

    @classmethod
    def load(cls, directory: str | Path):

        directory = Path(directory)

        index_path = directory / "index.faiss"
        metadata_path = directory / "metadata.json"

        if not index_path.exists() or not metadata_path.exists():
            raise FileNotFoundError(
                "FAISS index or metadata file not found."
            )

        payload = json.loads(
            metadata_path.read_text(encoding="utf-8")
        )

        dimension = payload["dimension"]
        metadata = payload["metadata"]

        if not isinstance(metadata, list):
            raise ValueError("Invalid metadata format.")

        if not all(isinstance(item, dict) for item in metadata):
            raise ValueError("Metadata records must be dictionaries.")

        index = faiss.read_index(str(index_path))

        if index.d != dimension:
            raise ValueError("Index dimension does not match metadata.")

        if index.ntotal != len(metadata):
            raise ValueError(
                "Index size does not match metadata count."
            )

        store = cls(dimension)

        store.index = index
        store.metadata = metadata

        return store


import tempfile
import unittest

from app.rag.vector_store import FAISSVectorStore


class TestFAISSVectorStore(unittest.TestCase):

    def setUp(self):
        self.store = FAISSVectorStore(dimension=3)

        self.store.add_embeddings(
            embeddings=[
                [10, 0, 0],
                [0, 5, 0],
                [1, 1, 0]
            ],
            metadatas=[
                {"document_id": "doc-A", "chunk_id": "chunk-0"},
                {"document_id": "doc-B", "chunk_id": "chunk-1"},
                {"document_id": "doc-A", "chunk_id": "chunk-2"}
            ]
        )

    def test_similarity_ranking(self):
        results = self.store.search(
            [1, 0, 0],
            top_k=3
        )

        chunk_ids = [
            item["metadata"]["chunk_id"]
            for item in results
        ]

        self.assertEqual(
            chunk_ids,
            ["chunk-0", "chunk-2", "chunk-1"]
        )

        self.assertAlmostEqual(results[0]["score"], 1.0, places=5)

    def test_top_k_retrieval(self):
        results = self.store.search([1, 0, 0], top_k=2)

        self.assertEqual(len(results), 2)

    def test_document_filtering(self):
        results = self.store.search(
            [1, 0, 0],
            top_k=5,
            document_id="doc-A"
        )

        self.assertEqual(len(results), 2)

        for result in results:
            self.assertEqual(
                result["metadata"]["document_id"],
                "doc-A"
            )

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as temp_dir:

            self.store.save(temp_dir)

            loaded_store = FAISSVectorStore.load(temp_dir)

            self.assertEqual(
                loaded_store.size,
                self.store.size
            )

            results = loaded_store.search(
                [1, 0, 0],
                top_k=3
            )

            self.assertEqual(
                results[0]["metadata"]["chunk_id"],
                "chunk-0"
            )

    def test_empty_store(self):
        empty_store = FAISSVectorStore(dimension=3)

        self.assertEqual(
            empty_store.search([1, 0, 0]),
            []
        )

    def test_invalid_embeddings(self):
        with self.assertRaises(ValueError):
            self.store.add_embeddings(
                [[1, 2]],
                [{"document_id": "doc-C"}]
            )

        with self.assertRaises(ValueError):
            self.store.add_embeddings(
                [[0, 0, 0]],
                [{"document_id": "doc-C"}]
            )

    def test_invalid_query(self):
        with self.assertRaises(ValueError):
            self.store.search([1, 2])

        with self.assertRaises(ValueError):
            self.store.search([0, 0, 0])


if __name__ == "__main__":
    unittest.main()

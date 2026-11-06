
import unittest

from app.rag.chunking_service import chunk_text


class TestChunking(unittest.TestCase):

    def test_empty_text(self):
        self.assertEqual(chunk_text("   "), [])

    def test_single_chunk(self):
        text = "Hello AI Interviewer"
        chunks = chunk_text(text, 100, 10)

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0], text)

    def test_chunk_size_and_overlap(self):
        text = "A" * 2500

        chunks = chunk_text(
            text,
            chunk_size=1000,
            overlap=150
        )

        self.assertEqual(len(chunks), 3)

        for chunk in chunks:
            self.assertLessEqual(len(chunk), 1000)

        self.assertEqual(chunks[0][-150:], chunks[1][:150])
        self.assertEqual(chunks[1][-150:], chunks[2][:150])

        reconstructed = (
            chunks[0]
            + chunks[1][150:]
            + chunks[2][150:]
        )

        self.assertEqual(reconstructed, text)

    def test_invalid_chunk_size(self):
        with self.assertRaises(ValueError):
            chunk_text("Hello", 0, 0)

    def test_invalid_overlap(self):
        with self.assertRaises(ValueError):
            chunk_text("Hello", 100, 100)


if __name__ == "__main__":
    unittest.main()

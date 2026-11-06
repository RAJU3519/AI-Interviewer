
def chunk_text(
    text: str,
    chunk_size: int = 1000,
    overlap: int = 150
) -> list[str]:
    """
    Split document text into smaller, overlapping chunks.

    Args:
        text: Extracted document text.
        chunk_size: Maximum preferred characters per chunk.
        overlap: Number of overlapping characters.

    Returns:
        A list of text chunks.
    """

    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be non-negative and smaller than chunk size."
        )

    text = text.strip()
    chunks = []
    start = 0
    text_length = len(text)

    while start < text_length:

        end = min(start + chunk_size, text_length)

        if end < text_length:
            min_boundary = start + int(chunk_size * 0.6)

            # Prefer paragraph, line, sentence and word boundaries.
            separators = ["\n\n", "\n", ". ", "? ", "! ", " "]

            best_boundary = -1

            for separator in separators:
                position = text.rfind(
                    separator,
                    min_boundary,
                    end
                )

                if position > best_boundary:
                    best_boundary = position + len(separator)

            if best_boundary > start:
                end = best_boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= text_length:
            break

        next_start = end - overlap

        # Ensure the loop always makes forward progress.
        start = max(start + 1, next_start)

    return chunks

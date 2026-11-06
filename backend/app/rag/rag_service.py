


import json
import httpx

from app.rag.retrieval_service import retrieve_relevant_chunks


OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:3b"


async def answer_question(
    question: str,
    top_k: int = 3,
    document_id: str | None = None
) -> dict:

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be positive.")

    results = await retrieve_relevant_chunks(
        query=question,
        top_k=top_k,
        document_id=document_id
    )

    if not results:
        return {
            "question": question,
            "answer": (
                "I could not find relevant information "
                "in the indexed documents."
            ),
            "model": MODEL_NAME,
            "sources": [],
            "citation_validation": {
                "valid": False,
                "reason": "No relevant sources retrieved."
            }
        }

    context_parts = []
    sources = []
    source_labels = set()

    for i, result in enumerate(results, start=1):

        label = f"S{i}"
        metadata = result["metadata"]

        source_labels.add(label)

        context_parts.append(
            f"""
[{label}]
Content:
{metadata['text']}
"""
        )

        sources.append({
            "source_label": label,
            "document_id": metadata["document_id"],
            "chunk_id": metadata["chunk_id"],
            "similarity_score": result["score"],
            "text": metadata["text"]
        })

    context = "\n".join(context_parts)

    system_prompt = """
You are a precise document question-answering system.

Your responsibility is to extract accurate information
from the supplied document context.

STRICT RULES:

1. Use ONLY supplied document context.
2. Never invent or assume information.
3. Read all relevant passages before answering.
4. Identify the exact category requested.
5. Do not mix programming languages, frameworks,
   databases, AI technologies or project names.

LIST EXTRACTION RULES:

6. When asked to list all items in a category,
   locate the corresponding field or section.
7. Include EVERY matching item explicitly present.
8. Preserve technical names exactly as written.
9. Never omit short acronyms or single-letter names.
10. Do not summarize lists when complete extraction
    is requested.
11. Do not add unrelated items.

ANSWER RULES:

12. Answer clearly and concisely.
13. If information is unavailable, say so.
14. Cite supporting information using only supplied
    source labels such as S1, S2 and S3.
15. Never invent source identifiers.

OUTPUT FORMAT:

Return ONLY valid JSON with exactly these keys:

{
    "answer": "Your complete answer",
    "citations": ["S1"]
}

The answer may be either a string or a list of strings.

Do not include Markdown code fences.
"""

    user_prompt = f"""
DOCUMENT CONTEXT:

{context}

USER QUESTION:

{question}

Read the relevant source section carefully.

For complete-list questions, include every matching
item from the relevant field.

Return only the required JSON object.
"""

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0.1,
            "seed": 42
        }
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:

            response = await client.post(
                OLLAMA_CHAT_URL,
                json=payload
            )

            response.raise_for_status()
            data = response.json()

    except httpx.HTTPError as exc:
        raise RuntimeError(
            f"Qwen response generation failed: {exc}"
        ) from exc

    message = data.get("message")

    if not isinstance(message, dict):
        raise RuntimeError(
            f"Invalid Ollama response structure: {data!r}"
        )

    raw_answer = message.get("content")

    if not isinstance(raw_answer, str) or not raw_answer.strip():
        raise RuntimeError(
            f"Qwen returned empty content: {data!r}"
        )

    try:
        parsed = json.loads(raw_answer)

    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"Qwen returned invalid JSON: {raw_answer[:1000]!r}"
        ) from exc

    if not isinstance(parsed, dict):
        raise RuntimeError(
            f"Invalid JSON response: {parsed!r}"
        )

    raw_answer_field = parsed.get("answer")
    cited_labels = parsed.get("citations")

    # Normalize the answer into a string.
    if isinstance(raw_answer_field, str):

        answer = raw_answer_field.strip()

    elif isinstance(raw_answer_field, list):

        if not all(
            isinstance(item, str) for item in raw_answer_field
        ):
            raise RuntimeError(
                f"Answer list contains non-string items: {parsed!r}"
            )

        answer = "\n".join(
            f"- {item.strip()}"
            for item in raw_answer_field
            if item.strip()
        )

    else:
        raise RuntimeError(
            f"Unsupported answer format: {parsed!r}"
        )

    if not answer:
        raise RuntimeError(
            f"Qwen returned an empty answer: {parsed!r}"
        )

    if not isinstance(cited_labels, list):
        raise RuntimeError(
            f"Qwen returned invalid citations: {parsed!r}"
        )

    if not all(
        isinstance(label, str) for label in cited_labels
    ):
        raise RuntimeError(
            f"Citation labels must be strings: {parsed!r}"
        )

    cited_labels = list(dict.fromkeys(cited_labels))

    unknown_labels = [
        label for label in cited_labels
        if label not in source_labels
    ]

    citation_validation = {
        "valid": (
            len(cited_labels) > 0
            and len(unknown_labels) == 0
        ),
        "cited_labels": [
            label for label in cited_labels
            if label in source_labels
        ],
        "unknown_labels": unknown_labels
    }

    return {
        "question": question,
        "answer": answer,
        "model": MODEL_NAME,
        "sources": sources,
        "citation_validation": citation_validation
    }

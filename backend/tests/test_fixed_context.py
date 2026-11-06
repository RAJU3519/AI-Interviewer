
import asyncio
import json
import re
import httpx

from app.rag.vector_store import FAISSVectorStore
from app.rag.indexing_service import VECTOR_STORE_DIR


DOCUMENT_ID = "a7adc89e-97ce-470a-a060-0318e3e0bcdf"

QUESTIONS = [
    "Which programming languages does the candidate know?",

    "List all programming languages explicitly mentioned "
    "in the Languages section. Do not include frameworks or databases.",

    "Extract the complete Languages field from the resume. "
    "Preserve every item exactly as written. Do not summarize."
]

EXPECTED = ["Python", "C++", "C", "JavaScript", "SQL"]

OLLAMA_URL = "http://localhost:11434/api/chat"


def contains_term(answer, term):

    if term == "C":
        return bool(re.search(
            r"(?<![A-Za-z0-9_+#])C(?![A-Za-z0-9_+#])",
            answer,
            re.IGNORECASE
        ))

    return term.casefold() in answer.casefold()


async def generate_answer(question, fixed_context):

    payload = {
        "model": "qwen2.5:3b",
        "messages": [
            {
                "role": "system",
                "content": """
You are a precise document extraction assistant.

Use only the supplied document context.
Extract every requested item.
Never omit acronyms or single-letter names.
Do not introduce unrelated information.

Return valid JSON with exactly these keys:
{
    "answer": "Complete answer",
    "citations": ["S1"]
}
"""
            },
            {
                "role": "user",
                "content": f"""
DOCUMENT CONTEXT:

{fixed_context}

QUESTION:

{question}

Extract the requested information completely.
"""
            }
        ],
        "format": "json",
        "stream": False,
        "options": {
            "temperature": 0.1
        }
    }

    async with httpx.AsyncClient(timeout=120.0) as client:

        response = await client.post(
            OLLAMA_URL,
            json=payload
        )

        response.raise_for_status()

        data = response.json()

    parsed = json.loads(
        data["message"]["content"]
    )

    return parsed["answer"]


async def main():

    store = FAISSVectorStore.load(VECTOR_STORE_DIR)

    matching_chunks = [
        item for item in store.metadata
        if item.get("document_id") == DOCUMENT_ID
        and "Languages:" in item.get("text", "")
        and "SQL" in item.get("text", "")
    ]

    if not matching_chunks:
        raise RuntimeError(
            "Could not find the complete Languages chunk."
        )

    chunk = matching_chunks[0]

    fixed_context = (
        f"[S1]\nContent:\n{chunk['text']}"
    )

    print("FIXED CHUNK:", chunk["chunk_id"])
    print("CONTEXT CONTAINS SQL:", "SQL" in fixed_context)

    for i, question in enumerate(QUESTIONS, start=1):

        answer = await generate_answer(
            question,
            fixed_context
        )

        found = [
            term for term in EXPECTED
            if contains_term(answer, term)
        ]

        missing = [
            term for term in EXPECTED
            if term not in found
        ]

        print("\n" + "=" * 55)
        print("EXPERIMENT:", i)
        print("QUESTION:", question)
        print("ANSWER:", answer)
        print("FOUND:", found)
        print("MISSING:", missing)
        print(f"COVERAGE: {len(found)}/5")


if __name__ == "__main__":
    asyncio.run(main())

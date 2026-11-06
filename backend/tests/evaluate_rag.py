
import asyncio

from app.rag.rag_service import answer_question


DOCUMENT_ID = "a7adc89e-97ce-470a-a060-0318e3e0bcdf"


TEST_CASES = [
    {
        "name": "Programming languages",
        "question": (
            "List all programming languages explicitly "
            "mentioned in the Languages section. "
            "Do not include frameworks or databases."
        ),
        "expected": [
            "Python",
            "C++",
            "C",
            "JavaScript",
            "SQL"
        ]
    },
    {
        "name": "AI and GenAI skills",
        "question": (
            "List all technologies explicitly mentioned "
            "under AI / GenAI in the Skills section."
        ),
        "expected": [
            "RAG",
            "LangGraph",
            "LLM APIs",
            "Vector Retrieval",
            "Structured LLM Outputs",
            "STT/TTS Pipelines"
        ]
    }
]


def contains_term(answer: str, term: str) -> bool:

    if term == "C":
        import re

        return bool(
            re.search(
                r"(?<![A-Za-z0-9_+#])C(?![A-Za-z0-9_+#])",
                answer,
                re.IGNORECASE
            )
        )

    return term.casefold() in answer.casefold()


async def main():

    total_expected = 0
    total_found = 0

    for case in TEST_CASES:

        print("\n" + "=" * 55)
        print("TEST:", case["name"])
        print("=" * 55)

        result = await answer_question(
            question=case["question"],
            top_k=3,
            document_id=DOCUMENT_ID
        )

        answer = result["answer"]

        print("\nANSWER:\n")
        print(answer)

        found = [
            term for term in case["expected"]
            if contains_term(answer, term)
        ]

        missing = [
            term for term in case["expected"]
            if term not in found
        ]

        total_expected += len(case["expected"])
        total_found += len(found)

        print("\nEXPECTED TERMS:", case["expected"])
        print("FOUND:", found)
        print("MISSING:", missing)

        citation_status = result["citation_validation"]

        print("\nCITATIONS VALID:", citation_status["valid"])

        print(
            "CITATION LABELS:",
            citation_status["cited_labels"]
        )

        coverage = len(found) / len(case["expected"]) * 100

        print(f"\nTERM COVERAGE: {coverage:.2f}%")

    overall = total_found / total_expected * 100

    print("\n" + "=" * 55)
    print(f"OVERALL TERM COVERAGE: {overall:.2f}%")
    print(f"TERMS FOUND: {total_found}/{total_expected}")
    print("=" * 55)


if __name__ == "__main__":
    asyncio.run(main())

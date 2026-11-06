
import asyncio
import re

from app.rag.rag_service import answer_question


DOCUMENT_ID = "a7adc89e-97ce-470a-a060-0318e3e0bcdf"

EXPECTED = [
    "Python",
    "C++",
    "C",
    "JavaScript",
    "SQL"
]

QUESTIONS = [
    "Which programming languages does the candidate know?",

    "List all programming languages explicitly mentioned "
    "in the Languages section. Do not include frameworks or databases.",

    "Extract the complete Languages field from the resume. "
    "Preserve every item exactly as written. Do not summarize."
]


def contains_term(answer, term):

    if term == "C":
        return bool(re.search(
            r"(?<![A-Za-z0-9_+#])C(?![A-Za-z0-9_+#])",
            answer,
            re.IGNORECASE
        ))

    return term.casefold() in answer.casefold()


async def main():

    for number, question in enumerate(QUESTIONS, start=1):

        result = await answer_question(
            question=question,
            top_k=3,
            document_id=DOCUMENT_ID
        )

        answer = result["answer"]

        found = [
            term for term in EXPECTED
            if contains_term(answer, term)
        ]

        missing = [
            term for term in EXPECTED
            if term not in found
        ]

        print("\n" + "=" * 65)
        print(f"EXPERIMENT {number}")
        print("=" * 65)

        print("\nQUESTION:", question)
        print("\nANSWER:", answer)

        print("\nRETRIEVED SOURCES:")

        for source in result["sources"]:
            print(
                source["source_label"],
                "| Chunk:",
                source["chunk_id"],
                "| Score:",
                round(source["similarity_score"], 4)
            )

        print("\nFOUND:", found)
        print("MISSING:", missing)

        print(
            "COVERAGE:",
            f"{len(found)}/{len(EXPECTED)}"
        )

        print(
            "CITATIONS VALID:",
            result["citation_validation"]["valid"]
        )


if __name__ == "__main__":
    asyncio.run(main())


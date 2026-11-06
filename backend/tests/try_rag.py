
import asyncio

from app.rag.rag_service import answer_question


async def main():

    question = (
        "Which programming languages and AI technologies "
        "does the candidate know?"
    )

    result = await answer_question(
        question=question,
        top_k=3,
        document_id="a7adc89e-97ce-470a-a060-0318e3e0bcdf"
    )

    print("\nQUESTION:")
    print(result["question"])

    print("\nAI ANSWER:")
    print(result["answer"])

    print("\nCITATION VALIDATION:")
    print(result["citation_validation"])

    print("\nSOURCE MAPPING:")

    for source in result["sources"]:
        print(
            source["source_label"],
            "=>",
            source["chunk_id"],
            "Score:",
            round(source["similarity_score"], 4)
        )


if __name__ == "__main__":
    asyncio.run(main())


import asyncio

from app.rag.retrieval_service import retrieve_relevant_chunks


DOCUMENT_ID = "a7adc89e-97ce-470a-a060-0318e3e0bcdf"


async def main():

    question = "Which AI and GenAI technologies does the candidate know?"

    results = await retrieve_relevant_chunks(
        query=question,
        top_k=3,
        document_id=DOCUMENT_ID
    )

    print("\nQUESTION:", question)
    print("\nRETRIEVED RESULTS:", len(results))

    for i, result in enumerate(results, start=1):

        metadata = result["metadata"]

        print(f"\n--- Result {i} ---")
        print("Similarity score:", round(result["score"], 4))
        print("Chunk ID:", metadata["chunk_id"])
        print("Text:", metadata["text"][:500])


if __name__ == "__main__":
    asyncio.run(main())

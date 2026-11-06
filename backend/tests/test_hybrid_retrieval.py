
import asyncio

from app.rag.retrieval_service import retrieve_relevant_chunks


DOCUMENT_IDS = [
    "a7adc89e-97ce-470a-a060-0318e3e0bcdf",
    "9ed737d1-76ca-4dfd-af6f-abd08fc48d90"
]

QUERIES = [
    "Which programming languages does the candidate know?",
    "Extract the complete Languages field from the resume. Preserve every item exactly as written."
]


async def main():

    for document_id in DOCUMENT_IDS:

        print("\n" + "=" * 65)
        print("DOCUMENT:", document_id)
        print("=" * 65)

        for query in QUERIES:

            print("\nQUERY:", query)

            results = await retrieve_relevant_chunks(
                query=query,
                top_k=4,
                document_id=document_id
            )

            for rank, result in enumerate(results, start=1):

                metadata = result["metadata"]

                print(f"\nRank: {rank}")
                print("Chunk:", metadata["chunk_id"])
                print("Dense score:", round(result["dense_score"], 4))
                print("BM25 score:", round(result["lexical_score"], 4))
                print("Hybrid score:", round(result["hybrid_score"], 6))
                print("Contains SQL:", "SQL" in metadata["text"])
                print("Text preview:", metadata["text"][:200])


if __name__ == "__main__":
    asyncio.run(main())

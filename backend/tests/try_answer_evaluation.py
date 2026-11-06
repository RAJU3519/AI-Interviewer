
import asyncio

from app.services.evaluation_service import evaluate_answer


async def main():

    question = (
        "Explain Retrieval Augmented Generation (RAG). "
        "How does it work?"
    )

    candidate_answer = """
    RAG combines information retrieval with a language model.

    First, documents are divided into smaller chunks.
    We generate embeddings for each chunk and store them
    in a vector database.

    When a user asks a question, we generate its embedding
    and retrieve the most relevant chunks using similarity search.

    These retrieved chunks are passed as context to the LLM,
    which generates an answer based on that information.
    """

    expected_points = [
        "Documents are divided into chunks.",
        "Embeddings represent document chunks numerically.",
        "Relevant chunks are retrieved using similarity search.",
        "Retrieved context is supplied to an LLM.",
        "The LLM generates a context-grounded answer."
    ]

    result = await evaluate_answer(
        question=question,
        candidate_answer=candidate_answer,
        target_role="AI Developer",
        expected_points=expected_points
    )

    print("\nINTERVIEW QUESTION:")
    print(result["question"])

    print("\nCANDIDATE ANSWER:")
    print(result["candidate_answer"])

    print("\nSCORE BREAKDOWN:")

    for criterion, score in result["scores"].items():
        print(f"{criterion}: {score}")

    print(
        f"\nTOTAL SCORE: "
        f"{result['total_score']}/{result['maximum_score']}"
    )

    print("RATING:", result["rating"])

    print("\nSTRENGTHS:")

    for item in result["strengths"]:
        print("-", item)

    print("\nAREAS TO IMPROVE:")

    for item in result["improvements"]:
        print("-", item)

    print("\nOVERALL FEEDBACK:")
    print(result["feedback"])

    print("\nSUGGESTED ANSWER:")
    print(result["suggested_answer"])


if __name__ == "__main__":
    asyncio.run(main())



import asyncio

from app.services.interview_service import generate_interview_questions


async def main():

    result = await generate_interview_questions(
        document_id="9ed737d1-76ca-4dfd-af6f-abd08fc48d90",
        target_role="AI Developer",
        difficulty="mixed",
        number_of_questions=5
    )

    print("\nTARGET ROLE:", result["target_role"])
    print("MODEL:", result["model"])
    print("GENERATED:", result["generated_questions"])
    print("REJECTED:", result["rejected_questions"])

    for i, item in enumerate(result["questions"], start=1):

        print(f"\n{'=' * 55}")
        print(f"QUESTION {i}")
        print("=" * 55)

        print("Question:", item["question"])
        print("Category:", item["category"])
        print("Difficulty:", item["difficulty"])
        print("Project:", item["project"])
        print("Evidence:", item["evidence_quote"])


if __name__ == "__main__":
    asyncio.run(main())

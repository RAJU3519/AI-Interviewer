
import json
import math

import httpx


OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:3b"


async def evaluate_answer(
    question: str,
    candidate_answer: str,
    target_role: str = "General",
    reference_answer: str | None = None,
    expected_points: list[str] | None = None
) -> dict:
    """
    Evaluate a candidate's interview answer using Qwen.

    Scoring rubric:
    Technical correctness: 0-4
    Completeness:           0-3
    Clarity:                0-2
    Relevance:              0-1

    Total: 0-10
    """

    if not question or not question.strip():
        raise ValueError("Interview question is required.")

    if not candidate_answer or not candidate_answer.strip():
        raise ValueError("Candidate answer cannot be empty.")

    if not target_role or not target_role.strip():
        raise ValueError("Target role is required.")

    if expected_points is not None:
        if not isinstance(expected_points, list):
            raise ValueError("Expected points must be a list.")

        if not all(
            isinstance(point, str) and point.strip()
            for point in expected_points
        ):
            raise ValueError("Expected points must contain non-empty strings.")

    reference_context = (
        reference_answer.strip()
        if reference_answer and reference_answer.strip()
        else "No reference answer provided. Evaluate using the question and technical knowledge."
    )

    expected_context = (
        "\n".join(f"- {point}" for point in expected_points)
        if expected_points
        else "No predefined expected points provided."
    )

    system_prompt = """
You are an experienced technical interviewer.

Evaluate the candidate's answer fairly and objectively.

SCORING RUBRIC:

1. Technical correctness: 0 to 4
   - Correctness of concepts and technical explanations.
   - Deduct for factual errors.

2. Completeness: 0 to 3
   - Whether important aspects of the question are addressed.
   - Consider the expected points when provided.

3. Clarity: 0 to 2
   - Logical organization and clarity of explanation.

4. Relevance: 0 to 1
   - Whether the answer actually addresses the question.

IMPORTANT RULES:

1. Evaluate what the candidate actually said.
2. Do not assume knowledge that was not demonstrated.
3. Do not reward unnecessary length.
4. Do not penalize concise answers if they are complete.
5. Distinguish factual mistakes from missing details.
6. Explain important weaknesses constructively.
7. Do not invent accomplishments or practical experience.
8. The reference answer is guidance, not mandatory wording.
9. Accept technically correct alternative explanations.
10. Be consistent with the scoring rubric.

OUTPUT FORMAT:

Return ONLY valid JSON with exactly these keys:

{
    "scores": {
        "technical_correctness": 0,
        "completeness": 0,
        "clarity": 0,
        "relevance": 0
    },
    "strengths": [
        "Strength of the candidate's answer"
    ],
    "improvements": [
        "Specific area that needs improvement"
    ],
    "feedback": "Overall evaluation of the answer.",
    "suggested_answer": "An example of a stronger answer."
}

Scores must be numerical.
Do not calculate or return an overall score.
The application will calculate the total.
Do not include Markdown code fences.
"""

    user_prompt = f"""
TARGET JOB ROLE:

{target_role}

INTERVIEW QUESTION:

{question}

CANDIDATE'S ANSWER:

{candidate_answer}

REFERENCE ANSWER:

{reference_context}

EXPECTED CONCEPTS:

{expected_context}

Evaluate the candidate's answer using the specified rubric.

Return only the required JSON.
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
        async with httpx.AsyncClient(timeout=180.0) as client:

            response = await client.post(
                OLLAMA_CHAT_URL,
                json=payload
            )

            response.raise_for_status()
            data = response.json()

    except httpx.HTTPError as exc:
        raise RuntimeError(
            f"Answer evaluation failed: {exc}"
        ) from exc

    message = data.get("message")

    if not isinstance(message, dict):
        raise RuntimeError("Invalid Ollama response.")

    raw_content = message.get("content")

    if not isinstance(raw_content, str) or not raw_content.strip():
        raise RuntimeError("Qwen returned an empty response.")

    try:
        result = json.loads(raw_content)

    except json.JSONDecodeError as exc:
        raise RuntimeError(
            "Qwen returned invalid JSON."
        ) from exc

    if not isinstance(result, dict):
        raise RuntimeError("Invalid evaluation response structure.")

    scores = result.get("scores")

    if not isinstance(scores, dict):
        raise RuntimeError("Invalid scoring structure.")

    limits = {
        "technical_correctness": 4,
        "completeness": 3,
        "clarity": 2,
        "relevance": 1
    }

    validated_scores = {}

    for criterion, maximum in limits.items():

        value = scores.get(criterion)

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
            or not 0 <= value <= maximum
        ):
            raise RuntimeError(
                f"Invalid score for {criterion}."
            )

        validated_scores[criterion] = round(float(value), 2)

    strengths = result.get("strengths")
    improvements = result.get("improvements")
    feedback = result.get("feedback")
    suggested_answer = result.get("suggested_answer")

    if not isinstance(strengths, list):
        raise RuntimeError("Invalid strengths format.")

    if not isinstance(improvements, list):
        raise RuntimeError("Invalid improvements format.")

    if not all(isinstance(item, str) for item in strengths):
        raise RuntimeError("Strengths must contain strings.")

    if not all(isinstance(item, str) for item in improvements):
        raise RuntimeError("Improvements must contain strings.")

    if not isinstance(feedback, str) or not feedback.strip():
        raise RuntimeError("Invalid feedback.")

    if not isinstance(suggested_answer, str) or not suggested_answer.strip():
        raise RuntimeError("Invalid suggested answer.")

    total_score = round(sum(validated_scores.values()), 2)

    if total_score >= 8:
        rating = "Excellent"
    elif total_score >= 6:
        rating = "Good"
    elif total_score >= 4:
        rating = "Needs Improvement"
    else:
        rating = "Weak"

    return {
        "question": question,
        "target_role": target_role,
        "candidate_answer": candidate_answer,
        "model": MODEL_NAME,
        "scores": validated_scores,
        "total_score": total_score,
        "maximum_score": 10,
        "rating": rating,
        "strengths": strengths,
        "improvements": improvements,
        "feedback": feedback.strip(),
        "suggested_answer": suggested_answer.strip()
    }

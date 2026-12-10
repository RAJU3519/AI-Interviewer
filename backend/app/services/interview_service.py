
import json
import re
import unicodedata
from pathlib import Path
from uuid import UUID

import httpx

from app.services.llm_service import call_gemini_chat, GEMINI_MODEL
from app.services.storage_service import (
    data_directory,
    download_object,
    storage_is_configured,
)


MODEL_NAME = GEMINI_MODEL

DOCUMENTS_DIR = data_directory() / "documents"

TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:[+#]+)?", re.IGNORECASE)


def tokenize_evidence(text: str) -> list[str]:
    """
    Normalize text for evidence comparison.

    Ignores capitalization, punctuation, line breaks,
    and formatting differences while preserving word order.
    """
    normalized = unicodedata.normalize("NFKC", text)
    return TOKEN_PATTERN.findall(normalized.casefold())


def evidence_matches(resume_text: str, evidence_quote: str) -> bool:
    """
    Check whether the evidence quote exists as a continuous
    sequence of words in the resume.

    Punctuation and whitespace differences are allowed.
    Paraphrasing and reordered words are not allowed.
    """
    resume_tokens = tokenize_evidence(resume_text)
    evidence_tokens = tokenize_evidence(evidence_quote)

    if len(evidence_tokens) < 4:
        return False

    quote_length = len(evidence_tokens)

    for start in range(len(resume_tokens) - quote_length + 1):
        if resume_tokens[start:start + quote_length] == evidence_tokens:
            return True

    return False


async def generate_interview_questions(
    document_id: str,
    target_role: str,
    difficulty: str = "mixed",
    number_of_questions: int = 5,
    job_description: str | None = None
) -> dict:

    # Validate document ID.
    try:
        document_id = str(UUID(document_id))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid document ID.") from exc

    if not target_role or not target_role.strip():
        raise ValueError("Target role is required.")

    if difficulty not in [
        "beginner",
        "intermediate",
        "advanced",
        "mixed"
    ]:
        raise ValueError("Invalid difficulty level.")

    if not 1 <= number_of_questions <= 10:
        raise ValueError(
            "Number of questions must be between 1 and 10."
        )

    # Read resume.
    if storage_is_configured():
        resume_bytes = await download_object(
            f"documents/{document_id}.txt",
            missing_ok=True,
        )
        if resume_bytes is None:
            raise FileNotFoundError("Resume document not found.")
        resume_text = resume_bytes.decode("utf-8").strip()
    else:
        document_path = DOCUMENTS_DIR / f"{document_id}.txt"
        if not document_path.exists():
            raise FileNotFoundError("Resume document not found.")
        resume_text = document_path.read_text(encoding="utf-8").strip()

    if not resume_text:
        raise ValueError("Resume contains no readable text.")

    job_description = (
        job_description.strip()
        if job_description
        else "No job description provided."
    )

    system_prompt = """
You are an experienced technical interviewer.

Generate personalized interview questions using
the candidate's actual resume and target job role.

GROUNDING RULES:

1. Every question must be supported by the resume.
2. Do not invent experience or achievements.
3. Never transfer a technology from one project
   or internship to another.
4. Respect actual project and internship headings.
5. Do not assume undocumented challenges.
6. Ask questions that test genuine understanding.
7. Avoid repetitive questions.
8. Never fabricate supporting evidence.

EVIDENCE RULES:

9. Every question must include a supporting quotation
   copied from the resume.
10. The quotation must contain consecutive words
    appearing in the original resume, in the same order.
11. Do not paraphrase, summarize, or rewrite the quotation.
12. Preserve the actual project or internship context.
13. Prefer evidence quotations containing 8-30 words.
14. Do not include quotation marks around the evidence text.

QUESTION QUALITY:

15. Include relevant technical fundamentals
    and project deep dives.
16. Match the requested difficulty.
17. Use clear interview language.
18. Avoid asking multiple questions that test
    exactly the same concept.

OUTPUT:

Return ONLY valid JSON:

{
    "questions": [
        {
            "question": "Interview question",
            "category": "Project Deep Dive",
            "difficulty": "Intermediate",
            "project": "AI Interviewer",
            "evidence_quote": "Text copied from the resume"
        }
    ]
}

Generate the requested number of questions.
"""

    user_prompt = f"""
TARGET JOB ROLE:

{target_role}

DIFFICULTY:

{difficulty}

NUMBER OF QUESTIONS:

{number_of_questions}

JOB DESCRIPTION:

{job_description}

CANDIDATE RESUME:

{resume_text}

Generate relevant interview questions.

For every question:
- Identify the actual project or internship.
- Select a supporting passage from the resume.
- Copy consecutive words from that passage into evidence_quote.
- Preserve the original wording and word order.
- Do not associate a technology with the wrong project.
- Do not invent challenges, metrics, or achievements.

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

    # Call Ollama.
    try:
        data = await call_gemini_chat(payload, timeout=180.0)
    except httpx.HTTPError as exc:
        raise RuntimeError(
            f"Interview generation failed: {exc}"
        ) from exc

    raw_content = data.get(
        "message", {}
    ).get("content", "")

    # Parse model response.
    try:
        parsed = json.loads(raw_content)

    except (json.JSONDecodeError, TypeError) as exc:
        raise RuntimeError(
            "Qwen returned invalid JSON."
        ) from exc

    if not isinstance(parsed, dict):
        raise RuntimeError("Invalid response structure.")

    questions = parsed.get("questions")

    if not isinstance(questions, list):
        raise RuntimeError("Invalid questions format.")

    # Validate generated questions.
    validated_questions = []
    rejection_reasons = []
    seen_questions = set()

    for index, item in enumerate(questions, start=1):

        def reject(reason: str):
            rejection_reasons.append({
                "question_number": index,
                "reason": reason
            })

        if not isinstance(item, dict):
            reject("Response item is not a JSON object.")
            continue

        question = item.get("question")
        evidence = item.get("evidence_quote")
        project = item.get("project")

        if not isinstance(question, str) or not question.strip():
            reject("Missing or invalid question.")
            continue

        if not isinstance(evidence, str) or not evidence.strip():
            reject("Missing or empty evidence quotation.")
            continue

        if not isinstance(project, str) or not project.strip():
            reject("Missing or invalid project name.")
            continue

        # Check supporting evidence against the resume.
        if not evidence_matches(resume_text, evidence):
            reject(
                "Evidence quotation could not be found as a "
                "continuous sequence of words in the resume."
            )
            continue

        # Prevent duplicate questions.
        normalized_question = " ".join(
            tokenize_evidence(question)
        )

        if normalized_question in seen_questions:
            reject("Duplicate interview question.")
            continue

        seen_questions.add(normalized_question)

        validated_questions.append({
            "question": question.strip(),
            "category": item.get("category", "General"),
            "difficulty": item.get("difficulty", difficulty),
            "project": project.strip(),
            "evidence_quote": evidence.strip()
        })

        if len(validated_questions) >= number_of_questions:
            break

    return {
        "document_id": document_id,
        "target_role": target_role,
        "model": MODEL_NAME,
        "requested_questions": number_of_questions,
        "generated_questions": len(validated_questions),
        "rejected_questions": len(rejection_reasons),
        "rejection_reasons": rejection_reasons,
        "questions": validated_questions
    }

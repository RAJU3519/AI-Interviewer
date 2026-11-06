
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.interview_service import generate_interview_questions
from app.services.evaluation_service import evaluate_answer


router = APIRouter(
    prefix="/interviews",
    tags=["Interviews"]
)


class GenerateInterviewRequest(BaseModel):

    document_id: str = Field(min_length=1)

    target_role: str = Field(
        min_length=1,
        max_length=200
    )

    difficulty: Literal[
        "beginner",
        "intermediate",
        "advanced",
        "mixed"
    ] = "mixed"

    number_of_questions: int = Field(
        default=5,
        ge=1,
        le=10
    )

    job_description: str | None = Field(
        default=None,
        max_length=12000
    )


class EvaluateAnswerRequest(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=3000
    )

    candidate_answer: str = Field(
        min_length=1,
        max_length=10000
    )

    target_role: str = Field(
        default="General",
        max_length=200
    )

    reference_answer: str | None = Field(
        default=None,
        max_length=10000
    )

    expected_points: list[str] | None = None


@router.post("/generate")
async def generate_interview(request: GenerateInterviewRequest):

    try:
        result = await generate_interview_questions(
            document_id=request.document_id,
            target_role=request.target_role,
            difficulty=request.difficulty,
            number_of_questions=request.number_of_questions,
            job_description=request.job_description
        )

        return result

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Resume document not found."
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except RuntimeError:
        raise HTTPException(
            status_code=502,
            detail="Interview question generation failed."
        )


@router.post("/evaluate")
async def evaluate_interview_answer(
    request: EvaluateAnswerRequest
):

    try:
        result = await evaluate_answer(
            question=request.question,
            candidate_answer=request.candidate_answer,
            target_role=request.target_role,
            reference_answer=request.reference_answer,
            expected_points=request.expected_points
        )

        return result

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except RuntimeError:
        raise HTTPException(
            status_code=502,
            detail="Interview answer evaluation failed."
        )

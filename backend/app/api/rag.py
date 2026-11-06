
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.rag.rag_service import answer_question


router = APIRouter(
    prefix="/rag",
    tags=["RAG"]
)


class RAGRequest(BaseModel):

    question: str = Field(
        min_length=1,
        max_length=2000
    )

    document_id: str | None = None

    top_k: int = Field(
        default=3,
        ge=1,
        le=10
    )


@router.post("/answer")
async def rag_answer(request: RAGRequest):

    try:
        result = await answer_question(
            question=request.question,
            top_k=request.top_k,
            document_id=request.document_id
        )

        return result

    except FileNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Indexed document not found."
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except RuntimeError:
        raise HTTPException(
            status_code=502,
            detail="RAG answer generation failed."
        )

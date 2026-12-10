from app.api.interviews import router as interviews_router
from app.api.rag import router as rag_router
from app.api.documents import router as documents_router
import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from app.services.llm_service import call_gemini_chat, GEMINI_MODEL
from pydantic import BaseModel, Field
from app.api.interviews import router as interviews_router
import httpx

app = FastAPI(

    title="AI Interviewer API",
    description="An AI-powered interview platform using RAG and LLMs",
    version="0.1.0"
)
app.include_router(interviews_router)

app.include_router(rag_router)
app.include_router(documents_router)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("FRONTEND_URL", "http://localhost:5173").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
MODEL_NAME = GEMINI_MODEL


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@app.get("/")
async def root():
    return {
        "message": "AI Interviewer API is running!"
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "application": "AI Interviewer"
    }


@app.post("/chat")
async def chat(request: ChatRequest):

    payload = {
        "model": MODEL_NAME,
        "messages": [
            {
                "role": "user",
                "content": request.question
            }
        ],
        "stream": False,
        "options": {
            "temperature": 0.3
        }
    }

    try:
        data = await call_gemini_chat(payload, timeout=120.0)

            answer = data.get("message", {}).get("content")

            if not answer:
                raise HTTPException(
                    status_code=502,
                    detail="Gemini returned an empty response"
                )

            return {
                "model": MODEL_NAME,
                "answer": answer
            }

    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="Cannot connect to the Gemini API. Check backend network access and API configuration."
        )

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="The model took too long to respond."
        )

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Gemini returned HTTP {exc.response.status_code}"
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))


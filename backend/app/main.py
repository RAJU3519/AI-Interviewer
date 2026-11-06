from app.api.interviews import router as interviews_router
from app.api.rag import router as rag_router
from app.api.documents import router as documents_router
from fastapi import FastAPI, HTTPException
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
OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "qwen2.5:3b"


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
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                OLLAMA_URL,
                json=payload
            )

            response.raise_for_status()
            data = response.json()

            answer = data.get("message", {}).get("content")

            if not answer:
                raise HTTPException(
                    status_code=502,
                    detail="Ollama returned an empty response"
                )

            return {
                "model": MODEL_NAME,
                "answer": answer
            }

    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="Cannot connect to Ollama. Check whether Ollama is running."
        )

    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="The model took too long to respond."
        )

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Ollama returned HTTP {exc.response.status_code}"
        )


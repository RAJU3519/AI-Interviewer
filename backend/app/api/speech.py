import base64
import io
import os
import wave

import httpx
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field


router = APIRouter(prefix="/speech", tags=["Voice assistance"])

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
STT_MODEL = "gemini-3.5-flash-lite"
TTS_MODEL = "gemini-3.8-flash-lite-tts"
MAX_AUDIO_BYTES = 10 * 1024 * 1024

ALLOWED_AUDIO_TYPES = {
    "audio/webm", "audio/ogg", "audio/mp4", "audio/m4a",
    "audio/aac", "audio/mpeg", "audio/mp3", "audio/wav",
    "audio/x-wav", "audio/opus", "audio/flac",
}


class SpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=3000)


def _gemini_api_key() -> str:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise HTTPException(
            status_code=503,
            detail="Voice services are not configured. GEMINI_API_KEY is missing.",
        )
    return key


def _audio_to_wav(pcm_data: bytes, sample_rate: int = 24000) -> bytes:
    """Wrap Gemini's 24 kHz, mono, 16-bit PCM output in a WAV header."""
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm_data)
    return buffer.getvalue()


@router.post("/transcribe")
async def transcribe_audio(audio: UploadFile = File(...)):
    """Transcribe a recorded interview answer with Gemini server-side."""
    mime_type = (audio.content_type or "").lower().split(";", 1)[0].strip()
    if mime_type not in ALLOWED_AUDIO_TYPES:
        raise HTTPException(
            status_code=415,
            detail="Unsupported audio format. Use WebM, OGG, MP4, MP3, WAV or AAC.",
        )

    content = await audio.read(MAX_AUDIO_BYTES + 1)
    await audio.close()
    if not content:
        raise HTTPException(status_code=400, detail="The audio recording is empty.")
    if len(content) > MAX_AUDIO_BYTES:
        raise HTTPException(
            status_code=413,
            detail="Audio recording exceeds the 10 MB limit. Record a shorter answer.",
        )

    request_body = {
        "contents": [{
            "role": "user",
            "parts": [
                {
                    "text": (
                        "Transcribe the spoken interview answer exactly. Preserve the "
                        "speaker's original wording and language. Add natural punctuation, "
                        "but do not summarize, translate, or improve the answer. Return only "
                        "the transcription text. If there is no intelligible speech, return "
                        "an empty string."
                    )
                },
                {
                    "inlineData": {
                        "mimeType": mime_type,
                        "data": base64.b64encode(content).decode("ascii"),
                    }
                },
            ],
        }],
        "generationConfig": {"temperature": 0, "maxOutputTokens": 2048},
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{GEMINI_API_BASE}/models/{STT_MODEL}:generateContent",
                headers={"x-goog-api-key": _gemini_api_key()},
                json=request_body,
            )
            response.raise_for_status()
            data = response.json()
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail="Speech transcription timed out. Try a shorter recording.",
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Gemini transcription failed with HTTP {exc.response.status_code}.",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not reach the Gemini transcription service.",
        ) from exc

    candidates = data.get("candidates", [])
    if not candidates:
        raise HTTPException(
            status_code=502,
            detail="Gemini could not transcribe this recording. Try again or type your answer.",
        )

    parts = candidates[0].get("content", {}).get("parts", [])
    transcript = " ".join(
        part["text"].strip()
        for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str) and part["text"].strip()
    ).strip()
    if not transcript:
        raise HTTPException(
            status_code=422,
            detail="No clear speech was detected. Please try again or type your answer.",
        )
    return {"transcript": transcript, "model": STT_MODEL}


@router.post("/synthesize")
async def synthesize_speech(request: SpeechRequest):
    """Generate spoken question/feedback audio using Gemini TTS fallback."""
    request_body = {
        "model": TTS_MODEL,
        "input": [{
            "type": "user_input",
            "content": [{
                "type": "text",
                "text": request.text.strip(),
                "annotations": [{
                    "type": "speech_metadata",
                    "style": "clear, natural, supportive professional interview-coach voice",
                }],
            }],
        }],
        "response_format": {
            "type": "audio",
            "mime_type": "audio/l16",
            "sample_rate": 24000,
        },
        "generation_config": {
            "speech_config": [{"voice": "Kore"}],
        },
    }

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{GEMINI_API_BASE}/interactions",
                headers={
                    "x-goog-api-key": _gemini_api_key(),
                    "Content-Type": "application/json",
                },
                json=request_body,
            )
            response.raise_for_status()
            data = response.json()
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail="AI voice generation timed out. Try browser voice instead.",
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Gemini voice generation failed with HTTP {exc.response.status_code}.",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail="Could not reach the Gemini voice service.",
        ) from exc

    # The REST Interactions API returns raw base64 audio in
    # steps[].content[] where content.type == "audio".
    audio_data = None
    for step in data.get("steps", []):
        if not isinstance(step, dict) or step.get("type") != "model_output":
            continue
        for item in step.get("content", []):
            if isinstance(item, dict) and item.get("type") == "audio":
                audio_data = item.get("data")
                if audio_data:
                    break
        if audio_data:
            break

    if not isinstance(audio_data, str) or not audio_data:
        raise HTTPException(
            status_code=502,
            detail="Gemini did not return speech audio.",
        )

    try:
        # Gemini Interactions returns raw 16-bit little-endian PCM when
        # response_format.mime_type is audio/l16. Wrap it for browser playback.
        pcm_data = base64.b64decode(audio_data, validate=True)
        if not pcm_data:
            raise ValueError("Audio response was empty.")
        wav_data = _audio_to_wav(pcm_data, sample_rate=24000)
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="Gemini returned audio in an unexpected format.",
        ) from exc

    return Response(
        content=wav_data,
        media_type="audio/wav",
        headers={"Cache-Control": "no-store"},
    )

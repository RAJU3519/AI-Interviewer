import os

import httpx


GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
GEMINI_API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


async def call_gemini_chat(payload: dict, timeout: float = 120.0) -> dict:
    """Adapt the project's existing chat payload to Gemini generateContent."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured on the backend.")

    messages = payload.get("messages", [])
    system_text = "\n\n".join(
        str(item.get("content", ""))
        for item in messages
        if item.get("role") == "system"
    ).strip()

    contents = []
    for item in messages:
        role = item.get("role")
        if role == "system":
            continue
        if role not in ("user", "assistant"):
            continue
        contents.append({
            "role": "model" if role == "assistant" else "user",
            "parts": [{"text": str(item.get("content", ""))}]
        })

    if not contents:
        raise ValueError("At least one user message is required.")

    options = payload.get("options", {})
    generation_config = {
        "temperature": options.get("temperature", 0.2),
        "maxOutputTokens": options.get("num_predict", 4096)
    }
    if payload.get("format") == "json":
        generation_config["responseMimeType"] = "application/json"

    request_body = {
        "contents": contents,
        "generationConfig": generation_config
    }
    if system_text:
        request_body["systemInstruction"] = {
            "parts": [{"text": system_text}]
        }

    url = f"{GEMINI_API_BASE_URL}/{GEMINI_MODEL}:generateContent"
    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(
            url,
            headers={"x-goog-api-key": api_key},
            json=request_body
        )
        response.raise_for_status()
        data = response.json()

    candidates = data.get("candidates", [])
    if not candidates:
        reason = (
            data.get("promptFeedback", {}).get("blockReason")
            or "No model response was returned."
        )
        raise RuntimeError(f"Gemini did not return a response: {reason}")

    parts = candidates[0].get("content", {}).get("parts", [])
    answer = "\n".join(
        part["text"]
        for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    ).strip()

    if not answer:
        raise RuntimeError("Gemini returned an empty response.")

    # Keep the response shape expected by the existing app services.
    return {"message": {"content": answer}, "model": GEMINI_MODEL}

import os
from pathlib import Path
from urllib.parse import quote

import httpx


BACKEND_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = (
    Path("/tmp/ai-interviewer")
    if os.getenv("VERCEL")
    else BACKEND_DIR / "data"
)


class StorageServiceError(RuntimeError):
    """Raised when persistent object storage cannot be used."""


def storage_is_configured() -> bool:
    """Return True when Supabase Storage has a URL and either key format."""
    has_secret_key = bool(
        os.getenv("SUPABASE_SECRET_KEY")
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    )
    return bool(
        os.getenv("SUPABASE_URL")
        and has_secret_key
        and os.getenv("SUPABASE_BUCKET", "interviewiq-documents")
    )


def data_directory() -> Path:
    """Writable local cache directory (Vercel functions use /tmp)."""
    configured = os.getenv("AI_INTERVIEWER_DATA_DIR")
    return Path(configured) if configured else DEFAULT_DATA_DIR


def _storage_request_details(object_path: str) -> tuple[str, dict]:
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    # Prefer the current Supabase secret key. The legacy service_role
    # JWT is accepted as a compatibility fallback.
    secret = (
        os.getenv("SUPABASE_SECRET_KEY")
        or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    )
    bucket = os.getenv("SUPABASE_BUCKET", "interviewiq-documents")

    if not base_url or not secret:
        raise StorageServiceError(
            "Persistent storage is not configured. Set SUPABASE_URL "
            "and SUPABASE_SECRET_KEY on the backend."
        )

    encoded_bucket = quote(bucket, safe="")
    encoded_path = quote(object_path.lstrip("/"), safe="/")
    url = f"{base_url}/storage/v1/object/{encoded_bucket}/{encoded_path}"
    # New sb_secret_* keys are opaque API keys, not JWTs: send them only
    # in apikey. Legacy service_role values are JWTs and use both headers.
    headers = {"apikey": secret}
    if not secret.startswith("sb_"):
        headers["Authorization"] = f"Bearer {secret}"
    return url, headers


async def upload_object(
    object_path: str,
    content: bytes,
    content_type: str = "application/octet-stream",
) -> None:
    """Upload or replace an object in a private Supabase Storage bucket."""
    url, headers = _storage_request_details(object_path)
    headers.update({
        "Content-Type": content_type,
        "x-upsert": "true",
    })

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.post(url, headers=headers, content=content)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        detail = ""
        if getattr(exc, "response", None) is not None:
            detail = exc.response.text[:500]
        raise StorageServiceError(
            f"Could not upload '{object_path}' to Supabase Storage. {detail}"
        ) from exc


async def download_object(
    object_path: str,
    missing_ok: bool = False,
) -> bytes | None:
    """Download an object from a private Supabase Storage bucket."""
    url, headers = _storage_request_details(object_path)

    try:
        async with httpx.AsyncClient(timeout=90.0) as client:
            response = await client.get(url, headers=headers)

        if missing_ok and response.status_code in (400, 404):
            return None

        response.raise_for_status()
        return response.content
    except httpx.HTTPError as exc:
        detail = ""
        if getattr(exc, "response", None) is not None:
            detail = exc.response.text[:500]
        raise StorageServiceError(
            f"Could not download '{object_path}' from Supabase Storage. {detail}"
        ) from exc


async def sync_object_to_path(
    object_path: str,
    local_path: Path,
    missing_ok: bool = False,
) -> bool:
    """Download an object into the local writable cache."""
    content = await download_object(object_path, missing_ok=missing_ok)
    if content is None:
        return False

    local_path.parent.mkdir(parents=True, exist_ok=True)
    local_path.write_bytes(content)
    return True

import os
from typing import Optional

from supabase import create_client, Client

_supabase: Optional[Client] = None


def get_supabase_client() -> Client:
    global _supabase

    if _supabase is not None:
        return _supabase

    supabase_url = os.getenv("SUPABASE_URL")
    supabase_service_role_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

    if not supabase_url:
        raise RuntimeError("SUPABASE_URL is not set")

    if not supabase_service_role_key:
        raise RuntimeError("SUPABASE_SERVICE_ROLE_KEY is not set")

    _supabase = create_client(supabase_url, supabase_service_role_key)
    return _supabase


def upload_bytes(
    *,
    bucket: str,
    path: str,
    data: bytes,
    content_type: str = "application/pdf",
    upsert: bool = True,
):
    if not bucket:
        raise ValueError("bucket is required")
    if not path:
        raise ValueError("path is required")

    options = {
        "content-type": str(content_type),
        "upsert": "true" if upsert else "false",
    }

    return get_supabase_client().storage.from_(bucket).upload(
        path=path,
        file=data,
        file_options=options,
    )


def download_bytes(*, bucket: str, path: str) -> Optional[bytes]:
    if not bucket:
        raise ValueError("bucket is required")
    if not path:
        raise ValueError("path is required")

    try:
        return get_supabase_client().storage.from_(bucket).download(path)
    except Exception as e:
        print(f"[Storage] Download failed: {e}")
        return None


def create_signed_url(*, bucket: str, path: str, expires_in: int = 600) -> str:
    if not bucket:
        raise ValueError("bucket is required")
    if not path:
        raise ValueError("path is required")

    try:
        result = get_supabase_client().storage.from_(bucket).create_signed_url(
            path,
            expires_in,
        )

        if isinstance(result, dict):
            url = result.get("signedURL") or result.get("signedUrl")
            if url:
                return url

        url = getattr(result, "signedURL", None) or getattr(result, "signedUrl", None)
        if url:
            return url

        raise ValueError(f"Signed URL not returned for bucket={bucket} path={path}")
    except Exception as e:
        print(f"[Storage] Create signed URL failed: {e}")
        raise


def delete_file(*, bucket: str, path: str):
    if not bucket:
        raise ValueError("bucket is required")
    if not path:
        raise ValueError("path is required")

    try:
        return get_supabase_client().storage.from_(bucket).remove([path])
    except Exception as e:
        print(f"[Storage] Delete failed: {e}")
        return None
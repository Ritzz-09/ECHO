from __future__ import annotations

import csv
import io
import os
import re
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, status

from app.core.config import get_settings

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "pdf", "txt", "eml", "csv"}

ALLOWED_MIME_BY_EXT = {
    "png": {"image/png"},
    "jpg": {"image/jpeg", "image/jpg"},
    "jpeg": {"image/jpeg", "image/jpg"},
    "pdf": {"application/pdf"},
    "txt": {"text/plain", "application/octet-stream"},
    "eml": {"message/rfc822", "text/plain", "application/octet-stream"},
    "csv": {"text/csv", "application/csv", "text/plain", "application/vnd.ms-excel", "application/octet-stream"},
}


def sanitize_original_filename(filename: str | None) -> str:
    if not filename or "\x00" in filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid filename.",
        )
    if ".." in filename or "/" in filename or "\\" in filename:
        # Reject explicit path traversal attempts
        if ".." in Path(filename).parts or "/" in filename or "\\" in filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Path traversal characters are not permitted in filenames.",
            )
    clean = re.sub(r"[^A-Za-z0-9._ -]", "_", Path(filename).name).strip()
    if not clean or clean.startswith("."):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Filename must include a valid name and extension.",
        )
    return clean[:255]


def validate_upload(
    filename: str | None,
    content_type: str | None,
    raw_bytes: bytes,
) -> Tuple[str, str, str]:
    """
    Validate extension, size, MIME type, and file signature.
    Returns (sanitized_filename, normalized_format, canonical_mime_type).
    """
    settings = get_settings()
    safe_name = sanitize_original_filename(filename)

    if len(raw_bytes) == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(raw_bytes) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=getattr(status, "HTTP_413_CONTENT_TOO_LARGE", 413),
            detail=f"File exceeds maximum allowed size of {settings.max_upload_size_mb} MB.",
        )

    ext = Path(safe_name).suffix.lower().lstrip(".")
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"Unsupported file format '.{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )

    mime = (content_type or "").split(";")[0].strip().lower()
    if mime and mime not in ALLOWED_MIME_BY_EXT[ext]:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"MIME type '{mime}' does not match expected format '.{ext}'.",
        )

    # Signature / magic-byte validation
    if ext == "png":
        if not raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File signature does not match a valid PNG image.",
            )
        canonical_mime = "image/png"
    elif ext in {"jpg", "jpeg"}:
        if not raw_bytes.startswith(b"\xff\xd8\xff"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File signature does not match a valid JPEG image.",
            )
        canonical_mime = "image/jpeg"
    elif ext == "pdf":
        if not raw_bytes.lstrip()[:8].startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File signature does not match a valid PDF document.",
            )
        canonical_mime = "application/pdf"
    elif ext in {"txt", "eml", "csv"}:
        if b"\x00" in raw_bytes[:4096]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Binary content is not allowed in .{ext} files.",
            )
        try:
            text_sample = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            try:
                text_sample = raw_bytes.decode("latin-1")
            except UnicodeDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Unable to decode .{ext} text content.",
                )

        if ext == "csv":
            try:
                rows = list(csv.reader(io.StringIO(text_sample)))
                if not rows:
                    raise ValueError("Empty CSV")
            except Exception:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Malformed CSV structure.",
                )
            canonical_mime = "text/csv"
        elif ext == "eml":
            if not re.search(r"^(From|To|Subject|Date|Message-ID|Received):", text_sample, re.MULTILINE | re.IGNORECASE):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="EML file is missing standard email headers (From/Subject/Date).",
                )
            canonical_mime = "message/rfc822"
        else:
            canonical_mime = "text/plain"
    else:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file format.",
        )

    fmt = "JPG" if ext in {"jpg", "jpeg"} else ext.upper()
    return safe_name, fmt, canonical_mime

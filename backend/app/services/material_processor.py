"""Strict in-memory material extraction for PDFs, images, and raw text."""

from __future__ import annotations

import io
from dataclasses import dataclass
from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

ALLOWED_IMAGE_MIME_TYPES = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "image/gif",
}
ALLOWED_PDF_MIME_TYPES = {"application/pdf"}
MAX_EXTRACTED_TEXT_CHARS = 30000


@dataclass
class ProcessedMaterial:
    """Ephemeral in-memory representation of user study material."""

    text_content: str = ""
    binary_data: bytes | None = None
    mime_type: str | None = None
    source_kind: str = "text"  # "text" | "pdf_text" | "pdf_binary" | "image"

    def discard(self) -> None:
        """Explicitly clear sensitive/large in-memory buffers after use."""
        self.text_content = ""
        self.binary_data = None
        self.mime_type = None


def _extract_pdf_text_from_bytes(pdf_bytes: bytes) -> str:
    """Extract text from PDF bytes using an in-memory BytesIO stream."""
    buffer = io.BytesIO(pdf_bytes)
    try:
        reader = PdfReader(buffer)
        pages_text: list[str] = []
        for idx, page in enumerate(reader.pages):
            extracted = (page.extract_text() or "").strip()
            if extracted:
                pages_text.append(f"[Page {idx + 1}]\n{extracted}")
        return "\n\n".join(pages_text).strip()
    finally:
        buffer.close()


def _detect_kind(filename: str, content_type: str) -> tuple[str, str]:
    """Normalize mime type and determine whether the upload is a PDF or image."""
    mime = (content_type or "").split(";")[0].strip().lower()
    lower_name = (filename or "").lower()

    if mime in ALLOWED_PDF_MIME_TYPES or lower_name.endswith(".pdf"):
        return "pdf", "application/pdf"

    if mime in ALLOWED_IMAGE_MIME_TYPES:
        normalized = "image/jpeg" if mime == "image/jpg" else mime
        return "image", normalized

    ext_map = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }
    for ext, mapped_mime in ext_map.items():
        if lower_name.endswith(ext):
            return "image", mapped_mime

    raise HTTPException(
        status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
        detail="Unsupported file format. Please upload a PDF or an image (PNG, JPG, WEBP, GIF).",
    )


async def process_material_in_memory(
    *,
    file: UploadFile | None,
    raw_text: str | None,
    max_upload_bytes: int,
) -> ProcessedMaterial:
    """Validate and extract study material strictly in RAM without disk persistence."""
    cleaned_text = (raw_text or "").strip()

    if file is None or not file.filename:
        if len(cleaned_text) < 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please upload a PDF/image or paste at least a short study note.",
            )
        return ProcessedMaterial(
            text_content=cleaned_text[:MAX_EXTRACTED_TEXT_CHARS],
            source_kind="text",
        )

    kind, normalized_mime = _detect_kind(file.filename, file.content_type or "")
    raw_bytes = b""

    try:
        chunks: list[bytes] = []
        total_bytes = 0
        while True:
            chunk = await file.read(1024 * 256)
            if not chunk:
                break
            total_bytes += len(chunk)
            if total_bytes > max_upload_bytes:
                max_mb = max_upload_bytes // (1024 * 1024)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File exceeds the {max_mb} MB in-memory limit for free-tier processing.",
                )
            chunks.append(chunk)
        raw_bytes = b"".join(chunks)
        chunks.clear()
    finally:
        await file.close()

    if not raw_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if kind == "image":
        return ProcessedMaterial(
            text_content=cleaned_text[:MAX_EXTRACTED_TEXT_CHARS],
            binary_data=raw_bytes,
            mime_type=normalized_mime,
            source_kind="image",
        )

    # PDF: extract text in RAM; fall back to sending PDF bytes if scanned/image-only.
    try:
        pdf_text = _extract_pdf_text_from_bytes(raw_bytes)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Could not read PDF in memory: {exc}",
        ) from exc

    if len(pdf_text) >= 40:
        combined = f"{cleaned_text}\n\n{pdf_text}".strip() if cleaned_text else pdf_text
        raw_bytes = b""
        return ProcessedMaterial(
            text_content=combined[:MAX_EXTRACTED_TEXT_CHARS],
            source_kind="pdf_text",
        )

    return ProcessedMaterial(
        text_content=cleaned_text[:MAX_EXTRACTED_TEXT_CHARS],
        binary_data=raw_bytes,
        mime_type="application/pdf",
        source_kind="pdf_binary",
    )

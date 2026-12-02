"""FastAPI entrypoint for Aura Study (Phase 1 MVP)."""

from __future__ import annotations

import logging
from typing import Annotated

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .schemas import (
    ExplainResponse,
    HealthResponse,
    SupportedLanguage,
    TeachBackRequest,
    TeachBackResponse,
)
from .services.gemini_service import GeminiStudyService
from .services.material_processor import process_material_in_memory

logging.basicConfig(level=logging.INFO)

settings = get_settings()

app = FastAPI(
    title="Aura Study API",
    description="Zero-disk, free-tier friendly AI study backend powered by Gemini.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials="*" not in settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check() -> HealthResponse:
    """Keep-alive endpoint for Render free-tier pings and local health checks."""
    return HealthResponse(status="ok")


@app.post("/api/explain", response_model=ExplainResponse, tags=["Study"])
async def explain_material(
    file: Annotated[UploadFile | None, File()] = None,
    text: Annotated[str | None, Form()] = None,
    language: Annotated[SupportedLanguage, Form()] = "English",
) -> ExplainResponse:
    """Extract PDF/image/text strictly in RAM, generate ELI12 explanation, and discard bytes."""
    runtime_settings = get_settings()
    material = await process_material_in_memory(
        file=file,
        raw_text=text,
        max_upload_bytes=runtime_settings.max_upload_bytes,
    )
    try:
        service = GeminiStudyService(runtime_settings)
        return await service.explain_material(material, language)
    finally:
        material.discard()


@app.post("/api/teach-back", response_model=TeachBackResponse, tags=["Study"])
async def teach_back(payload: TeachBackRequest) -> TeachBackResponse:
    """Grade the student's Feynman-method explanation against the topic context."""
    runtime_settings = get_settings()
    service = GeminiStudyService(runtime_settings)
    return await service.evaluate_teach_back(
        topic_context=payload.topic_context,
        student_explanation=payload.student_explanation,
        language=payload.language,
    )

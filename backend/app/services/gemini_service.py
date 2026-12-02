"""Gemini API integration with structured Pydantic outputs and model fallback."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import TypeVar

from fastapi import HTTPException, status
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from ..config import Settings
from ..schemas import (
    ExplainModelOutput,
    ExplainResponse,
    SupportedLanguage,
    TeachBackModelOutput,
    TeachBackResponse,
)
from .material_processor import ProcessedMaterial

logger = logging.getLogger(__name__)
TModel = TypeVar("TModel", bound=BaseModel)

LANGUAGE_INSTRUCTIONS: dict[SupportedLanguage, str] = {
    "English": "Write clearly in simple, friendly everyday English.",
    "Telugu": "Write the explanation, takeaways, and question in natural, easy-to-read Telugu script (తెలుగు), keeping essential technical terms in parentheses when helpful.",
    "Tenglish": "Write in conversational Tenglish (Telugu mixed with everyday English words written in the Roman/English alphabet, e.g., 'Ee concept ni simple ga ardham cheskundam...').",
    "Hindi": "Write the explanation, takeaways, and question in natural, easy-to-read Hindi (Devanagari script), keeping essential technical terms in parentheses when helpful.",
    "Tamil": "Write the explanation, takeaways, and question in natural, easy-to-read Tamil script (தமிழ்), keeping essential technical terms in parentheses when helpful.",
}


def _is_retryable_error(exc: Exception) -> bool:
    """Return True if the Gemini error is likely transient or quota/rate-limit related."""
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if code in {408, 429, 500, 502, 503, 504}:
            return True
    msg = str(exc).lower()
    retry_markers = (
        "429",
        "503",
        "500",
        "resource_exhausted",
        "rate limit",
        "quota",
        "unavailable",
        "overloaded",
        "timed out",
        "timeout",
    )
    return any(marker in msg for marker in retry_markers)


def _is_auth_or_key_error(exc: Exception) -> bool:
    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        if code in {401, 403}:
            return True
    msg = str(exc).lower()
    return "api key" in msg or "permission_denied" in msg or "unauthenticated" in msg


def _parse_structured_response(response: object, schema: type[TModel]) -> TModel:
    """Extract and validate a Pydantic model from a Gemini response."""
    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, schema):
        return parsed
    if isinstance(parsed, dict):
        return schema.model_validate(parsed)

    raw_text = (getattr(response, "text", None) or "").strip()
    if not raw_text:
        raise ValueError("Gemini returned an empty response.")

    # Strip accidental markdown code fences if a fallback model emits them.
    if raw_text.startswith("```"):
        lines = raw_text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        raw_text = "\n".join(lines).strip()

    return schema.model_validate(json.loads(raw_text))


class GeminiStudyService:
    """Encapsulates all Gemini API calls with retry + model fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _build_client(self) -> genai.Client:
        if not self.settings.gemini_api_key or self.settings.gemini_api_key == "your_gemini_api_key_here":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "GEMINI_API_KEY is not configured. Copy backend/.env.example to "
                    "backend/.env and add your Google AI Studio API key."
                ),
            )
        return genai.Client(api_key=self.settings.gemini_api_key)

    async def _generate_structured(
        self,
        *,
        contents: list[object],
        system_instruction: str,
        schema: type[TModel],
        temperature: float = 0.4,
    ) -> tuple[TModel, str]:
        client = self._build_client()
        models = self.settings.candidate_models()
        last_error: Exception | None = None

        for model_name in models:
            for attempt in range(2):
                try:
                    response = await asyncio.to_thread(
                        client.models.generate_content,
                        model=model_name,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            system_instruction=system_instruction,
                            response_mime_type="application/json",
                            response_schema=schema,
                            temperature=temperature,
                        ),
                    )
                    parsed = _parse_structured_response(response, schema)
                    return parsed, model_name
                except Exception as exc:
                    last_error = exc
                    logger.warning(
                        "Gemini call failed on model=%s attempt=%d: %s",
                        model_name,
                        attempt + 1,
                        exc,
                    )
                    if _is_auth_or_key_error(exc):
                        raise HTTPException(
                            status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Invalid or unauthorized GEMINI_API_KEY. Please verify your API key.",
                        ) from exc

                    if _is_retryable_error(exc) and attempt == 0:
                        await asyncio.sleep(0.8)
                        continue
                    break

        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gemini could not complete the request right now. Details: {last_error}",
        )

    async def explain_material(
        self,
        material: ProcessedMaterial,
        language: SupportedLanguage,
    ) -> ExplainResponse:
        """Generate an 'Explain Like I'm 12' breakdown from in-memory material."""
        lang_rule = LANGUAGE_INSTRUCTIONS[language]
        system_instruction = (
            "You are Aura, a warm, crystal-clear AI tutor for students. "
            "Your job is to turn confusing textbook pages, diagrams, PDFs, or notes into "
            "an unforgettable 'Explain Like I'm 12' mental model.\n"
            f"Language requirement: {lang_rule}\n"
            "Keep `extracted_context` in clear English (or bilingual key terms) so it works "
            "reliably as a grading reference for the Teach-It-Back step."
        )

        prompt_parts: list[object] = []
        if material.binary_data and material.mime_type:
            prompt_parts.append(
                types.Part.from_bytes(
                    data=material.binary_data,
                    mime_type=material.mime_type,
                )
            )

        text_prompt = (
            "Analyze the provided study material carefully.\n"
            "Produce:\n"
            "1. `title`: Short, memorable topic title.\n"
            "2. `simple_explanation`: Step-by-step, bite-sized breakdown using everyday real-life analogies.\n"
            "3. `key_takeaways`: 3 to 5 crisp exam-revision bullet points.\n"
            "4. `quick_check_question`: 1 short conceptual check question.\n"
            "5. `extracted_context`: A concise factual summary (120-250 words) of the source material.\n"
        )
        if material.text_content:
            text_prompt += f"\nStudy material text / student note:\n\"\"\"\n{material.text_content}\n\"\"\""
        prompt_parts.append(text_prompt)

        parsed, model_used = await self._generate_structured(
            contents=prompt_parts,
            system_instruction=system_instruction,
            schema=ExplainModelOutput,
            temperature=0.45,
        )

        return ExplainResponse(
            title=parsed.title,
            simple_explanation=parsed.simple_explanation,
            key_takeaways=parsed.key_takeaways,
            quick_check_question=parsed.quick_check_question,
            extracted_context=parsed.extracted_context,
            model_used=model_used,
        )

    async def evaluate_teach_back(
        self,
        *,
        topic_context: str,
        student_explanation: str,
        language: SupportedLanguage,
    ) -> TeachBackResponse:
        """Evaluate a student's Feynman-method explanation against the source context."""
        lang_rule = LANGUAGE_INSTRUCTIONS[language]
        system_instruction = (
            "You are Aura, an encouraging AI study buddy using the Feynman Method. "
            "Evaluate how accurately and clearly the student explained the topic in their own words.\n"
            f"Language requirement for feedback: {lang_rule}\n"
            "Be honest with the clarity_score (0-100) so the student actually learns, "
            "while keeping corrections gentle, specific, and encouraging."
        )

        prompt = (
            "Compare the student's explanation against the original topic reference.\n\n"
            f"Original Topic Context:\n\"\"\"\n{topic_context}\n\"\"\"\n\n"
            f"Student's Explanation (Teach It Back):\n\"\"\"\n{student_explanation}\n\"\"\"\n\n"
            "Return structured feedback with:\n"
            "- `clarity_score` (0-100 integer)\n"
            "- `what_you_nailed` (list of concepts explained accurately)\n"
            "- `what_you_missed` (list of key concepts omitted)\n"
            "- `corrections` (list of gentle, clear fixes for anything inaccurate; empty list if none)\n"
            "- `next_tip` (1 actionable tip to master the topic)"
        )

        parsed, model_used = await self._generate_structured(
            contents=[prompt],
            system_instruction=system_instruction,
            schema=TeachBackModelOutput,
            temperature=0.3,
        )

        return TeachBackResponse(
            clarity_score=parsed.clarity_score,
            what_you_nailed=parsed.what_you_nailed,
            what_you_missed=parsed.what_you_missed,
            corrections=parsed.corrections,
            next_tip=parsed.next_tip,
            model_used=model_used,
        )

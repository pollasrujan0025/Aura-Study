"""Pydantic schemas for Aura Study API requests and structured AI responses."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field

SupportedLanguage = Literal["English", "Telugu", "Tenglish", "Hindi", "Tamil"]


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


class ExplainResponse(BaseModel):
    """Structured 'Explain Like I'm 12' output for Visual Doubt Solver."""

    title: str = Field(..., description="Short, memorable topic title.")
    simple_explanation: str = Field(
        ...,
        description=(
            "Step-by-step, bite-sized breakdown using everyday real-life analogies "
            "in the requested language."
        ),
    )
    key_takeaways: list[str] = Field(
        ...,
        min_length=3,
        max_length=5,
        description="3 to 5 crisp bullet points for quick exam revision.",
    )
    quick_check_question: str = Field(
        ...,
        description="1 short conceptual question to test whether the student understood.",
    )
    extracted_context: str = Field(
        default="",
        description="Compact normalized context summary for downstream Teach-It-Back evaluation.",
    )
    model_used: str = Field(
        default="",
        description="Gemini model name that fulfilled the request.",
    )


class ExplainModelOutput(BaseModel):
    """Schema passed directly to Gemini structured output for /api/explain."""

    title: str = Field(..., description="Short, clear topic title (3 to 8 words).")
    simple_explanation: str = Field(
        ...,
        description=(
            "Step-by-step, bite-sized breakdown written so a 12-year-old can grasp it "
            "immediately, using everyday real-life analogies and short paragraphs or numbered steps."
        ),
    )
    key_takeaways: list[str] = Field(
        ...,
        min_length=3,
        max_length=5,
        description="3 to 5 crisp bullet points for quick exam revision.",
    )
    quick_check_question: str = Field(
        ...,
        description="1 short conceptual question to check understanding.",
    )
    extracted_context: str = Field(
        ...,
        description=(
            "A concise, factual reference summary (120-250 words) of the core concepts in the "
            "source material, used later to grade the student's Teach-It-Back explanation."
        ),
    )


class TeachBackRequest(BaseModel):
    """Request payload for Feynman Method evaluation."""

    topic_context: str = Field(
        ...,
        min_length=10,
        max_length=20000,
        description="Original topic context, extracted text, or reference summary.",
    )
    student_explanation: str = Field(
        ...,
        min_length=5,
        max_length=15000,
        description="The student's own explanation (typed or transcribed via speech-to-text).",
    )
    language: SupportedLanguage = Field(
        default="English",
        description="Language for feedback so it matches the student's study session.",
    )


class TeachBackModelOutput(BaseModel):
    """Schema passed directly to Gemini structured output for /api/teach-back."""

    clarity_score: int = Field(
        ...,
        ge=0,
        le=100,
        description="Overall understanding and clarity score from 0 to 100.",
    )
    what_you_nailed: list[str] = Field(
        ...,
        description="Specific concepts the student explained accurately.",
    )
    what_you_missed: list[str] = Field(
        ...,
        description="Important concepts or steps left out from the source topic.",
    )
    corrections: list[str] = Field(
        ...,
        description="Gentle, clear fixes for any misconceptions or inaccurate points.",
    )
    next_tip: str = Field(
        ...,
        description="1 concrete, actionable tip to master this topic.",
    )


class TeachBackResponse(TeachBackModelOutput):
    """API response returned by POST /api/teach-back."""

    model_used: str = Field(
        default="",
        description="Gemini model name that fulfilled the request.",
    )

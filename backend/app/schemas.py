# request and response models; the constraints here are what /docs shows and what the API enforces

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .config import settings


class DetectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=settings.max_text_chars,
                      description=f"The text to check, 1 to {settings.max_text_chars:,} characters.")

    @field_validator("text")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Text must contain at least one non-space character.")
        return v


class SentenceScore(BaseModel):
    index: int = Field(ge=0)
    start: int = Field(ge=0, description="Start offset in scored_text.")
    end: int = Field(ge=0, description="End offset in scored_text.")
    text: str
    probability: float = Field(ge=0, le=1, description="P(AI) for this sentence and its neighbours.")


class InputInfo(BaseModel):
    source: str = Field(description='"paste" or the uploaded file extension.')
    steps: list[str] = Field(description="How the input was turned into plain text.")


class DetectResponse(BaseModel):
    verdict: Literal["ai", "human", "uncertain"] = Field(
        description='"uncertain" means the 95% range crosses the 0.5 threshold.')
    probability: float = Field(ge=0, le=1, description="Overall probability that the text is AI-generated.")
    ci_low: float = Field(ge=0, le=1, description="Lower end of the 95% range.")
    ci_high: float = Field(ge=0, le=1, description="Upper end of the 95% range.")
    n_words: int
    n_sentences: int
    sentences: list[SentenceScore]
    features: dict[str, float] = Field(description="The 20 style features the model saw.")
    input: InputInfo
    warnings: list[str]
    scored_text: str = Field(description="The cleaned text that was scored; sentence offsets point into it.")
    model_version: str = Field(description="First 12 characters of the model file's SHA-256.")


class FieldError(BaseModel):
    field: str
    message: str


class ErrorDetail(BaseModel):
    code: str = Field(description="Stable machine-readable code, e.g. FILE_TOO_LARGE.")
    message: str = Field(description="Plain-language message safe to show to the user.")
    request_id: str | None = Field(description="Quote this when reporting a problem.")
    fields: list[FieldError] | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class FeatureReference(BaseModel):
    name: str
    label: str
    human_mean: float
    ai_mean: float


class ModelInfo(BaseModel):
    name: str
    version: str
    threshold: float
    test_metrics: dict[str, float]
    features: list[FeatureReference]
    limits: dict[str, int]
    accepted_file_types: list[str]


class Health(BaseModel):
    status: Literal["ok", "starting"]
    model_loaded: bool
    jobs_in_progress: int
    capacity: int

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------------------------------------------------------------- auth
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str | None = Field(default=None, max_length=255)
    language: Literal["sw", "en"] = "sw"


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    full_name: str | None = None
    language: str
    role: str
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


# ---------------------------------------------------------------- chat
class ChatIn(BaseModel):
    message: str = Field(min_length=2, max_length=2000)
    conversation_id: int | None = None
    mode_hint: Literal["current", "proposed", "historical", "comparison", "union"] | None = None
    language: Literal["sw", "en"] | None = None


class ValidationOut(BaseModel):
    passed: bool
    issues: list[dict[str, Any]] = []


class ChatOut(BaseModel):
    conversation_id: int
    message_id: int
    answer: str
    sections: dict[str, str]
    sources: list[dict[str, Any]]
    mode: str
    language: str
    domain: str
    high_risk: bool
    low_confidence: bool
    insufficient_evidence: bool
    clarification_needed: bool
    validation: ValidationOut
    sides: dict[str, Any] | None = None


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    role: str
    content: str
    language: str | None = None
    mode: str | None = None
    low_confidence: bool = False
    meta: dict[str, Any] | None = None
    created_at: datetime


class ConversationDetailOut(ConversationOut):
    messages: list[MessageOut]


class FeedbackIn(BaseModel):
    message_id: int
    rating: Literal[-1, 1]
    comment: str | None = Field(default=None, max_length=2000)


# ---------------------------------------------------------------- laws
class VersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    version_label: str
    status: str
    effective_from: date | None = None
    effective_to: date | None = None
    is_published: bool
    created_at: datetime


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    short_name: str | None = None
    year: int
    status: str
    document_type: str
    jurisdiction: str
    language: str
    domain: str | None = None
    source_authority: str | None = None
    source_url: str | None = None
    description: str | None = None
    effective_from: date | None = None
    is_active: bool


class DocumentDetailOut(DocumentOut):
    versions: list[VersionOut] = []


class ProvisionBrief(BaseModel):
    id: int
    label: str
    heading: str | None = None
    part: str | None = None
    chapter: str | None = None
    page: int | None = None
    preview: str | None = None


class CompareIn(BaseModel):
    document_a_id: int
    document_b_id: int
    topic: str = Field(min_length=2, max_length=500)
    language: Literal["sw", "en"] = "sw"


# ---------------------------------------------------------------- admin
class DocumentPatch(BaseModel):
    title: str | None = Field(default=None, max_length=500)
    short_name: str | None = None
    year: int | None = Field(default=None, ge=1800, le=2100)
    status: Literal["CURRENT", "PROPOSED", "HISTORICAL", "SUPERSEDED", "REPEALED"] | None = None
    document_type: str | None = None
    jurisdiction: Literal["TANZANIA", "ZANZIBAR"] | None = None
    language: Literal["EN", "SW", "MIXED"] | None = None
    domain: str | None = None
    source_authority: str | None = None
    source_url: str | None = None
    description: str | None = None
    effective_from: date | None = None


class VersionPatch(BaseModel):
    version_label: str | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    notes: str | None = None


class ReindexIn(BaseModel):
    document_ids: list[int] = []
    version_ids: list[int] = []


class ProvisionPatch(BaseModel):
    text: str = Field(min_length=1)
    heading: str | None = None


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    document_id: int | None
    version_id: int | None
    job_type: str
    status: str
    error: str | None = None
    stats: dict[str, Any] | None = None
    created_at: datetime
    finished_at: datetime | None = None

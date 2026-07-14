from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field, HttpUrl, field_validator


class SourceType(str, Enum):
    """Supported source types for RAG knowledge base items."""
    note = "note"
    url = "url"


class IngestRequest(BaseModel):
    """Pydantic model representing input validation rules for saving notes or URLs."""
    type: SourceType
    content: str = Field(min_length=1, max_length=20_000)
    title: str | None = Field(default=None, max_length=200)

    @field_validator("content")
    @classmethod
    def trim_content(cls, value: str) -> str:
        """Trims whitespace and ensures content is not entirely empty."""
        value = value.strip()
        if not value:
            raise ValueError("content cannot be blank")
        return value

    @field_validator("content")
    @classmethod
    def validate_url(cls, value: str, info):
        """Forces content to match standard HTTP/HTTPS formats if ingestion type is URL."""
        if info.data.get("type") == SourceType.url:
            HttpUrl(value)
        return value


class ItemResponse(BaseModel):
    """Model returned when describing an indexed item in database lists."""
    id: int
    title: str
    source_type: SourceType
    source_url: str | None
    created_at: datetime
    content_preview: str
    chunk_count: int


class IngestResponse(BaseModel):
    """Response returned upon successful ingestion of a note or webpage."""
    item: ItemResponse


class QueryRequest(BaseModel):
    """Validation schema for user queries/questions."""
    question: str = Field(min_length=3, max_length=1_000)
    top_k: int = Field(default=4, ge=1, le=8)

    @field_validator("question")
    @classmethod
    def trim_question(cls, value: str) -> str:
        """Trims whitespace and ensures query is not entirely blank."""
        value = value.strip()
        if not value:
            raise ValueError("question cannot be blank")
        return value


class Citation(BaseModel):
    """Metadata describing a referenced context chunk used to construct the LLM answer."""
    item_id: int
    title: str
    source_type: SourceType
    source_url: str | None
    snippet: str
    score: float


class QueryResponse(BaseModel):
    """Response envelope returned from a semantic search query."""
    answer: str
    citations: list[Citation]
    mode: str


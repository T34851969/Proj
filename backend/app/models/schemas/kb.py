from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field, model_validator


class KnowledgeBaseConfig(BaseModel):
    chunkSize: int
    chunkOverlap: int
    retrievalTopK: int
    matchAlgorithm: str
    embeddingProvider: str


class KnowledgeBaseConfigUpdate(BaseModel):
    chunkSize: int = Field(..., ge=50, le=2000)
    chunkOverlap: int = Field(..., ge=0, le=500)
    retrievalTopK: int = Field(..., ge=1, le=100)
    matchAlgorithm: Literal["token-overlap", "vector-cosine", "hybrid-rrf"]
    embeddingProvider: Literal["local"]

    @model_validator(mode="after")
    def _overlap_below_chunk_size(self) -> "KnowledgeBaseConfigUpdate":
        # chunk_text() raises on overlap >= chunkSize; rejecting it here keeps a bad
        # config from turning every RAG-enabled generation into a 500.
        if self.chunkOverlap >= self.chunkSize:
            raise ValueError("chunkOverlap must be less than chunkSize")
        return self


class KnowledgeDocument(BaseModel):
    id: str
    name: str
    category: str
    content: str
    createdAt: str


class KnowledgeDocumentCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    category: str = Field(default="", max_length=100)
    content: str = Field(..., min_length=1, max_length=500_000)


class KnowledgeHit(BaseModel):
    documentId: str
    documentName: str
    category: str
    score: float
    # Leading excerpt of the matched chunk (~120 chars) so users can see what was referenced
    snippet: Optional[str] = None

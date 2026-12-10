from datetime import date

from sqlalchemy import (
    Boolean,
    Computed,
    Date,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column
from pgvector.sqlalchemy import Vector

from app.core.config import settings
from app.core.database import Base


class LegalProvision(Base):
    __tablename__ = "legal_provisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("legal_documents.id", ondelete="CASCADE"), index=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("legal_versions.id", ondelete="CASCADE"), index=True)
    ordinal: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16), default="ARTICLE")  # ARTICLE | SECTION | PREAMBLE | PAGE
    part: Mapped[str | None] = mapped_column(String(300))
    chapter: Mapped[str | None] = mapped_column(String(300))
    article: Mapped[str | None] = mapped_column(String(20), index=True)
    section: Mapped[str | None] = mapped_column(String(20), index=True)
    subsection: Mapped[str | None] = mapped_column(String(20))
    heading: Mapped[str | None] = mapped_column(String(500))
    text: Mapped[str] = mapped_column(Text)
    page: Mapped[int | None] = mapped_column(Integer)

    @property
    def label(self) -> str:
        return make_label(self.kind, self.article, self.section, self.page, self.heading)


def make_label(kind: str, article: str | None, section: str | None, page: int | None, heading: str | None = None) -> str:
    if article:
        return f"Article {article}"
    if section:
        return f"Section {section}"
    if kind == "PREAMBLE":
        return "Preamble"
    if page:
        return f"Page {page}"
    return heading or "Provision"


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    provision_id: Mapped[int] = mapped_column(ForeignKey("legal_provisions.id", ondelete="CASCADE"), index=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("legal_documents.id", ondelete="CASCADE"), index=True)
    version_id: Mapped[int] = mapped_column(ForeignKey("legal_versions.id", ondelete="CASCADE"), index=True)
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    chunk_text: Mapped[str] = mapped_column(Text)
    embedding = mapped_column(Vector(settings.embedding_dim))
    tsv = mapped_column(TSVECTOR, Computed("to_tsvector('simple', chunk_text)", persisted=True))
    meta: Mapped[dict | None] = mapped_column(JSONB)

    # Denormalised metadata so retrieval can filter before vector search (spec section 6, step 6).
    status: Mapped[str] = mapped_column(String(20))
    document_type: Mapped[str] = mapped_column(String(32))
    jurisdiction: Mapped[str] = mapped_column(String(20))
    year: Mapped[int] = mapped_column(Integer)
    language: Mapped[str] = mapped_column(String(8))
    domain: Mapped[str | None] = mapped_column(String(40))
    effective_from: Mapped[date | None] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)
    is_published: Mapped[bool] = mapped_column(Boolean, default=False)

    __table_args__ = (
        Index("ix_chunks_tsv", "tsv", postgresql_using="gin"),
        Index(
            "ix_chunks_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_with={"m": 16, "ef_construction": 64},
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
        Index("ix_chunks_filter", "is_published", "status", "document_type", "jurisdiction"),
    )

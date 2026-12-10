"""initial schema: users, legal documents/versions/provisions/chunks (pgvector), chat, admin

Revision ID: 0001
Revises:
"""
from alembic import op

import app.models  # noqa: F401
from app.core.database import Base

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    # Baseline: creates every table plus the GIN (full-text) and HNSW (vector) indexes declared on the models.
    # For later schema changes use: alembic revision --autogenerate -m "describe change"
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())

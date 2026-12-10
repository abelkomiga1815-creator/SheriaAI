FROM python:3.12-slim

ARG INSTALL_LOCAL_EMBEDDINGS=true
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend HF_HOME=/home/app/.cache/huggingface

WORKDIR /app
COPY backend/requirements.txt backend/requirements-embeddings.txt backend/
RUN pip install --no-cache-dir -r backend/requirements.txt
# CPU-only torch keeps the image small; set INSTALL_LOCAL_EMBEDDINGS=false if you use an embedding API.
RUN if [ "$INSTALL_LOCAL_EMBEDDINGS" = "true" ]; then \
      pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu && \
      pip install --no-cache-dir -r backend/requirements-embeddings.txt; \
    fi

COPY backend backend
COPY scripts scripts
COPY knowledge_base knowledge_base

RUN useradd -m app && mkdir -p /app/storage /home/app/.cache && chown -R app /app /home/app
USER app
WORKDIR /app/backend
EXPOSE 8000
# One worker: the in-process rate limiter is per worker. Use Redis before scaling out.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1"]

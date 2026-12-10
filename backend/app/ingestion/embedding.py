"""Embedding service behind a configurable provider (spec section 22).

Providers: local (sentence-transformers), openai (OpenAI-compatible /embeddings), hash (offline dev/tests).
Embeddings are computed once per document version at ingestion; only the short query is embedded at request time.
"""
import hashlib
import math
import re
from functools import lru_cache

import httpx

from app.core.config import settings


def _normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class EmbeddingService:
    def __init__(self) -> None:
        self.provider = settings.embedding_provider
        self.dim = settings.embedding_dim
        self._model = None

    # ---- public API -------------------------------------------------
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        out: list[list[float]] = []
        bs = settings.embedding_batch_size
        for i in range(0, len(texts), bs):
            out.extend(self._embed_batch(texts[i : i + bs], kind="passage"))
        return out

    def embed_query(self, text: str) -> list[float]:
        return list(_cached_query(self, text))

    # ---- providers ----------------------------------------------------
    def _embed_batch(self, texts: list[str], kind: str) -> list[list[float]]:
        if self.provider == "hash":
            return [self._hash_embed(t) for t in texts]
        if self.provider == "openai":
            return self._openai_embed(texts)
        if self.provider == "local":
            return self._local_embed(texts, kind)
        raise ValueError(f"Unknown embedding provider: {self.provider}")

    def _prefix(self, text: str, kind: str) -> str:
        # E5 models expect "query: " / "passage: " prefixes.
        if "e5" in settings.embedding_model.lower():
            return f"{kind}: {text}"
        return text

    def _local_embed(self, texts: list[str], kind: str) -> list[list[float]]:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:  # pragma: no cover
                raise RuntimeError(
                    "sentence-transformers is not installed. Install backend/requirements-embeddings.txt "
                    "or set EMBEDDING_PROVIDER=openai|hash."
                ) from exc
            self._model = SentenceTransformer(settings.embedding_model)
        vecs = self._model.encode(
            [self._prefix(t, kind) for t in texts], normalize_embeddings=True, show_progress_bar=False
        )
        return [list(map(float, v)) for v in vecs]

    def _openai_embed(self, texts: list[str]) -> list[list[float]]:
        base = (settings.embedding_base_url or "https://api.openai.com/v1").rstrip("/")
        payload: dict = {"model": settings.embedding_model, "input": texts}
        if "text-embedding-3" in settings.embedding_model:
            payload["dimensions"] = self.dim
        r = httpx.post(
            f"{base}/embeddings",
            headers={"Authorization": f"Bearer {settings.embedding_api_key}"},
            json=payload,
            timeout=60,
        )
        r.raise_for_status()
        data = sorted(r.json()["data"], key=lambda d: d["index"])
        return [_normalize(d["embedding"]) for d in data]

    def _hash_embed(self, text: str) -> list[float]:
        """Deterministic bag-of-words hashing. Not semantic: for tests and offline demos only."""
        vec = [0.0] * self.dim
        for tok in re.findall(r"[^\W_]+", text.lower()):
            h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
            vec[h % self.dim] += 1.0 if (h >> 64) & 1 else -1.0
            vec[(h >> 20) % self.dim] += 0.5
        return _normalize(vec)


@lru_cache(maxsize=1024)
def _cached_query(service: "EmbeddingService", text: str) -> tuple:
    return tuple(service._embed_batch([text], kind="query")[0])


_service: EmbeddingService | None = None


def get_embedding_service() -> EmbeddingService:
    global _service
    if _service is None:
        _service = EmbeddingService()
    return _service

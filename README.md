# SheriaAI Tanzania

AI legal **information and education** assistant for Tanzanian law (Kiswahili and English), built as in the
project documentation: **Legal Knowledge Base + RAG + citations + answer validation**. The LLM only explains;
the knowledge base is the source of legal truth.

> Not a lawyer. Never invents law. If no source supports an answer, it says so.

## What is in the box

| Area | Where |
|---|---|
| FastAPI backend, PostgreSQL + pgvector | `backend/app` |
| Question router (language, domain, current / proposed / historical / comparison / union) | `services/question_processor.py` |
| Hybrid retrieval (metadata filter, full-text + vector, exact Article/Section match, rerank) | `services/retrieval_service.py` |
| RAG orchestration, prompts, answer format (JIBU / KWA LUGHA RAHISI / MSINGI WA KISHERIA / CHANZO / MUHIMU) | `services/rag_service.py`, `prompts/` |
| Answer validator (citations, invented Articles/figures, current-law rule, safety) | `services/validation_service.py` |
| Comparison engine 1977 vs 2014 | `services/comparison_service.py` |
| Union module | `services/union_service.py` |
| Ingestion (PDF/TXT, split by Part/Chapter/Article/Section, embeddings, versions, publish) | `ingestion/` |
| Admin API (upload, metadata, status, versions, preview, reindex, review, audit) | `api/admin.py` |
| Next.js UI (chat, sources, compare, laws, admin) | `frontend/` |
| Tests | `tests/` |

## Quick start with Docker

```bash
cp .env.example .env
# edit .env: set JWT_SECRET, LLM_PROVIDER/LLM_API_KEY (anthropic or openai), keep EMBEDDING_PROVIDER=local
docker compose up --build
```

* API: http://localhost:8000 (docs at `/docs` in development), UI: http://localhost:3000
* The first start downloads the embedding model (about 120 MB) into a volume.
* Create an administrator:
  ```bash
  docker compose exec backend python /app/scripts/create_admin.py admin@example.com 'StrongPassword123'
  ```
* No embedding model download wanted? Use `EMBEDDING_PROVIDER=openai` (or `hash` for offline tests) and build with `INSTALL_LOCAL_EMBEDDINGS=false`.

## Local development (without Docker)

```bash
# database: any PostgreSQL 15+ with pgvector, e.g.
docker run -d --name sheria-db -p 5432:5432 -e POSTGRES_USER=sheria_user -e POSTGRES_PASSWORD=<password> -e POSTGRES_DB=sheria pgvector/pgvector:pg16

cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pip install -r requirements-embeddings.txt      # only for EMBEDDING_PROVIDER=local
cp ../.env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000

cd ../frontend && cp .env.example .env.local && npm install && npm run dev
```

## Loading the legal documents

No legal texts are bundled: each document must be verified against an authoritative source first (spec section 30).

1. Put the official PDFs under `knowledge_base/...` (scanned PDFs need OCR first, for example `ocrmypdf`).
2. Copy `knowledge_base/manifest.example.json` to `manifest.json`, fill in title, year, **status**
   (`CURRENT` for the 1977 Constitution, `PROPOSED` for the 2014 Proposed Constitution), source authority and URL.
3. `python scripts/ingest_knowledge_base.py --publish` (inside the backend container: `/app/scripts/...`), **or** upload via the Admin page.
4. In Admin, use **Preview** to check the detected Articles/Sections before publishing. Fix wrong text with `PATCH /api/admin/provisions/{id}`.

Publishing is blocked without title, year, jurisdiction, status, source authority and a version label.
A new version never overwrites the old one: when published, the previous version becomes `SUPERSEDED` and is excluded from current-law answers.

## How answers stay trustworthy

* **Current by default.** Ordinary and constitutional questions only retrieve `CURRENT` sources (1977 Constitution for constitutional questions). Retrieval can widen the document type but never the legal status.
* **2014 only when asked.** The router switches to `PROPOSED` mode only for explicit 2014/proposed wording, and to comparison mode only for a clear 1977-vs-2014 request. "Katiba mpya" alone triggers a clarifying question.
* **Every claim is cited** with `[S#]` tags. The validator rejects unknown citations, Article/Section numbers and legally salient figures (days, months, amounts) that are not in the retrieved text, outcome promises, and "I am your lawyer" claims. On failure the model gets one retry, then the user sees the sources only.
* **Insufficient evidence is stated plainly**, and low-confidence answers are flagged for admin review.
* High-risk topics (arrest, detention, violence, child protection, eviction, immigration, deadlines) add a stronger caution.
* Source IDs for every answer are stored (`citations` table, `messages.meta`) and logged for audit.

## Configuration notes

* `LLM_PROVIDER`: `anthropic`, `openai` (any OpenAI-compatible server through `LLM_BASE_URL`) or `mock` (offline; only quotes sources).
* Embedding dimension is fixed in the database schema (`EMBEDDING_DIM`, default 384 for `intfloat/multilingual-e5-small`). Changing the model or dimension needs a new migration and a reindex.
* **Calibrate retrieval** (`SIMILARITY_FLOOR`, `MIN_RELEVANCE`, `LOW_CONFIDENCE_THRESHOLD`) with your own question set once real documents are loaded; the defaults are starting points.
* Full-text search uses the `simple` configuration because PostgreSQL has no Swahili stemmer; exact terms and Article numbers match well, and vector search covers paraphrases.
* The rate limiter is in-process (one worker). Move it to Redis before running several replicas.

## Tests

```bash
cd backend && pytest                          # unit tests (router, chunker, validator, prompts, security)
TEST_DATABASE_URL=postgresql+psycopg://sheria_user:<password>@localhost:5432/sheria_test pytest ../tests/test_api_integration.py
```
The integration test **wipes** the target database. It covers registration, admin-only access, ingestion, current vs proposed vs comparison routing and versioning.

## API summary

`POST /api/auth/register|login|refresh`, `GET /api/auth/me` - `POST /api/chat` - `GET /api/conversations[/{id}]` -
`GET /api/laws[/{id}[/provisions]]` - `GET /api/sources/{provision_id}` - `POST /api/compare`, `GET /api/compare/defaults` -
`GET /api/union/topics` - `POST /api/feedback` - admin under `/api/admin/*` (documents, versions, publish, preview, reindex, jobs, review, audit-logs).

## Roadmap (spec phase 10 and enhancements)

Expand Acts, Regulations, case law and Zanzibar sources by adding documents; streaming responses, Redis caching, OCR in the ingestion pipeline,
voice input, amendment timelines and a document viewer with highlighted provisions.

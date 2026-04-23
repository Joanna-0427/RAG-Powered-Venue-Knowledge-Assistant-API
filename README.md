# TeloHive Backend Co-op Assessment — Task 2

RAG-powered **Venue Knowledge Assistant** API: ingest structured venue records and unstructured venue documents, chunk and embed them into **PostgreSQL + pgvector**, then answer questions with **retrieval-grounded** responses (optional **Claude** or **OpenAI** generation; falls back to extractive summaries when no API key is set).

## Problem summary

Internal teams need to query across venue descriptions, policies, FAQs, and operational notes. This service stores documents with traceable metadata, builds a vector index over text chunks, and returns answers together with **citations**, **scores**, and a short **explanation** of why results matched.

## Architecture

- **FastAPI** exposes ingest, reindex, query, and inspection endpoints.
- **PostgreSQL** holds venues, documents, chunk rows, and query logs.
- **pgvector** stores 384-dimensional embeddings (`all-MiniLM-L6-v2` via SentenceTransformers).
- **Chunking**: character windows with overlap and sentence-aware cuts (`app/services/chunker.py`).
- **Retrieval**: cosine ANN order (HNSW index on `chunks.embedding`) over a candidate pool, then **hybrid reranking** combining semantic similarity with a lightweight keyword overlap score (`app/services/retrieval.py`).
- **Answering**: if `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` is set, the model answers **only from retrieved passages**; otherwise an **extractive** answer lists top passages (no hallucinated paraphrase).
- **Observability**: each query is logged in `query_logs` with sources and confidence.

```mermaid
flowchart LR
  ingest[Documents + venues] --> chunk[Chunk + embed]
  chunk --> pg[(PostgreSQL / pgvector)]
  q[User question] --> emb[Query embedding]
  emb --> retrieve[ANN + hybrid rerank]
  pg --> retrieve
  retrieve --> gen[LLM or extractive]
  gen --> resp[Answer + citations + confidence]
```

## Local setup

**Prerequisites:** Docker (for Postgres + optional API container; make sure Docker Desktop / daemon is running), Python 3.12+.

### Option A — Docker Compose (recommended)

```bash
docker compose up --build
```

- API: `http://localhost:8000`
- Docs: `http://localhost:8000/docs`
- Migrations run automatically on API startup (`alembic upgrade head`).

Seed sample data and build the index:

```bash
curl -X POST http://localhost:8000/api/v1/seed/from-sample-data
```

### Option B — API on host, DB in Docker

```bash
docker compose up -d db
cp .env.example .env
# Point DATABASE_URL at localhost:5432 (see .env.example)
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
curl -X POST http://localhost:8000/api/v1/seed/from-sample-data
```

First embedding pass downloads `all-MiniLM-L6-v2` (~90MB+ with PyTorch); the Docker image pre-warms the model at build time.

## Run tests

```bash
python -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
./.venv/bin/python -m pytest
```

## API summary

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Liveness + DB connectivity |
| POST | `/api/v1/documents` | Register a document (`index_now` optional) |
| GET | `/api/v1/documents` | List documents (`venue_id` filter optional) |
| GET | `/api/v1/documents/{id}` | Document detail + chunk count |
| POST | `/api/v1/documents/{id}/index` | Chunk + embed + store vectors |
| POST | `/api/v1/index/rebuild` | Reindex all documents |
| POST | `/api/v1/seed/from-sample-data` | Load `data/venues.json` + `data/venue_docs.json` and reindex |
| POST | `/api/v1/query` | Question answering with sources |
| GET | `/api/v1/sources/chunks/{chunk_id}` | Full chunk text for a citation |

### Example: query

```bash
curl -s -X POST http://localhost:8000/api/v1/query \
  -H 'Content-Type: application/json' \
  -d '{"question":"Which venues allow outside catering?","top_k":5}' | jq
```

Optional filter:

```json
{"question":"Cancellation rules?","venue_id":"venue_002","top_k":5}
```

## Design decisions and tradeoffs

- **Local embeddings** keep the stack self-contained and avoid mandatory cloud keys; quality is good for short venue text but not frontier-level vs hosted embedding APIs.
- **Hybrid reranking** improves keyword-heavy questions (e.g. policy terms) where pure embedding similarity can miss exact phrases.
- **HNSW** on `vector_cosine_ops` speeds similarity search as chunk count grows; index build is included in Alembic.
- **Hallucination risk**: instruct LLMs to use context only; without LLM keys, answers are explicitly extractive so citations map 1:1 to text.
- **Confidence** is derived from the top combined retrieval score (transparent but not calibrated probability).

## Known limitations

- No async background queue: reindex is synchronous (acceptable for assessment scale).
- Keyword leg is a simple overlap score, not full BM25.
- No cross-encoder reranking (would be next step for quality).

## With 1–2 more days

- Background worker (e.g. Redis + RQ) for large ingest/reindex jobs.
- Evaluation set (precision@k on labeled questions) and failure-case write-up.
- Optional OpenAI embeddings path for A/B comparison with MiniLM.

## Task choice

This repository implements **Task 2: RAG-Powered Venue Knowledge Assistant API** (see `TASK_2.md`).

## Original assessment README

The upstream assessment overview (`EVALUATION.md`, `SUBMISSION.md`, `FAQ.md`) still applies for submission expectations.

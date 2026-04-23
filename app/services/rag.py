from __future__ import annotations

import re
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import QueryLog
from app.schemas import QueryResponse, SourcePassage
from app.services.retrieval import RetrievedChunk, retrieve_chunks


def _extractive_answer(chunks: list[RetrievedChunk], _question: str) -> str:
    """Grounded fallback when no LLM key: synthesize from top passages."""
    if not chunks:
        return (
            "No relevant passages were found in the knowledge base for this question. "
            "Try rephrasing or removing filters."
        )
    lines: list[str] = []
    lines.append(
        "Based on the retrieved venue documents (extractive summary, no generative model):"
    )
    for i, c in enumerate(chunks[:5], start=1):
        venue = f" ({c.venue_id})" if c.venue_id else ""
        excerpt = c.content.strip()
        if len(excerpt) > 420:
            excerpt = excerpt[:417].rstrip() + "..."
        lines.append(f"{i}. **{c.document_title}**{venue}: {excerpt}")
    lines.append("")
    lines.append(
        "If you need a single paraphrased answer, configure ANTHROPIC_API_KEY or OPENAI_API_KEY."
    )
    return "\n".join(lines)


def _anthropic_answer(
    question: str, context_blocks: list[str]
) -> tuple[str, str]:
    import anthropic

    settings = get_settings()
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    context = "\n\n---\n\n".join(context_blocks)
    prompt = (
        "You are an internal TeloHive assistant. Answer ONLY using the CONTEXT below. "
        "If the context is insufficient, say you don't know and mention what is missing. "
        "Be concise and factual. Cite venue ids when relevant.\n\n"
        f"QUESTION:\n{question}\n\nCONTEXT:\n{context}"
    )
    msg = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=settings.answer_max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    text = ""
    for block in msg.content:
        if block.type == "text":
            text += block.text
    return text.strip(), settings.anthropic_model


def _openai_answer(question: str, context_blocks: list[str]) -> tuple[str, str]:
    from openai import OpenAI

    settings = get_settings()
    client = OpenAI(api_key=settings.openai_api_key)
    context = "\n\n---\n\n".join(context_blocks)
    prompt = (
        "Answer ONLY using the CONTEXT. If insufficient, say you don't know.\n\n"
        f"QUESTION:\n{question}\n\nCONTEXT:\n{context}"
    )
    resp = client.chat.completions.create(
        model=settings.openai_model,
        max_tokens=settings.answer_max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    text = resp.choices[0].message.content or ""
    return text.strip(), settings.openai_model


def _confidence_from_sources(chunks: list[RetrievedChunk]) -> float:
    if not chunks:
        return 0.0
    top = chunks[0].combined_score
    return max(0.0, min(1.0, float(top)))


def _explanation(chunks: list[RetrievedChunk]) -> str:
    if not chunks:
        return "No chunks retrieved; widen the query or ingest more documents."
    parts = [
        f"Hybrid retrieval ranked {len(chunks)} passages; "
        f"top combined score {chunks[0].combined_score:.3f} "
        f"(semantic {chunks[0].semantic_score:.3f}, keyword {chunks[0].keyword_score:.3f})."
    ]
    return " ".join(parts)


def run_query(
    db: Session, question: str, venue_id: str | None, top_k: int
) -> QueryResponse:
    settings = get_settings()
    chunks = retrieve_chunks(db, question, venue_id=venue_id, top_k=top_k)

    context_blocks = [
        f"[{c.venue_id or 'unknown'} | {c.document_title}]\n{c.content}" for c in chunks
    ]

    if settings.anthropic_api_key:
        answer, model_used = _anthropic_answer(question, context_blocks)
    elif settings.openai_api_key:
        answer, model_used = _openai_answer(question, context_blocks)
    else:
        answer = _extractive_answer(chunks, question)
        model_used = "extractive"

    confidence = _confidence_from_sources(chunks)
    explanation = _explanation(chunks)

    sources = [
        SourcePassage(
            chunk_id=c.chunk_id,
            document_id=c.document_id,
            venue_id=c.venue_id,
            document_title=c.document_title,
            excerpt=_short_excerpt(c.content),
            semantic_score=c.semantic_score,
            keyword_score=c.keyword_score,
            combined_score=c.combined_score,
            rank=i + 1,
        )
        for i, c in enumerate(chunks)
    ]

    log = QueryLog(
        question=question,
        venue_id_filter=venue_id,
        answer=answer,
        confidence=confidence,
        model_used=model_used,
        source_chunk_ids=[str(s.chunk_id) for s in sources],
    )
    db.add(log)
    db.commit()

    retrieval_meta: dict[str, Any] = {
        "embedding_model": settings.embedding_model_name,
        "hybrid_semantic_weight": settings.hybrid_semantic_weight,
        "top_k": len(sources),
        "query_log_id": str(log.id),
    }

    return QueryResponse(
        answer=answer,
        confidence=confidence,
        explanation=explanation,
        sources=sources,
        answer_model=model_used,
        retrieval=retrieval_meta,
    )


def _short_excerpt(text: str, limit: int = 320) -> str:
    t = re.sub(r"\s+", " ", text.strip())
    if len(t) <= limit:
        return t
    return t[: limit - 1] + "…"

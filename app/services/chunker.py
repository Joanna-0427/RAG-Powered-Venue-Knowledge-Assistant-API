import re
from dataclasses import dataclass


@dataclass(frozen=True)
class TextChunk:
    index: int
    text: str


def split_into_chunks(
    text: str, *, max_chars: int, overlap_chars: int
) -> list[TextChunk]:
    """Split text into overlapping chunks with sentence-aware window cuts."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [TextChunk(index=0, text=cleaned)]

    chunks: list[TextChunk] = []
    i = 0
    chunk_idx = 0
    while i < len(cleaned):
        end = min(i + max_chars, len(cleaned))
        segment = cleaned[i:end]
        if end < len(cleaned):
            cut = _best_cut(segment)
            segment = segment[:cut].rstrip()
        if segment:
            chunks.append(TextChunk(index=chunk_idx, text=segment))
            chunk_idx += 1
        step = max(1, len(segment) - overlap_chars)
        i += step
    return chunks


def _best_cut(segment: str) -> int:
    """Prefer cutting at last sentence end within segment."""
    for sep in (". ", ".\n", "? ", "! ", "\n"):
        pos = segment.rfind(sep)
        if pos > int(len(segment) * 0.35):
            return pos + len(sep)
    # fall back: avoid breaking mid-word if possible
    space = segment.rfind(" ")
    if space > int(len(segment) * 0.5):
        return space
    return len(segment)

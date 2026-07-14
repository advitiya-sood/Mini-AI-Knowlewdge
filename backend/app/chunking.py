from __future__ import annotations

import re

# RAG chunking parameters: balance detail with prompt size
CHUNK_SIZE = 900
CHUNK_OVERLAP = 150


def chunk_text(text: str) -> list[str]:
    """Split text near paragraph/sentence boundaries with a small context overlap.
    
    Normalizes whitespaces, checks if text fits within a single chunk, and iterates 
    through to find natural sentence ('. ') or word (' ') breaks before dividing.
    """
    # Normalize multiple whitespace characters and newlines into a single space
    normalized = re.sub(r"\s+", " ", text).strip()
    if len(normalized) <= CHUNK_SIZE:
        return [normalized] if normalized else []

    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        end = min(start + CHUNK_SIZE, len(normalized))
        
        # If we aren't at the end of the text, try to find a clean punctuation or word break
        if end < len(normalized):
            # Prioritize sentence boundary ('. ') then word boundary (' ')
            boundary = max(normalized.rfind(". ", start, end), normalized.rfind(" ", start, end))
            # Only use the boundary if it doesn't shrink the chunk size too much (i.e. not in first half)
            if boundary > start + CHUNK_SIZE // 2:
                end = boundary + 1
        
        chunks.append(normalized[start:end].strip())
        
        # Exit condition if we've reached the end of the string
        if end == len(normalized):
            break
        # Shift start point back by overlap size, keeping progress forward
        start = max(end - CHUNK_OVERLAP, start + 1)
    return chunks


from __future__ import annotations

import hashlib
import json
import math
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from .config import Settings

VECTOR_DIMENSIONS = 256


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9_'-]{2,}", text.lower())


def _hashed_embedding(text: str) -> list[float]:
    vector = [0.0] * VECTOR_DIMENSIONS
    for token in _tokens(text):
        digest = hashlib.sha256(token.encode()).digest()
        index = int.from_bytes(digest[:2], "big") % VECTOR_DIMENSIONS
        vector[index] += 1 if digest[2] % 2 else -1
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def _openai_request(api_base: str, path: str, payload: dict, api_key: str) -> dict:
    # We include a browser-like User-Agent and OpenRouter metadata headers (HTTP-Referer, X-Title).
    # This is critical because OpenRouter relies on Cloudflare protection, which blocks python's
    # default urllib User-Agent (Python-urllib/x.y) with a 403 Forbidden (Error 1010).
    request = urllib.request.Request(
        f"{api_base.rstrip('/')}/{path}",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "HTTP-Referer": "http://localhost:5173",
            "X-Title": "AI Knowledge Inbox",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # nosec B310: fixed OpenAI endpoint
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"OpenAI request failed ({error.code}): {details}") from error


def embed(texts: list[str], settings: Settings) -> tuple[list[list[float]], str]:
    if not settings.openai_api_key:
        return [_hashed_embedding(text) for text in texts], "local"
    response = _openai_request(
        settings.openai_api_base,
        "embeddings",
        {"model": settings.embedding_model, "input": texts},
        settings.openai_api_key,
    )
    return [row["embedding"] for row in response["data"]], "openai"


def cosine_similarity(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right))


@dataclass
class RetrievedChunk:
    item_id: int
    title: str
    source_type: str
    source_url: str | None
    content: str
    score: float


def answer_question(question: str, results: list[RetrievedChunk], settings: Settings) -> tuple[str, str]:
    if not results:
        return "I could not find saved content relevant to that question.", "local"
    if not settings.openai_api_key:
        excerpts = " ".join(result.content for result in results[:2])
        return f"Based on your saved content: {excerpts[:900]}", "local"

    context = "\n\n".join(
        f"[Source {index + 1}: {result.title}]\n{result.content}"
        for index, result in enumerate(results)
    )
    prompt = (
        "Answer only from the supplied sources. If they do not answer the question, say so. "
        "Be concise and cite supporting source numbers like [Source 1].\n\n"
        f"Question: {question}\n\nSources:\n{context}"
    )
    response = _openai_request(
        settings.openai_api_base,
        "responses",
        {"model": settings.response_model, "input": prompt},
        settings.openai_api_key,
    )
    # The OpenAI Responses API returns the model response at the root level ('output_text').
    # However, OpenRouter's implementation of the Responses API nests the response inside the
    # 'output' list. We check both so that the application works seamlessly with either provider.
    answer = response.get("output_text")
    if not answer and "output" in response and isinstance(response["output"], list):
        text_parts = []
        for item in response["output"]:
            if isinstance(item, dict) and item.get("type") == "message" and "content" in item:
                for content_item in item["content"]:
                    if isinstance(content_item, dict) and content_item.get("type") == "output_text" and "text" in content_item:
                        text_parts.append(content_item["text"])
        if text_parts:
            answer = "".join(text_parts)
    return answer or "I could not generate an answer.", "openai"

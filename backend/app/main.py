from __future__ import annotations

import json
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .chunking import chunk_text
from .config import get_settings
from .database import connection, initialize_database
from .fetcher import fetch_page
from .logging import configure_logging, log_event
from .retrieval import RetrievedChunk, answer_question, cosine_similarity, embed
from .schemas import Citation, IngestRequest, IngestResponse, ItemResponse, QueryRequest, QueryResponse, SourceType

# Load global configuration settings
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Lifecycle manager to configure logs and initialize the SQLite database on startup."""
    configure_logging()
    initialize_database(settings.database_path)
    log_event("app_started", database=settings.database_path, ai_configured=bool(settings.openai_api_key))
    yield


# FastAPI Application instance
app = FastAPI(title="AI Knowledge Inbox", version="1.0.0", lifespan=lifespan)

# Allow CORS requests from standard React local server (Vite dev server)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


def _item_response(row: sqlite3.Row) -> ItemResponse:
    """Helper to convert database row objects into strongly-typed Pydantic model response envelopes."""
    return ItemResponse(
        id=row["id"], title=row["title"], source_type=row["source_type"], source_url=row["source_url"],
        created_at=datetime.fromisoformat(row["created_at"]), content_preview=row["raw_content"][:180], chunk_count=row["chunk_count"],
    )


@app.post("/api/ingest", response_model=IngestResponse, status_code=201)
def ingest(request: IngestRequest) -> IngestResponse:
    """HTTP POST Route to index notes or fetch and index URLs.
    
    1. Fetches content if URL or processes note text.
    2. Segments text into RAG chunks.
    3. Requests vector embeddings from OpenAI/OpenRouter (or deterministic hashes if no key).
    4. Saves documents, chunks, and embeddings into the SQLite database.
    """
    try:
        if request.type == SourceType.url:
            fetched_title, raw_content = fetch_page(request.content)
            title, source_url = request.title or fetched_title, request.content
        else:
            raw_content, title, source_url = request.content, request.title or "Untitled note", None
        chunks = chunk_text(raw_content)
        if not chunks:
            raise ValueError("No text could be extracted from this content.")
        vectors, embedding_mode = embed(chunks, settings)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except RuntimeError as error:
        log_event("ingest_ai_error", error=str(error))
        raise HTTPException(status_code=502, detail="Embedding provider failed. Please try again.") from error

    # Save to SQLite in one database transaction
    with connection(settings.database_path) as db:
        cursor = db.execute(
            "INSERT INTO items (title, source_type, source_url, raw_content) VALUES (?, ?, ?, ?)",
            (title, request.type.value, source_url, raw_content),
        )
        item_id = cursor.lastrowid
        db.executemany(
            "INSERT INTO chunks (item_id, position, content, embedding_json) VALUES (?, ?, ?, ?)",
            [(item_id, position, text, json.dumps(vector)) for position, (text, vector) in enumerate(zip(chunks, vectors))],
        )
        row = db.execute(
            "SELECT items.*, COUNT(chunks.id) AS chunk_count FROM items LEFT JOIN chunks ON chunks.item_id = items.id WHERE items.id = ? GROUP BY items.id",
            (item_id,),
        ).fetchone()
    log_event("content_ingested", item_id=item_id, source_type=request.type.value, chunks=len(chunks), embedding_mode=embedding_mode)
    return IngestResponse(item=_item_response(row))


@app.get("/api/items", response_model=list[ItemResponse])
def list_items() -> list[ItemResponse]:
    """HTTP GET Route returning all indexed inbox documents ordered newest-first."""
    with connection(settings.database_path) as db:
        rows = db.execute(
            "SELECT items.*, COUNT(chunks.id) AS chunk_count FROM items LEFT JOIN chunks ON chunks.item_id = items.id GROUP BY items.id ORDER BY items.created_at DESC, items.id DESC"
        ).fetchall()
    return [_item_response(row) for row in rows]


@app.post("/api/query", response_model=QueryResponse)
def query(request: QueryRequest) -> QueryResponse:
    """HTTP POST Route executing semantic search retrieval over saved knowledge and returning a grounded answer.
    
    1. Embeds query search terms.
    2. Performs full-scan cosine similarity matching in Python over SQLite vectors.
    3. Retrieves top K matches.
    4. Passes chunks to OpenAI/OpenRouter Responses API to synthesize the final citation-grounded answer.
    """
    try:
        query_vector, embedding_mode = embed([request.question], settings)
    except RuntimeError as error:
        log_event("query_embedding_error", error=str(error))
        raise HTTPException(status_code=502, detail="Embedding provider failed. Please try again.") from error
    
    with connection(settings.database_path) as db:
        rows = db.execute(
            "SELECT chunks.content, chunks.embedding_json, items.id AS item_id, items.title, items.source_type, items.source_url FROM chunks JOIN items ON items.id = chunks.item_id"
        ).fetchall()
        
    # Calculate similarity and rank chunks in application code
    retrieved = sorted(
        [RetrievedChunk(item_id=row["item_id"], title=row["title"], source_type=row["source_type"], source_url=row["source_url"], content=row["content"], score=cosine_similarity(query_vector[0], json.loads(row["embedding_json"]))) for row in rows],
        key=lambda result: result.score,
        reverse=True,
    )[:request.top_k]
    
    try:
        answer, answer_mode = answer_question(request.question, retrieved, settings)
    except RuntimeError as error:
        log_event("query_answer_error", error=str(error))
        raise HTTPException(status_code=502, detail="Answer provider failed. Please try again.") from error
        
    citations = [Citation(item_id=result.item_id, title=result.title, source_type=result.source_type, source_url=result.source_url, snippet=result.content[:280], score=round(result.score, 3)) for result in retrieved]
    mode = "openai" if embedding_mode == answer_mode == "openai" else "local-fallback"
    log_event("question_answered", results=len(citations), mode=mode)
    return QueryResponse(answer=answer, citations=citations, mode=mode)


# AI Knowledge Inbox - Complete Documentation

## 1. Overview

AI Knowledge Inbox is a single-user RAG (Retrieval-Augmented Generation) web app. It allows a user to save plain-text notes or public web pages, then ask questions over that saved knowledge.

The project was intentionally scoped for the interview assignment:

- No authentication or multi-user tenancy.
- Clear separation between the React frontend, FastAPI API, persistence, retrieval, and answer generation.
- SQLite and local files for simple local development.
- OpenAI support when an API key is available, with a local fallback so the project can still be demonstrated without a key.

## 2. Features

| Feature | What it does |
| --- | --- |
| Save notes | Stores typed or pasted text with an optional title. |
| Save URLs | Fetches a public HTML/plain-text page on the server and extracts readable text. |
| List items | Shows previously indexed notes/pages with a preview and chunk count. |
| Ask questions | Retrieves relevant chunks, generates an answer, and shows the supporting snippets. |
| Source citations | Returns item title, URL, relevance score, and the source snippet used for each answer. |
| Local mode | Uses deterministic hashed vectors and extractive answers when no OpenAI key is configured. |
| OpenAI mode | Uses OpenAI embeddings plus the Responses API when `OPENAI_API_KEY` is set. |

## 3. Technology Stack

| Layer | Technology | Reason |
| --- | --- | --- |
| UI | React 18, TypeScript, Vite | Fast local development and typed UI state. |
| API | FastAPI | Request validation, predictable response models, and auto-generated API documentation. |
| Database | SQLite | Zero infrastructure for a small single-user assignment. |
| Retrieval | Serialized vectors in SQLite + cosine similarity | Transparent and easy to inspect. |
| Generation | OpenAI / OpenRouter Responses API | Produces grounded natural-language answers. |

## 4. Project Structure

```text
ai-knowledge-inbox/
├── backend/
│   ├── .env.example          # API-key template
│   ├── requirements.txt      # Python dependencies
│   └── app/
│       ├── main.py           # HTTP routes and orchestration
│       ├── schemas.py        # Request/response validation models
│       ├── config.py         # Environment settings
│       ├── database.py       # SQLite schema and connection lifecycle
│       ├── chunking.py       # Text chunking strategy
│       ├── fetcher.py        # Safe server-side URL fetching
│       ├── retrieval.py      # Embeddings, ranking, and answer generation
│       └── logging.py        # Structured JSON logs
├── frontend/
│   ├── src/
│   │   ├── App.tsx           # Main application UI and state
│   │   ├── api.ts            # Typed API client
│   │   ├── main.tsx          # React entry point
│   │   └── styles.css        # Responsive visual styling
│   ├── vite.config.ts        # Dev proxy: /api -> 127.0.0.1:8000
│   └── package.json          # Frontend scripts/dependencies
├── data/
│   └── knowledge_inbox.sqlite3  # Created automatically at runtime
├── README.md
└── DOCUMENTATION.md
```

## 5. Running the Application

### Prerequisites

- Python 3.10+ (Python 3.14 is supported)
- Node.js 18+
- npm
- Optional: an OpenAI API key

### Backend

Open a terminal:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

The API starts at `http://127.0.0.1:8000`. Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

### Frontend

Open a **second** terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Keep both terminals running. Vite forwards frontend `/api/*` requests to `http://127.0.0.1:8000`.

### OpenAI or OpenRouter configuration

Edit `backend/.env`:

```env
# For OpenAI
OPENAI_API_KEY=your_openai_key
OPENAI_API_BASE=https://api.openai.com/v1
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_RESPONSE_MODEL=gpt-4o-mini

# For OpenRouter (Alternative)
OPENAI_API_KEY=your_openrouter_key
OPENAI_API_BASE=https://openrouter.ai/api/v1
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_RESPONSE_MODEL=gpt-4o-mini
```

Restart the backend after changing `.env`. Do not commit `.env`.

## 6. End-to-End Flow

```mermaid
flowchart LR
    UI[React UI] -->|POST /api/ingest| API[FastAPI]
    API --> Fetcher[URL fetcher for URLs]
    API --> Chunker[Chunk text]
    Chunker --> Embedder[Create embeddings]
    Embedder --> DB[(SQLite: items + chunks + vectors)]
    UI -->|POST /api/query| API
    API --> Search[Embed question + cosine rank]
    DB --> Search
    Search --> LLM[OpenAI or local fallback]
    LLM -->|answer + citations| UI
```

### 6.1 Note ingestion flow

1. The user selects **Note**, enters content and an optional title, then presses **Save to inbox**.
2. React calls `POST /api/ingest` with `type: "note"`.
3. FastAPI validates length and content through Pydantic.
4. `chunk_text()` splits the text into overlapping chunks.
5. Each chunk is embedded.
6. The item and its chunks/vectors are stored in SQLite in one transaction.
7. The API returns the created item and the UI adds it to the list.

### 6.2 URL ingestion flow

1. The user selects **URL**, enters a public `http` or `https` address, and presses **Save to inbox**.
2. The server validates the URL before fetching it.
3. The fetcher resolves the host and rejects non-global addresses, including loopback and private-network addresses.
4. Redirects are rejected to prevent a public URL from redirecting to an internal host.
5. It accepts HTML or plain text only, extracts readable page text, then continues with the normal chunking/indexing process.

### 6.3 Question-answering flow

1. The user submits a question with **Ask question**.
2. The API embeds the question using the same mode used for the knowledge base.
3. It calculates cosine similarity between the question vector and every stored chunk vector.
4. The highest-scoring `top_k` chunks (default 4) become the retrieved context.
5. In OpenAI mode, the API instructs the model to answer only from that context and cite source numbers.
6. The response returns the answer plus citation records. The UI renders the answer and source snippets.

## 7. Chunking and Retrieval Choices

### Chunking strategy

- Chunk size: **900 characters**
- Overlap: **150 characters**
- Preference: split near sentence/word boundaries where possible

This preserves enough nearby context for an answer while preventing huge prompts and overly broad retrieval. At larger scale, use token-aware chunking, document-specific chunking rules, and metadata-aware retrieval.

### Vector store choice

Vectors are serialized as JSON in SQLite. This is simple, inspectable, and appropriate for a small personal inbox. Querying scans all chunks and ranks them in application code.

This will become slow as data grows. A production design would use a vector database or PostgreSQL with pgvector, approximate nearest-neighbor indexing, per-user filters, and background indexing.

## 8. AI Modes

### OpenAI / OpenRouter mode

Enabled when `OPENAI_API_KEY` is non-empty.

- **Embeddings:** `text-embedding-3-small` by default
- **Answer model:** `gpt-4o-mini` by default
- **Answer rule:** Use only supplied chunks; state if the sources do not answer the question.
- **Provider-specific handling:**
  - **OpenAI:** Uses standard API headers and direct root-level `output_text` parsing.
  - **OpenRouter:** Uses the OpenRouter Responses API (Beta). Requests include browser-like headers (`User-Agent`, `HTTP-Referer`, `X-Title`) to bypass Cloudflare protection filters. The backend parses responses from the nested `output` content structure robustly since OpenRouter does not expose `output_text` at the root.

### Local fallback mode

Enabled when no API key is configured.

- Embeddings: deterministic 256-dimensional token-hash vectors
- Answer: concatenated relevant excerpts

This makes the project demoable offline, but it is not a replacement for real semantic embeddings or an LLM. For the assignment demonstration, configure OpenAI mode if possible.

## 9. API Reference

### `POST /api/ingest`

Creates and indexes a note or URL.

Request:

```json
{
  "type": "note",
  "content": "SQLite is a lightweight database for single-user applications.",
  "title": "Database note"
}
```

For URLs, set `type` to `"url"` and put the URL in `content`.

Success response (`201 Created`):

```json
{
  "item": {
    "id": 1,
    "title": "Database note",
    "source_type": "note",
    "source_url": null,
    "created_at": "2026-07-14T10:00:00",
    "content_preview": "SQLite is a lightweight database...",
    "chunk_count": 1
  }
}
```

Common errors:

- `422`: Invalid or blank content, unsupported URL, private URL, or unreadable page.
- `502`: The configured embedding provider failed.

### `GET /api/items`

Returns all saved items, newest first.

Success response (`200 OK`):

```json
[
  {
    "id": 1,
    "title": "Database note",
    "source_type": "note",
    "source_url": null,
    "created_at": "2026-07-14T10:00:00",
    "content_preview": "SQLite is a lightweight database...",
    "chunk_count": 1
  }
]
```

### `POST /api/query`

Retrieves relevant chunks and creates a grounded answer.

Request:

```json
{
  "question": "What database works well for a single-user app?",
  "top_k": 4
}
```

Success response (`200 OK`):

```json
{
  "answer": "SQLite is a lightweight database suitable for a single-user application. [Source 1]",
  "mode": "openai",
  "citations": [
    {
      "item_id": 1,
      "title": "Database note",
      "source_type": "note",
      "source_url": null,
      "snippet": "SQLite is a lightweight database for single-user applications.",
      "score": 0.81
    }
  ]
}
```

`mode` is either `"openai"` or `"local-fallback"`.

## 10. Database Model

### `items`

| Column | Meaning |
| --- | --- |
| `id` | SQLite primary key |
| `title` | User-supplied or extracted title |
| `source_type` | `note` or `url` |
| `source_url` | Original URL, if relevant |
| `raw_content` | Full saved text |
| `created_at` | Ingestion time |

### `chunks`

| Column | Meaning |
| --- | --- |
| `id` | SQLite primary key |
| `item_id` | Parent item reference |
| `position` | Chunk order within the item |
| `content` | Chunk text |
| `embedding_json` | Serialized vector |

## 11. Validation, Errors, and Observability

- Pydantic validates request type, blank values, field lengths, question length, and `top_k` range.
- Expected bad input returns `422`; provider outages return `502`; unexpected framework errors return `500`.
- Structured JSON events are written at startup, ingestion, provider failures, and question answering.
- Useful log events include `app_started`, `content_ingested`, `question_answered`, `ingest_ai_error`, and `query_answer_error`.

## 12. Security Notes

- URL ingestion permits only `http` and `https`.
- It blocks private, loopback, and non-global addresses before connecting.
- It rejects redirects and only accepts HTML/plain-text responses.
- The app has no authentication because the assignment specifies a single-user, no-auth scope.
- API keys belong only in `backend/.env`; this file is ignored by Git.

For production, add authentication, authorization, rate limits, request-size controls, an egress proxy, malware/content scanning, audit logs, and more comprehensive SSRF defenses.

## 13. Production Evolution

| Current design | Production evolution |
| --- | --- |
| Synchronous URL fetch/index | Background job queue with status updates and retries |
| SQLite full scan | pgvector, Qdrant, Pinecone, or another indexed vector store |
| No auth | User accounts, tenant boundaries, and row-level access control |
| In-process answer request | Timeouts, rate limiting, retries, tracing, and provider fallbacks |
| Simple chunks | Token-aware semantic chunks, metadata filters, and reranking |
| Local files | Container deployment, managed database, backups, monitoring |

## 14. Troubleshooting

### Frontend shows `ECONNREFUSED` for `/api/*`

The backend is not running, or Vite was not restarted after a configuration change.

```powershell
# Terminal 1
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Terminal 2
cd frontend
npm run dev
```

The Vite proxy target is `127.0.0.1:8000` to avoid Windows resolving `localhost` to IPv6 (`::1`).

### `ModuleNotFoundError: pydantic_core._pydantic_core`

The virtual environment contains a Pydantic binary for another Python version. Recreate or reinstall dependencies using the active interpreter:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade --force-reinstall -r requirements.txt
```

### The answer says `Local mode`

This is expected when `OPENAI_API_KEY` is missing. Copy `.env.example` to `.env`, set the key, and restart the backend.

### URL ingestion fails

The page may be private, require a login, redirect, return a non-HTML/non-text file, or block automated requests. Try a public static page.

## 15. Demo Script

1. Start backend and frontend.
2. Add a note: “SQLite is a lightweight relational database suited to single-user apps.”
3. Add a second note: “Semantic chunking balances context quality with retrieval precision.”
4. Ask: “Which database is suitable for a single user?”
5. Show the answer and its source card.
6. Explain the architecture, local-vs-OpenAI mode, SQLite tradeoff, URL SSRF protection, and production evolution.


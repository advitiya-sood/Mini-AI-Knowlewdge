# AI Knowledge Inbox

A minimal, production-minded RAG application for saving notes or web pages and asking questions over them.

## Stack

- **Frontend:** React + TypeScript + Vite
- **Backend:** FastAPI + SQLite
- **AI:** OpenAI-compatible responses and `text-embedding-3-small` when `OPENAI_API_KEY` is set
- **Provider:** configurable via `OPENAI_API_BASE`, so you can use OpenRouter (`https://openrouter.ai/api/v1`) or OpenAI (`https://api.openai.com/v1`).
- **Fallback:** deterministic hashed-vector retrieval and an extractive answer, so the app remains usable locally without credentials.

## Run locally

### 1. Backend Setup

Open a terminal window:

```bash
# Navigate to backend directory
cd backend

# Create virtual environment
python -m venv .venv

# Activate virtual environment
# On Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# On Linux/macOS/Git Bash:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Create your .env file
copy .env.example .env   # (or use 'cp' on Linux/macOS)
```

Configure your `.env` file to use OpenRouter or OpenAI (see details in the Configuration section below).

Start the backend:
```bash
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend Setup

Open a second terminal window:

```bash
# Navigate to frontend directory
cd frontend

# Install Node dependencies
npm install

# Start Vite dev server
npm run dev
```

Open your browser to the URL printed by Vite (normally `http://localhost:5173`). The frontend will proxy `/api` calls to the backend on `http://localhost:8000`.

## Configuration

Edit `backend/.env` to configure your preferred AI provider:

### OpenRouter (Default / Recommended)
To run using OpenRouter:
```env
OPENAI_API_KEY=your_openrouter_api_key  # Must start with sk-or-v1-
OPENAI_API_BASE=https://openrouter.ai/api/v1
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_RESPONSE_MODEL=gpt-4o-mini
```

### OpenAI
To run using standard OpenAI:
```env
OPENAI_API_KEY=your_openai_api_key
OPENAI_API_BASE=https://api.openai.com/v1
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
OPENAI_RESPONSE_MODEL=gpt-4o-mini
```

## API

`POST /api/ingest`

```json
{ "type": "note", "content": "Postgres supports full-text search.", "title": "Database note" }
```

For a URL, pass `"type": "url"` and the URL in `content`.

`GET /api/items`

`POST /api/query`

```json
{ "question": "What supports full-text search?", "top_k": 4 }
```

## Design Decisions & Tradeoffs

### 1. OpenRouter Integration
- **Decision:** Integrated OpenRouter (`https://openrouter.ai/api/v1`) as a first-class alternative to OpenAI.
- **Tradeoff:** OpenRouter enables access to dozens of cost-efficient open-source LLMs through a single endpoint. However, it implements a beta version of OpenAI's new Responses API which lacks certain root-level convenience fields (e.g., `output_text`). We resolved this by building a custom, fallback parser inside `retrieval.py` to extract text from nested arrays, keeping dependencies lightweight.

### 2. Cloudflare Bot Bypass (User-Agent Spoofing)
- **Decision:** Injected standard browser-like headers (`User-Agent: Mozilla/5.0`, `HTTP-Referer`, and `X-Title`) to backend request headers.
- **Tradeoff:** OpenRouter uses Cloudflare protection which bans requests identifying as python's default `urllib` client with a `403 (Error 1010)`. Spoofing headers is a simple, zero-dependency fix to preserve a lightweight runtime. At production scale, using a proper HTTP client library like `httpx` or `requests` with standard rotating user-agents would be safer and more robust.

### 3. Chunking & Overlap Strategy
- **Decision:** Segment documents into 900-character chunks with a 150-character overlap.
- **Tradeoff:** This maximizes retrieval precision and prevents prompt context overflow, but can break complex context boundaries that span across chunks.

### 4. Database & Vector Store
- **Decision:** SQLite serialized JSON strings store chunk vectors.
- **Tradeoff:** Zero setup and extremely simple inspection make it perfect for single-user scenarios. However, calculating cosine similarity on-the-fly in Python requires a full scan of all chunks and does not scale to high volumes. A production application should use dedicated vector databases (e.g. pgvector, Qdrant).

### 5. URL Fetching & SSRF Protections
- **Decision:** URL ingestion restricts requests to public IPv4 spaces, blocks private/local network ranges, and disables redirects.
- **Tradeoff:** Eliminates Server-Side Request Forgery (SSRF) risk, but means users cannot save internal wiki pages, local developer files, or links that rely on redirections.


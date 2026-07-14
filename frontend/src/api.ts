/**
 * Types representing items stored in the database.
 * An item can either be a typed note or a parsed webpage URL.
 */
export type Item = {
  id: number;
  title: string;
  source_type: "note" | "url";
  source_url: string | null;
  created_at: string;
  content_preview: string;
  chunk_count: number;
};

/**
 * Representation of a retrieved text chunk used as context/citation for a generated answer.
 * Includes relevance score calculated via cosine similarity.
 */
export type Citation = {
  item_id: number;
  title: string;
  source_type: "note" | "url";
  source_url: string | null;
  snippet: string;
  score: number;
};

/**
 * The response returned from the backend after a user queries their inbox.
 * Includes the answer string, relevant source citations, and the model retrieval mode (e.g. 'openai' or 'local-fallback').
 */
export type QueryResult = {
  answer: string;
  citations: Citation[];
  mode: string;
};

/**
 * Generic helper wrapper to execute fetch requests to the backend API.
 * Automatically parses JSON responses and handles HTTP error details returned by FastAPI.
 */
async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    // Backend errors are typically returned in a FastAPI { "detail": "message" } schema.
    throw new Error(body.detail || "Something went wrong. Please try again.");
  }
  return response.json() as Promise<T>;
}

// Fetch all saved knowledge items (notes and URLs) sorted by ingestion date
export const getItems = () => request<Item[]>("/api/items");

// Index new note text or web page URL
export const ingest = (payload: { type: "note" | "url"; content: string; title?: string }) =>
  request<{ item: Item }>("/api/ingest", {
    method: "POST",
    body: JSON.stringify(payload),
  });

// Query the inbox database using semantic vector retrieval and generate a grounded answer
export const query = (question: string) =>
  request<QueryResult>("/api/query", {
    method: "POST",
    body: JSON.stringify({ question }),
  });


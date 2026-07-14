import { FormEvent, useEffect, useState } from "react";
import { getItems, ingest, Item, query, QueryResult } from "./api";

/**
 * Utility helper to safely format errors caught in try/catch blocks into readable strings.
 */
function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

export default function App() {
  // State variables for application data and tracking
  const [items, setItems] = useState<Item[]>([]); // List of all saved knowledge base items
  const [type, setType] = useState<"note" | "url">("note"); // Ingest tab selector: text note vs webpage url
  const [title, setTitle] = useState(""); // Input note/url title
  const [content, setContent] = useState(""); // Input note content or url link
  const [question, setQuestion] = useState(""); // Input search query/question
  const [answer, setAnswer] = useState<QueryResult | null>(null); // Answer response from backend
  const [busy, setBusy] = useState<"ingest" | "query" | null>(null); // Triggers loading spinner/disabled states
  const [error, setError] = useState(""); // Top-level alert message string

  // Fetch already saved items from the backend database when the app mounts
  useEffect(() => {
    getItems()
      .then(setItems)
      .catch((e) => setError(errorMessage(e)));
  }, []);

  /**
   * Submits a new plain-text note or public web URL to be processed and indexed.
   */
  async function submitIngest(event: FormEvent) {
    event.preventDefault();
    setError("");
    setBusy("ingest");
    try {
      // Ingest payload includes type and content, with an optional title if filled
      const { item } = await ingest({
        type,
        content,
        ...(title.trim() ? { title: title.trim() } : {}),
      });
      // Prepend the new item to the top of the local items list
      setItems((current) => [item, ...current]);
      setContent("");
      setTitle("");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  /**
   * Queries the database using semantic search and displays the retrieved answer/citations.
   */
  async function submitQuery(event: FormEvent) {
    event.preventDefault();
    setError("");
    setBusy("query");
    try {
      const response = await query(question);
      setAnswer(response);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  return (
    <main className="shell">
      {/* Page Header */}
      <header>
        <p className="eyebrow">Personal RAG workspace</p>
        <h1>AI Knowledge Inbox</h1>
        <p>Save a thought or page, then ask questions across your saved context.</p>
      </header>

      {/* Global error alert */}
      {error && <div role="alert" className="error">{error}</div>}

      <section className="grid">
        {/* Panel 1: Ingestion Form (Add to Inbox) */}
        <form className="card" onSubmit={submitIngest}>
          <h2>Add to inbox</h2>
          <div className="tabs">
            <button
              type="button"
              className={type === "note" ? "active" : ""}
              onClick={() => setType("note")}
            >
              Note
            </button>
            <button
              type="button"
              className={type === "url" ? "active" : ""}
              onClick={() => setType("url")}
            >
              URL
            </button>
          </div>

          <label>
            Title
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={type === "note" ? "Optional note title" : "Optional page title"}
            />
          </label>

          <label>
            {type === "note" ? "Note" : "Public URL"}
            {type === "note" ? (
              <textarea
                required
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="Paste a useful idea, meeting note, or reference..."
              />
            ) : (
              <input
                required
                type="url"
                value={content}
                onChange={(e) => setContent(e.target.value)}
                placeholder="https://example.com/article"
              />
            )}
          </label>

          <button className="primary" disabled={busy === "ingest"}>
            {busy === "ingest" ? "Saving..." : "Save to inbox"}
          </button>
        </form>

        {/* Panel 2: Retrieval Form (Ask your Inbox) */}
        <form className="card query-card" onSubmit={submitQuery}>
          <h2>Ask your inbox</h2>
          <p className="muted">Answers include the chunks used as evidence.</p>
          <label>
            Question
            <textarea
              required
              minLength={3}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="What did I save about...?"
            />
          </label>
          <button className="primary" disabled={busy === "query"}>
            {busy === "query" ? "Searching..." : "Ask question"}
          </button>

          {/* Render generated answers and citations dynamically */}
          {answer && (
            <article className="answer">
              <div className="answer-heading">
                <h3>Answer</h3>
                {/* Badge showing if answer came from LLM (AI) or Local Fallback */}
                <span>{answer.mode === "openai" ? "AI" : "Local mode"}</span>
              </div>
              <p>{answer.answer}</p>
              <h3>Sources</h3>
              {answer.citations.map((citation, index) => (
                <div className="citation" key={`${citation.item_id}-${index}`}>
                  <strong>{citation.title}</strong>
                  {citation.source_url && (
                    <a href={citation.source_url} target="_blank" rel="noreferrer">
                      Open page
                    </a>
                  )}
                  <p>{citation.snippet}</p>
                </div>
              ))}
            </article>
          )}
        </form>
      </section>

      {/* Panel 3: List of all saved / indexed files */}
      <section className="items">
        <div>
          <h2>Saved items</h2>
          <p className="muted">
            {items.length} item{items.length === 1 ? "" : "s"} indexed
          </p>
        </div>
        {items.length === 0 ? (
          <p className="empty">Your inbox is empty. Add a note or a public URL to get started.</p>
        ) : (
          <div className="item-list">
            {items.map((item) => (
              <article className="item" key={item.id}>
                <div>
                  <span className="badge">{item.source_type}</span>
                  <h3>{item.title}</h3>
                </div>
                <p>
                  {item.content_preview}
                  {item.content_preview.length >= 180 ? "..." : ""}
                </p>
                <small>
                  {item.chunk_count} chunk{item.chunk_count === 1 ? "" : "s"} ·{" "}
                  {new Date(item.created_at).toLocaleString()}
                </small>
              </article>
            ))}
          </div>
        )}
      </section>
    </main>
  );
}


import { useEffect, useRef, useState } from "react";
import { askChat, translateNetworkError } from "../api.js";
import { MarkdownBlock } from "../views/RunDetail.jsx";

const STARTERS = [
  "Summarize this analysis",
  "What are the key findings?",
  "Are there any high-severity issues?",
  "What does the deliverable conclude?",
];

let messageSeq = 0;
function nextId() {
  messageSeq += 1;
  return `m${messageSeq}`;
}

export default function AskPanel({
  runId,
  activeTab,
  hasEvidence,
  onNavigateToEvidence,
}) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const composerRef = useRef(null);
  const endRef = useRef(null);

  useEffect(() => {
    if (open) {
      const id = window.setTimeout(() => composerRef.current?.focus(), 60);
      return () => window.clearTimeout(id);
    }
  }, [open]);

  useEffect(() => {
    if (open) endRef.current?.scrollIntoView({ block: "nearest" });
  }, [messages, loading, open]);

  function appendMessage(msg) {
    setMessages((prev) => [...prev, { id: nextId(), ...msg }]);
  }

  async function send(raw) {
    const text = String(raw ?? input ?? "").trim();
    if (!text || loading) return;

    setError(null);
    appendMessage({ role: "user", text });
    setInput("");
    setLoading(true);

    try {
      const data = await askChat(runId, text, activeTab || null);
      if (data && data.ai_available === false) {
        appendMessage({
          role: "assistant",
          kind: "unavailable",
          text: "",
          sources: [],
        });
      } else {
        appendMessage({
          role: "assistant",
          kind: "answer",
          text: data.answer || "_I couldn't produce an answer for that._",
          sources: Array.isArray(data.sources) ? data.sources : [],
        });
      }
    } catch (err) {
      appendMessage({
        role: "assistant",
        kind: "error",
        text: translateNetworkError(err),
        sources: [],
      });
    } finally {
      setLoading(false);
    }
  }

  function onComposerKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send(input);
    }
  }

  const starterPool = hasEvidence
    ? STARTERS
    : STARTERS.filter((s) => s !== "What are the key findings?");

  const empty = messages.length === 0;

  return (
    <>
      <button
        type="button"
        className="ask-launcher"
        aria-expanded={open}
        aria-controls="ask-panel"
        onClick={() => setOpen((v) => !v)}
      >
        <span className="ask-launcher-mark">✦</span>
        <span className="ask-launcher-label">Ask SuperDocs</span>
      </button>

      <div className={`ask-scrim ${open ? "open" : ""}`} onClick={() => setOpen(false)} />

      <aside
        id="ask-panel"
        className={`ask-drawer ${open ? "open" : ""}`}
        role="complementary"
        aria-label="Ask SuperDocs — ask questions about this analysis"
        onKeyDown={(e) => {
          if (e.key === "Escape") setOpen(false);
        }}
      >
        <div className="ask-header">
          <div className="ask-header-copy">
            <div className="ask-title">
              <span className="ask-title-mark">✦</span> Ask SuperDocs
            </div>
            <div className="ask-subtitle">
              Ask questions about this analysis. Answers are grounded in this
              run's documents and evidence.
            </div>
          </div>
          <button
            type="button"
            className="ask-close"
            aria-label="Close Ask SuperDocs"
            onClick={() => setOpen(false)}
          >
            ✕
          </button>
        </div>

        <div className="ask-body" tabIndex={-1}>
          {empty ? (
            <div className="ask-empty">
              <div className="ask-empty-icon">✦</div>
              <p>
                Ask about this analysis — its documents, evidence, findings, or
                deliverable.
              </p>
              <div className="ask-starters">
                {starterPool.map((s) => (
                  <button
                    key={s}
                    type="button"
                    className="ask-starter"
                    disabled={loading}
                    onClick={() => send(s)}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="ask-messages">
              {messages.map((m) => (
                <Message key={m.id} msg={m} onNavigate={onNavigateToEvidence} />
              ))}
              {loading && (
                <div className="ask-msg assistant">
                  <div className="ask-bubble ask-typing">
                    <span className="ask-typing-dot" />
                    <span className="ask-typing-dot" />
                    <span className="ask-typing-dot" />
                    <span className="sr-only">SuperDocs is thinking…</span>
                  </div>
                </div>
              )}
              <div ref={endRef} />
            </div>
          )}

          {error && (
            <div className="ask-error" role="status">
              {error}
            </div>
          )}
        </div>

        <div className="ask-composer">
          <textarea
            ref={composerRef}
            className="ask-input"
            rows={2}
            placeholder="Ask about this analysis… (Enter to send, Shift+Enter for a new line)"
            value={input}
            disabled={loading}
            aria-label="Question about this analysis"
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={onComposerKeyDown}
          />
          <button
            type="button"
            className="btn btn-primary ask-send"
            disabled={loading || !input.trim()}
            onClick={() => send()}
          >
            {loading ? "Thinking…" : "Send"}
          </button>
        </div>
      </aside>
    </>
  );
}

function Message({ msg, onNavigate }) {
  if (msg.role === "user") {
    return (
      <div className="ask-msg user">
        <div className="ask-bubble">{msg.text}</div>
      </div>
    );
  }

  if (msg.kind === "unavailable") {
    return (
      <div className="ask-msg assistant">
        <div className="ask-bubble ask-unavailable">
          <div className="ask-unavailable-icon">🌫</div>
          <div>
            <strong>AI assistance is currently unavailable.</strong>
            <p>
              A supervised AI provider isn't reachable right now, so I couldn't
              answer. Please try again shortly. Your analysis data is unchanged.
            </p>
          </div>
        </div>
      </div>
    );
  }

  if (msg.kind === "error") {
    return (
      <div className="ask-msg assistant">
        <div className="ask-bubble ask-error-bubble">
          <div className="ask-unavailable-icon">!</div>
          <div>
            <strong>Something went wrong.</strong>
            <p>{msg.text}</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="ask-msg assistant">
      <div className="ask-bubble ask-answer">
        <MarkdownBlock text={msg.text} />
        {Array.isArray(msg.sources) && msg.sources.length > 0 && (
          <div className="ask-sources">
            <div className="ask-sources-title">Sources</div>
            {msg.sources.map((src, i) => (
              <button
                key={`${src.evidence_id}-${i}`}
                type="button"
                className="ask-source"
                onClick={() => onNavigate && onNavigate()}
              >
                <span className="ask-source-claim">
                  {src.claim || "_Untitled evidence_"}
                </span>
                <span className="ask-source-excerpt">
                  “{src.excerpt || src.claim}”
                </span>
                <span className="ask-source-doc">
                  {src.document_name ||
                    (src.document_id ? `Document ${String(src.document_id).split("-")[0]}` : "Source")}
                </span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

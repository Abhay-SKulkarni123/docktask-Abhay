import { useRef, useState } from "react";
import { createRun, translateNetworkError, uploadDocument } from "../api.js";

const ALLOWED_TYPES = [
  "application/pdf",
  "text/plain",
  "text/markdown",
  "text/html",
  "application/json",
  "text/csv",
];

export default function Documents({ onOpenRun }) {
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const inputRef = useRef(null);

  const addFiles = (fileList) => {
    const incoming = Array.from(fileList || []);
    if (incoming.length === 0) return;

    const invalid = incoming.filter(
      (f) => !ALLOWED_TYPES.includes(f.type) && !/\.(txt|md|pdf|html|json|csv)$/i.test(f.name),
    );

    if (invalid.length === incoming.length) {
      setError("Please choose PDF, TXT, MD, HTML, CSV or JSON files.");
      return;
    }

    setError(null);
    setResult(null);
    setSelectedFiles((prev) => [...prev, ...incoming.filter((f) => !invalid.includes(f))]);
  };

  const startRun = async () => {
    if (selectedFiles.length === 0) {
      setError("Choose at least one document first.");
      return;
    }

    setUploading(true);
    setError(null);
    setResult(null);

    try {
      const run = await createRun();
      for (const file of selectedFiles) {
        await uploadDocument(run.id, file);
      }
      setResult(run);
      setSelectedFiles([]);
    } catch (err) {
      setError(translateNetworkError(err));
    } finally {
      setUploading(false);
    }
  };

  const totalSize = selectedFiles.reduce((sum, f) => sum + f.size, 0);

  return (
    <>
      <div className="page-heading">
        <h1>New analysis</h1>
        <p>
          Add the documents you want SuperDocs to analyze. They form a single
          run and are processed together.
        </p>
      </div>

      <div
        className="dropzone"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          addFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
      >
        <div className="dropzone-icon">↑</div>
        <strong>Drag documents here, or click to browse</strong>
        <span>PDF · TXT · MD · HTML · CSV · JSON</span>
      </div>

      <input
        ref={inputRef}
        className="file-input-hidden"
        type="file"
        multiple
        accept=".pdf,.txt,.md,.html,.csv,.json"
        onChange={(e) => {
          addFiles(e.target.files);
          e.target.value = "";
        }}
      />

      {error && (
        <div className="system-strip" style={{ marginTop: 16, color: "var(--danger)" }}>
          {error}
        </div>
      )}

      {selectedFiles.length > 0 && (
        <div className="panel" style={{ marginTop: 24 }}>
          <div className="panel-title">
            {selectedFiles.length} document{selectedFiles.length > 1 ? "s" : ""} ready
          </div>
          <div className="panel-desc">
            {formatSize(totalSize)} total · {selectedFiles.length} file
            {selectedFiles.length > 1 ? "s" : ""} selected
          </div>

          <ul className="doc-list">
            {selectedFiles.map((file) => (
              <li key={`${file.name}-${file.size}`} className="doc-row">
                <div className="doc-row-icon">▤</div>
                <div className="doc-row-body">
                  <div className="doc-row-name">{file.name}</div>
                  <div className="doc-row-meta">{formatSize(file.size)}</div>
                </div>
              </li>
            ))}
          </ul>

          <div style={{ display: "flex", gap: 10, marginTop: 20 }} className="review-gate-actions">
            <button
              className="btn btn-secondary"
              type="button"
              onClick={() => setSelectedFiles([])}
              disabled={uploading}
            >
              Clear
            </button>
            <button
              className="btn btn-primary btn-lg"
              type="button"
              onClick={startRun}
              disabled={uploading}
            >
              {uploading ? "Uploading…" : "Create analysis run"}
            </button>
          </div>
        </div>
      )}

      {result && (
        <div className="success-panel" style={{ marginTop: 24 }}>
          <div className="success-dot">✓</div>
          <div>
            <h3>Analysis run created</h3>
            <p>
              {selectedDocsLabel(result)}. Open it to process and review.
            </p>
          </div>
          <div className="spacer" />
          <button className="btn btn-success" type="button" onClick={() => onOpenRun(result.id)}>
            Open analysis →
          </button>
        </div>
      )}
    </>
  );
}

function selectedDocsLabel(result) {
  return `Run ${String(result.id).slice(0, 8)}… is ready for processing`;
}

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

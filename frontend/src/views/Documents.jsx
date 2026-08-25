import { useRef, useState } from "react";
import { createRun, uploadDocument } from "../api.js";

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
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <>
      <section className="section-heading">
        <div>
          <h2>Documents</h2>
          <p>Upload a set of related documents — they form one analysis run.</p>
        </div>

        <button
          className="primary-button"
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={uploading}
        >
          <span>+</span>
          Add documents
        </button>
      </section>

      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".pdf,.txt,.md,.html,.csv,.json"
        onChange={(e) => {
          addFiles(e.target.files);
          e.target.value = "";
        }}
        style={{ display: "none" }}
      />

      <section
        className="upload-dropzone large"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => {
          e.preventDefault();
          addFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        role="button"
        tabIndex={0}
      >
        <span className="upload-dropzone-icon">↑</span>

        <strong>Drag documents here, or click to browse</strong>

        <span>PDF · TXT · MD · HTML · CSV · JSON — one run per upload batch</span>
      </section>

      {error && <div className="inline-error">{error}</div>}

      {selectedFiles.length > 0 && (
        <section className="panel">
          <div className="panel-header">
            <h3>
              Ready to analyze — {selectedFiles.length} document
              {selectedFiles.length > 1 ? "s" : ""}
            </h3>

            <div className="panel-actions">
              <button
                className="secondary-button"
                type="button"
                onClick={() => setSelectedFiles([])}
                disabled={uploading}
              >
                Clear
              </button>

              <button
                className="primary-button"
                type="button"
                onClick={startRun}
                disabled={uploading}
              >
                {uploading ? "Uploading…" : `Start analysis run`}
              </button>
            </div>
          </div>

          <ul className="doc-list">
            {selectedFiles.map((file) => (
              <li key={`${file.name}-${file.size}`} className="doc-list-item">
                <span className="doc-list-name">{file.name}</span>

                <span className="doc-list-meta">
                  {(file.size / 1024).toFixed(1)} KB
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {result && (
        <section className="panel success-panel">
          <div className="success-icon">✓</div>

          <div>
            <h3>Run created</h3>

            <p>
              All documents uploaded to run{" "}
              <strong>{result.id.slice(0, 8)}…</strong>. Open it to process and
              review.
            </p>
          </div>

          <button
            className="primary-button"
            type="button"
            onClick={() => onOpenRun(result.id)}
          >
            Open run →
          </button>
        </section>
      )}
    </>
  );
}

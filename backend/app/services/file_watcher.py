"""
File watcher service for incremental document processing.

Watches a directory for new files. When a new file arrives, it:
1. Creates a Document record in the run
2. Extracts text from the file
3. Analyzes the document (LLM)
4. Extracts evidence
5. Updates the deliverable incrementally

This fulfills behavior 3: "New documents keep arriving into a watched
location. Each arrival produces a focused update to the deliverable,
not a rewrite."
"""

from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from pathlib import Path
from typing import Callable
from uuid import UUID

from sqlalchemy.orm import Session

from backend.app.models.document import Document
from backend.app.models.run import Run
from backend.app.services.extraction import extract_text
from backend.app.services.analysis import analyze_text
from backend.app.services.evidence_extraction import extract_evidence_from_document
from backend.app.services.deliverable_service import generate_deliverable
from backend.app.services.vector_store import VectorStore
from backend.app.services.conflict_service import detect_conflicts

logger = logging.getLogger(__name__)


class FileWatcher:
    """
    Watches a directory for new files and processes them into a run.

    Uses watchdog for file system events. Falls back to polling if
    watchdog is not available.
    """

    def __init__(
        self,
        db_factory: Callable[[], Session],
        watch_dir: str,
        run_id: UUID,
    ) -> None:
        self._db_factory = db_factory
        self._watch_dir = Path(watch_dir)
        self._run_id = run_id
        self._running = False
        self._thread: threading.Thread | None = None
        self._processed_files: set[str] = set()

    def start(self) -> None:
        """Start watching the directory in a background thread."""
        if self._running:
            return

        self._watch_dir.mkdir(parents=True, exist_ok=True)
        self._running = True

        self._thread = threading.Thread(
            target=self._run,
            daemon=True,
            name=f"file-watcher-{self._run_id}",
        )
        self._thread.start()
        logger.info("File watcher started for run %s in %s", self._run_id, self._watch_dir)

    def stop(self) -> None:
        """Stop watching the directory."""
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=5)
        logger.info("File watcher stopped for run %s", self._run_id)

    def _run(self) -> None:
        """Main watcher loop (uses polling for reliability)."""
        # Try watchdog first, fall back to polling
        try:
            from watchdog.observers import Observer
            from watchdog.events import FileSystemEventHandler

            class _Handler(FileSystemEventHandler):
                def __init__(self, watcher: "FileWatcher") -> None:
                    self._watcher = watcher

                def on_created(self, event):
                    if not event.is_directory:
                        self._watcher._handle_new_file(event.src_path)

            observer = Observer()
            observer.schedule(_Handler(self), str(self._watch_dir), recursive=False)
            observer.start()

            while self._running:
                time.sleep(1)

            observer.stop()
            observer.join()

        except ImportError:
            logger.info("watchdog not available, using polling fallback")
            self._run_polling()

    def _run_polling(self) -> None:
        """Polling-based file watcher fallback."""
        while self._running:
            try:
                for entry in self._watch_dir.iterdir():
                    if entry.is_file() and str(entry) not in self._processed_files:
                        self._handle_new_file(str(entry))
            except Exception as exc:
                logger.warning("File watcher polling error: %s", exc)

            time.sleep(2)

    def _handle_new_file(self, file_path: str) -> None:
        """Process a newly arrived file."""
        try:
            path = Path(file_path)
            file_hash = self._compute_checksum(path)

            if file_hash in self._processed_files:
                return

            self._processed_files.add(file_hash)

            logger.info("New file detected: %s", file_path)

            # Determine MIME type
            mime_type = self._guess_mime_type(path)

            # Read file content
            content = path.read_bytes()

            # Create document record
            db = self._db_factory()
            try:
                run = db.get(Run, self._run_id)
                if run is None:
                    logger.error("Run %s not found for file %s", self._run_id, file_path)
                    return

                # Check for duplicate (same checksum)
                existing = db.query(Document).filter(
                    Document.run_id == self._run_id,
                    Document.checksum == file_hash,
                ).first()

                if existing:
                    logger.info("File %s already processed (checksum match)", file_path)
                    return

                document = Document(
                    run_id=self._run_id,
                    filename=path.name,
                    mime_type=mime_type,
                    storage_reference=str(path),
                    checksum=file_hash,
                )
                db.add(document)
                db.commit()
                db.refresh(document)

                # Extract text
                extracted_text = extract_text(str(path), mime_type)
                if not extracted_text.strip():
                    logger.warning("No text extracted from %s", file_path)
                    return

                document.extracted_text = extracted_text
                db.commit()

                # Analyze
                analysis = analyze_text(extracted_text)
                document.summary = analysis.get("summary")
                document.word_count = analysis.get("word_count")
                document.character_count = analysis.get("character_count")
                document.sentence_count = analysis.get("sentence_count")
                document.key_entities = analysis.get("key_entities")
                document.claims = analysis.get("claims")
                db.commit()

                # Extract evidence
                evidence_items = extract_evidence_from_document(db, document)
                logger.info(
                    "Extracted %d evidence items from %s",
                    len(evidence_items),
                    file_path,
                )

                # Index for vector search
                try:
                    vector_store = VectorStore(db)
                    vector_store.index_document(document)
                except Exception as exc:
                    logger.warning("Vector indexing failed for %s: %s", file_path, exc)

                # Surface contradictions against existing documents.
                # Conflicts are recorded, never silently resolved.
                try:
                    conflicts = detect_conflicts(db, self._run_id)
                    if conflicts:
                        logger.info(
                            "Detected %d conflict(s) after arrival of %s",
                            len(conflicts),
                            file_path,
                        )
                except Exception as exc:
                    logger.warning("Conflict detection failed for %s: %s", file_path, exc)

                # Regenerate deliverable (incremental update)
                try:
                    generate_deliverable(db, self._run_id)
                except Exception as exc:
                    logger.warning("Deliverable regeneration failed: %s", exc)

            finally:
                db.close()

        except Exception as exc:
            logger.error("Error processing file %s: %s", file_path, exc)

    def _compute_checksum(self, path: Path) -> str:
        """Compute SHA-256 checksum of a file."""
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()

    def _guess_mime_type(self, path: Path) -> str:
        """Guess MIME type from file extension."""
        suffix = path.suffix.lower()
        mime_map = {
            ".txt": "text/plain",
            ".md": "text/markdown",
            ".pdf": "application/pdf",
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".doc": "application/msword",
            ".html": "text/html",
            ".htm": "text/html",
            ".csv": "text/csv",
            ".json": "application/json",
            ".xml": "application/xml",
        }
        return mime_map.get(suffix, "application/octet-stream")


def start_watcher(
    db_factory: Callable[[], Session],
    watch_dir: str,
    run_id: UUID,
) -> FileWatcher:
    """Create and start a file watcher for a run."""
    watcher = FileWatcher(db_factory, watch_dir, run_id)
    watcher.start()
    return watcher

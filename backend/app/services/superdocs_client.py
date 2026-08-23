"""
SuperDocs API client.

Implements the four-call minimum contract:
  1. upload_document  — upload a document
  2. send_edit        — send an edit instruction (chat)
  3. approve_changes  — approve proposed changes
  4. export_document  — export the finished file

Uses the SuperDocs REST API. API key is loaded from the
SUPERDOCS_API_KEY environment variable.

If no API key is configured, the client raises a clear error so
that local development and tests can use the deterministic fallback.
"""

from __future__ import annotations

import base64
import json
import logging
import os
from dataclasses import dataclass
from typing import Any

import httpx

from backend.app.core.config import settings

logger = logging.getLogger(__name__)

SUPERDOCS_API_BASE = "https://api.superdocs.app"


@dataclass
class UploadResult:
    document_id: str
    revision_id: str


@dataclass
class EditResult:
    changes: list[dict[str, Any]]
    revision_id: str


@dataclass
class ExportResult:
    file_id: str
    download_url: str


class SuperDocsError(Exception):
    pass


class SuperDocsClient:
    """
    Client for the SuperDocs REST API.

    The four core operations (upload, chat, approve, export) are
    implemented as methods. Each method raises SuperDocsError on
    failure.
    """

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key or settings.superdocs_api_key

        if not self._api_key:
            raise SuperDocsError(
                "SuperDocs API key not configured. "
                "Set SUPERDOCS_API_KEY environment variable."
            )

        self._base_url = os.getenv("SUPERDOCS_API_BASE", SUPERDOCS_API_BASE)
        self._client = httpx.Client(
            base_url=self._base_url,
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            timeout=120.0,
        )

    def upload_document(
        self,
        filename: str,
        content: bytes,
        mime_type: str = "text/plain",
    ) -> UploadResult:
        """
        Upload a document to SuperDocs.

        Args:
            filename: The document filename.
            content: Raw file content as bytes.
            mime_type: MIME type of the document.

        Returns:
            UploadResult with document_id and revision_id.
        """
        # SuperDocs accepts multipart file uploads
        files = {
            "file": (filename, content, mime_type),
        }

        response = self._client.post("/v1/documents", files=files)

        if response.status_code != 200:
            raise SuperDocsError(
                f"Upload failed: {response.status_code} {response.text}"
            )

        data = response.json()

        return UploadResult(
            document_id=data["document_id"],
            revision_id=data.get("revision_id", data["document_id"]),
        )

    def send_edit(
        self,
        document_id: str,
        instruction: str,
        context: str | None = None,
    ) -> EditResult:
        """
        Send an edit instruction to SuperDocs.

        Args:
            document_id: The document to edit.
            instruction: The edit instruction (e.g., "make this more concise").
            context: Optional additional context.

        Returns:
            EditResult with proposed changes and revision_id.
        """
        payload: dict[str, Any] = {
            "document_id": document_id,
            "instruction": instruction,
        }

        if context:
            payload["context"] = context

        response = self._client.post("/v1/chat", json=payload)

        if response.status_code != 200:
            raise SuperDocsError(
                f"Edit failed: {response.status_code} {response.text}"
            )

        data = response.json()

        # Proposed changes arrive as a JSON-encoded string; parse them
        changes_raw = data.get("changes", "[]")
        if isinstance(changes_raw, str):
            try:
                changes = json.loads(changes_raw)
            except json.JSONDecodeError:
                changes = []
        else:
            changes = changes_raw

        return EditResult(
            changes=changes,
            revision_id=data.get("revision_id", document_id),
        )

    def approve_changes(
        self,
        document_id: str,
        revision_id: str | None = None,
    ) -> bool:
        """
        Approve proposed changes for a document.

        Args:
            document_id: The document to approve.
            revision_id: Optional revision ID from the edit step.

        Returns:
            True if approval succeeded.
        """
        payload: dict[str, Any] = {
            "document_id": document_id,
        }

        if revision_id:
            payload["revision_id"] = revision_id

        response = self._client.post("/v1/approve", json=payload)

        if response.status_code != 200:
            raise SuperDocsError(
                f"Approval failed: {response.status_code} {response.text}"
            )

        return True

    def export_document(
        self,
        document_id: str,
        format: str = "pdf",
    ) -> ExportResult:
        """
        Export a document from SuperDocs.

        Args:
            document_id: The document to export.
            format: Export format (pdf, docx, txt, etc.).

        Returns:
            ExportResult with file_id and download_url.
        """
        response = self._client.post(
            "/v1/export",
            json={
                "document_id": document_id,
                "format": format,
            },
        )

        if response.status_code != 200:
            raise SuperDocsError(
                f"Export failed: {response.status_code} {response.text}"
            )

        data = response.json()

        return ExportResult(
            file_id=data["file_id"],
            download_url=data["download_url"],
        )

    def download_exported_file(self, download_url: str) -> bytes:
        """Download an exported file from its download URL."""
        response = httpx.get(download_url, timeout=120.0)

        if response.status_code != 200:
            raise SuperDocsError(
                f"Download failed: {response.status_code}"
            )

        return response.content

    def close(self) -> None:
        """Close the HTTP client."""
        self._client.close()


def get_superdocs_client() -> SuperDocsClient | None:
    """
    Get a SuperDocs client if API key is configured.

    Returns None if no API key is set, so callers can fall back
    to local processing.
    """
    if not settings.superdocs_api_key:
        logger.info("SuperDocs API key not configured")
        return None

    return SuperDocsClient()

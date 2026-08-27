from typing import TypedDict


class EvidenceItem(TypedDict):
    claim: str
    excerpt: str
    start_offset: int
    end_offset: int


class DocumentState(TypedDict, total=False):
    run_id: str
    document_id: str
    text: str
    summary: str
    word_count: int
    character_count: int
    sentence_count: int
    key_entities: list[str]
    claims: list[dict]
    degraded: bool
    evidence: list[EvidenceItem]
    status: str
    error: str | None

from dataclasses import dataclass, field
from typing import Any

from backend.app.services.analysis import analyze_text


@dataclass(frozen=True)
class AnalysisResult:
    summary: str
    word_count: int
    character_count: int
    sentence_count: int
    key_entities: list[str] = field(default_factory=list)
    claims: list[dict[str, Any]] = field(default_factory=list)
    degraded: bool = False


class AnalyzerAgent:
    """
    Analysis agent that uses the LLM service for intelligent document
    analysis.

    The interface is intentionally isolated so the underlying LLM backend
    can be swapped (OpenAI, local model, deterministic fallback) without
    changing the processing pipeline.
    """

    def analyze(self, text: str) -> AnalysisResult:
        result = analyze_text(text)

        return AnalysisResult(
            summary=result["summary"],
            word_count=result["word_count"],
            character_count=result["character_count"],
            sentence_count=result["sentence_count"],
            key_entities=result.get("key_entities", []),
            claims=result.get("claims", []),
            degraded=result.get("degraded", True),
        )


def run_analysis(text: str) -> AnalysisResult:
    agent = AnalyzerAgent()
    return agent.analyze(text)

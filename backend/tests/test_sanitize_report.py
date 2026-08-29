"""
Regression tests for LLM report-output sanitization.

Verifies that model reasoning/drafting scaffolding is stripped from the final
deliverable while legitimate Markdown (headings, findings, evidence markers,
tables) and the deterministic fallback remain intact.
"""

from __future__ import annotations

import pytest

from backend.app.services.llm import sanitize_llm_report


class TestSanitizeReport:
    def test_reasoning_block_and_meta_preamble_removed(self) -> None:
        """ thinking /  response reasoning plus meta headings are stripped."""
        raw = """ thinking
Here's a thinking process:
1. Parse the request.
2. Map inputs to requirements.
3. Draft, then self-correct.
 response

## Deconstruct Requirements & Map to Input
- Identify title
## Draft - Section by Section
1. Title
2. Findings
## Self-Correction/Verification
- Check evidence markers
## Output Generation
- Assemble markdown
## Final check
## Ready

# Policy Compliance Report
## Executive Summary
This policy (TRV-2026-01) becomes effective on August 1, 2026. [EVIDENCE:1]

## Findings
1. Policy title and identifier. [EVIDENCE:1]
2. Effective date. [EVIDENCE:2]
"""
        out = sanitize_llm_report(raw)
        assert "Here's a thinking process" not in out
        assert "Deconstruct Requirements" not in out
        assert "Draft - Section by Section" not in out
        assert "Self-Correction" not in out
        assert "Output Generation" not in out
        assert "Final check" not in out
        # Report content and markers survive.
        assert "# Policy Compliance Report" in out
        assert "## Executive Summary" in out
        assert "## Findings" in out
        assert "[EVIDENCE:1]" in out
        assert "[EVIDENCE:2]" in out

    def test_clean_report_without_reasoning_is_unchanged(self) -> None:
        """A clean report with no reasoning/meta content is preserved."""
        clean = (
            "# Verification Report\n"
            "## Analysis\n"
            "This section analyzes the claims. [EVIDENCE:1]\n\n"
            "## Verification of Claims\n"
            "Verified against the source documents. [EVIDENCE:2]\n\n"
            "## Conclusion\n"
            "Done. [EVIDENCE:1]\n"
        )
        assert sanitize_llm_report(clean) == clean.rstrip("\n")

    def test_evidence_markers_preserved(self) -> None:
        raw = (
            "# Report\n"
            "## Findings\n"
            "1. Claim A [EVIDENCE:3]\n"
            "2. Claim B [EVIDENCE:1] and [EVIDENCE:7]\n"
        )
        out = sanitize_llm_report(raw)
        assert "[EVIDENCE:1]" in out
        assert "[EVIDENCE:3]" in out
        assert "[EVIDENCE:7]" in out

    def test_headings_findings_and_tables_preserved(self) -> None:
        raw = (
            "# Quarterly Compliance Report\n"
            "## Executive Summary\n"
            "Overview text.\n\n"
            "## Key Findings\n"
            "- Finding one\n"
            "- Finding two\n\n"
            "## Evidence Register\n"
            "| Finding | Claim / Statement | Supporting Evidence |\n"
            "|---|---|---|\n"
            "| 1 | Title and identifier | [EVIDENCE:1] |\n"
            "| 2 | Effective date | [EVIDENCE:1] |\n"
        )
        out = sanitize_llm_report(raw)
        assert "# Quarterly Compliance Report" in out
        assert "## Executive Summary" in out
        assert "## Key Findings" in out
        assert "- Finding one" in out
        assert "## Evidence Register" in out
        assert "| 1 | Title and identifier | [EVIDENCE:1] |" in out

    def test_evidence_register_renders_as_valid_table(self) -> None:
        """A table missing its delimiter is repaired into a valid GFM table."""
        raw = (
            "# Report\n"
            "## Evidence Register\n"
            "| Finding | Claim / Statement | Supporting Evidence |\n"
            "| 1 | Title and identifier (TRV-2026-01) | [EVIDENCE:1] |\n"
            "| 2 | Effective date (August 1, 2026) | [EVIDENCE:1] |\n"
        )
        out = sanitize_llm_report(raw)
        header_line = "| Finding | Claim / Statement | Supporting Evidence |"
        assert header_line in out
        # A delimiter row of the same width (3 columns) must sit after header.
        lines = out.split("\n")
        idx = lines.index(header_line)
        delim = lines[idx + 1]
        assert delim.startswith("|")
        cells = [
            c
            for c in delim.strip().strip("|").split("|")
        ]
        assert len(cells) == 3
        assert all(set(c.strip().replace(" ", "")) == {"-"} for c in cells)

    def test_valid_table_not_mangled(self) -> None:
        raw = (
            "# Report\n"
            "## Evidence Register\n"
            "| Finding | Claim / Statement | Supporting Evidence |\n"
            "|---|---|---|\n"
            "| 1 | Title | [EVIDENCE:1] |\n"
        )
        out = sanitize_llm_report(raw)
        # Header preserved and the delimiter is canonical and width-correct.
        header_line = "| Finding | Claim / Statement | Supporting Evidence |"
        assert header_line in out
        lines = out.split("\n")
        delim = lines[lines.index(header_line) + 1]
        assert delim == "| --- | --- | --- |"
        assert "| 1 | Title | [EVIDENCE:1] |" in out

    def test_aligned_delimiter_canonicalized(self) -> None:
        """Left/id-centered alignment delimiters resolve to a plain width-correct row."""
        raw = (
            "# Report\n"
            "## Evidence Register\n"
            "| Evidence ID | Description | Supported Findings |\n"
            "| :--- | :---: | ---: |\n"
            "| [EVIDENCE:1] | Excerpt text | Policy Identification |\n"
        )
        out = sanitize_llm_report(raw)
        header_line = "| Evidence ID | Description | Supported Findings |"
        assert header_line in out
        lines = out.split("\n")
        delim = lines[lines.index(header_line) + 1]
        assert delim == "| --- | --- | --- |"
        assert "| [EVIDENCE:1] | Excerpt text | Policy Identification |" in out

    def test_none_input_returns_empty(self) -> None:
        assert sanitize_llm_report(None) == ""
        assert sanitize_llm_report("") == ""

    def test_trailing_reasoning_tag_and_meta_line_removed(self) -> None:
        """A trailing ' response' tag and 'Final Output Generation:' line are dropped."""
        raw = (
            "# Employee Travel Policy Analysis Report\n"
            "## Executive Summary\n"
            "Overview. [EVIDENCE:1]\n\n"
            "## Findings\n"
            "1. Policy ownership. [EVIDENCE:1]\n\n"
            "## Evidence Register\n"
            "[EVIDENCE:1] Source: policy.txt\n"
            "Content: TRV-2026-01.\n"
            "Final Output Generation: (Proceed to generate exactly the text above).\n"
            " response\n"
        )
        out = sanitize_llm_report(raw)
        assert " response" not in out
        assert "Final Output Generation" not in out
        # The report and evidence register survive.
        assert "# Employee Travel Policy Analysis Report" in out
        assert "[EVIDENCE:1] Source: policy.txt" in out
        assert out.rstrip().endswith("Content: TRV-2026-01.")

    def test_introspective_self_eval_lines_removed(self) -> None:
        """Leading self-eval commentary (e.g. '*Result looks solid.*') is stripped."""
        raw = (
            "*Wait, let me check the Evidence Register format.* The prompt asks for "
            "an evidence register. The findings are clearly linked.\n\n"
            "    *Result looks solid.*\n\n"
            "# Employee Travel Policy Analysis Report\n"
            "## Executive Summary\n"
            "Overview. [EVIDENCE:1]\n\n"
            "## Evidence Register\n"
            "| Evidence ID | Source Description | Supported Findings |\n"
            "| --- | --- | --- |\n"
            "| [EVIDENCE:1] | Policy excerpt | Policy Identification |\n"
        )
        out = sanitize_llm_report(raw)
        assert "let me check" not in out
        assert "Result looks solid" not in out
        # Report title, table, and markers survive.
        assert "# Employee Travel Policy Analysis Report" in out
        assert "| Evidence ID | Source Description | Supported Findings |" in out
        assert "[EVIDENCE:1]" in out

    def test_self_correction_paragraph_with_bullet_removed(self) -> None:
        """A '*Self-Correction on Evidence Register:* ...' paragraph is fully dropped."""
        raw = (
            "# Report on Employee Travel Policy - Revised\n"
            "## Executive Summary\n"
            "Manager approval is required. [EVIDENCE:1]\n\n"
            "## Findings\n"
            "1. Document Identification. [EVIDENCE:1]\n\n"
            "## Evidence Register\n"
            "| Evidence ID | Source / Description | Supported Findings |\n"
            "|---|---|---|\n"
            "| [EVIDENCE:1] | policy.txt | Finding 1 |\n\n"
            "    *Self-Correction on Evidence Register:* The prompt asks for an "
            "'evidence register showing where each finding comes from'. The table "
            "format is good. The register should map Evidence 1 to the findings.\n"
        )
        out = sanitize_llm_report(raw)
        assert "Self-Correction" not in out
        assert "evidence register showing where each finding comes from" not in out
        assert "The table format is good" not in out
        # Report + register survive.
        assert "# Report on Employee Travel Policy - Revised" in out
        assert "## Evidence Register" in out
        assert "| [EVIDENCE:1] | policy.txt | Finding 1 |" in out

    def test_self_correction_heading_removed(self) -> None:
        """A '## Self-Correction/Verification' heading line is dropped."""
        raw = (
            "# Report\n"
            "## Findings\n"
            "1. Claim. [EVIDENCE:1]\n\n"
            "## Self-Correction/Verification\n"
            "Check the evidence markers.\n\n"
            "## Evidence Register\n"
            "| ID | Source |\n"
            "|---|---|\n"
            "| [EVIDENCE:1] | policy.txt |\n"
        )
        out = sanitize_llm_report(raw)
        assert "Self-Correction" not in out
        assert "# Report" in out
        assert "| [EVIDENCE:1] | policy.txt |" in out

    def test_tab_separated_evidence_register_becomes_table(self) -> None:
        """A tab-delimited Evidence Register is normalized into a valid pipe table."""
        raw = (
            "# Report on Employee Travel Policy - Revised\n"
            "## Executive Summary\n"
            "Manager approval is required. [EVIDENCE:1]\n\n"
            "## Evidence Register\n"
            "Evidence ID\tDescription\tSupported Findings\n"
            "[EVIDENCE:1]\tExtract from policy.txt detailing Policy ID.\tPolicy ID, Owner\n"
        )
        out = sanitize_llm_report(raw)
        # The tab rows must become a pipe table with a matching delimiter.
        assert "| Evidence ID | Description | Supported Findings |" in out
        assert "| Evidence ID | Description | Supported Findings |" in out
        lines = out.split("\n")
        idx = lines.index("| Evidence ID | Description | Supported Findings |")
        delim = lines[idx + 1]
        cells = [
            c
            for c in delim.strip().strip("|").split("|")
        ]
        assert len(cells) == 3
        assert all(set(c.strip().replace(" ", "")) == {"-"} for c in cells)
        assert any("policy.txt" in ln and ln.strip().startswith("|") for ln in lines)

    # ------------------------------------------------------------------
    # Regression tests for the production leak: a trailing self-review
    # block plus a duplicated report leaking past the sanitizer.
    # ------------------------------------------------------------------

    def _report(self) -> str:
        return (
            "# Analysis of Employee Travel Policy (TRV-2026-01)\n"
            "## Executive Summary\n"
            "Manager approval is required before business travel. [EVIDENCE:1]\n\n"
            "## Findings\n"
            "- The policy owner is People Operations. [EVIDENCE:1]\n\n"
            "## Evidence Register\n\n"
            "| Evidence ID | Description | Supported Findings |\n"
            "| --- | --- | --- |\n"
            "| [EVIDENCE:1] | policy.txt | owner, approval |\n"
        )

    def test_production_trailing_self_review_and_duplicate_removed(self) -> None:
        """Exact production failure: report + 'Final Review' checklist + duplicate."""
        leaked = self._report() + (
            "\nFinal Review:\n"
            "Does it start with #? Yes.\n"
            "Are meta-comments? No.\n"
            "Are markers used? Yes.\n"
            "Is it Markdown? Yes.\n"
            "Are facts invented? No.\n"
            "Is the structure correct? Title, Exec Summary, Findings, "
            "Evidence Register. Yes.\n\n"
        ) + self._report()
        out = sanitize_llm_report(leaked)
        assert out.count("# Analysis of Employee Travel Policy") == 1
        assert "Final Review" not in out
        assert "Does it start with #" not in out
        assert "Are meta-comments" not in out
        assert "Are facts invented" not in out
        assert "Is the structure correct" not in out
        assert out.startswith("# Analysis of Employee Travel Policy (TRV-2026-01)")
        assert "[EVIDENCE:1]" in out
        assert "| [EVIDENCE:1] | policy.txt | owner, approval |" in out

    def test_reasoning_block_then_report(self) -> None:
        """Pattern A: reasoning +  response + final report."""
        raw = " thinking\nLet me identify clauses.\n  response\n\n" + self._report()
        out = sanitize_llm_report(raw)
        assert "thinking" not in out.lower()
        assert out.startswith("# Analysis of Employee Travel Policy")

    def test_inline_reasoning_wrapper_removed(self) -> None:
        raw = "thinking: draft the report now  response\n\n" + self._report()
        out = sanitize_llm_report(raw)
        assert "draft the report" not in out
        assert out.startswith("# Analysis of Employee Travel Policy")

    def test_angle_and_bracket_reasoning_wrappers(self) -> None:
        for tag_open, tag_close in (
            ("<thinking>", "</thinking>"),
            ("<reasoning>", "</reasoning>"),
            ("<scratchpad>", "</scratchpad>"),
            ("[THINKING]", "[/THINKING]"),
            ("[REASONING]", "[/REASONING]"),
        ):
            raw = f"{tag_open}\ninternal plan\n{tag_close}\n\n" + self._report()
            out = sanitize_llm_report(raw)
            assert "internal plan" not in out, tag_open
            assert out.startswith("# Analysis of Employee Travel Policy"), tag_open

    def test_report_then_trailing_meta_and_response(self) -> None:
        """Pattern B: final report + trailing reasoning/meta review +  response."""
        raw = self._report() + (
            "\nFinal Review:\nDoes it start with #? Yes.\n\n  response"
        )
        out = sanitize_llm_report(raw)
        assert "Final Review" not in out
        assert "Does it start" not in out
        assert "response" not in out
        assert out.startswith("# Analysis of Employee Travel Policy")

    def test_intro_meta_before_title_cropped_structurally(self) -> None:
        """Pre-title drafting/reasoning/meta preamble is dropped structurally."""
        raw = (
            "I'll draft the report now.\n"
            "Analyze User Input: parse the request.\n"
            "Draft - Section by Section: assemble markdown.\n"
            "Final Sanity Check: everything looks fine.\n\n"
            + self._report()
        )
        out = sanitize_llm_report(raw)
        assert out.startswith("# Analysis of Employee Travel Policy")
        assert "Draft" not in out
        assert "Analyze User Input" not in out
        assert "Final Sanity Check" not in out
        assert "[EVIDENCE:1]" in out
        assert out == self._report().rstrip("\n")

    def test_trailing_review_polish_resulting_output_cropped(self) -> None:
        """Exact new production failure: report + 'Review against Constraints:'
        + 'Final Polish:' + 'Resulting Output:' trailing block is removed."""
        leaked = self._report() + (
            "\nReview against Constraints:\n"
            "- Does it start with #? Yes.\n"
            "- Are meta-comments removed? Yes.\n"
            "- Are facts invented? No, facts come from Evidence 1.\n"
            "- Is it Markdown? Yes.\n"
            "- Are all claims traced? Yes.\n"
            "- Does it end with Evidence Register? Yes.\n\n"
            "Final Polish:\n"
            "The draft looks solid. It meets all constraints.\n"
            "Everything looks good.\n\n"
            "Resulting Output:\n"
            "Output ONLY the finished report? Yes.\n"
            "Never invent facts? Yes, all facts come from Evidence 1.\n"
        )
        out = sanitize_llm_report(leaked)
        assert "Review against Constraints" not in out
        assert "Final Polish" not in out
        assert "Resulting Output" not in out
        assert "The draft looks solid" not in out
        assert "Everything looks good" not in out
        assert "Output ONLY the finished report" not in out
        assert "Never invent facts" not in out
        assert out.startswith("# Analysis of Employee Travel Policy")
        assert out.endswith("| [EVIDENCE:1] | policy.txt | owner, approval |")

    def test_trailing_eval_prose_cropped(self) -> None:
        """Trailing evaluative/self-confirmation prose is cropped structurally."""
        raw = self._report() + (
            "\nThis output meets all the constraints.\n"
            "Ready.\n"
            "Proceeds to publish.\n"
        )
        out = sanitize_llm_report(raw)
        assert "meets all the constraints" not in out
        assert "Ready." not in out
        assert "Proceeds" not in out
        assert out.startswith("# Analysis of Employee Travel Policy")

    def test_trailing_checklist_without_heading(self) -> None:
        raw = self._report() + (
            "\nDoes it start with #? Yes.\n"
            "Are markers used? Yes.\n"
            "Is it Markdown? Yes.\n"
        )
        out = sanitize_llm_report(raw)
        assert "Does it start" not in out
        assert "Are markers used" not in out
        assert out.startswith("# Analysis of Employee Travel Policy")

    def test_duplicate_report_collapsed(self) -> None:
        """Pattern C: reasoning + final report + duplicated final report."""
        raw = " thinking\nplan\n  response\n\n" + self._report() + "\n\n" + self._report()
        out = sanitize_llm_report(raw)
        assert out.count("# Analysis of Employee Travel Policy") == 1
        assert "thinking" not in out.lower()

    def test_clean_report_unchanged(self) -> None:
        """Pattern D: a clean report remains unchanged."""
        out = sanitize_llm_report(self._report())
        assert out == self._report().rstrip("\n")

    def test_evidence_markers_preserved_in_report(self) -> None:
        """Pattern E: [EVIDENCE:N] markers remain unchanged."""
        raw = "# Report\n## Findings\n1. Claim A [EVIDENCE:3]\n2. [EVIDENCE:1] [EVIDENCE:7]\n"
        out = sanitize_llm_report(raw)
        assert "[EVIDENCE:1]" in out
        assert "[EVIDENCE:3]" in out
        assert "[EVIDENCE:7]" in out

    def test_valid_markdown_table_preserved(self) -> None:
        """Pattern F: a valid Markdown table stays valid."""
        raw = (
            "# Report\n"
            "## Evidence Register\n\n"
            "| Evidence ID | Description |\n"
            "| --- | --- |\n"
            "| [EVIDENCE:1] | policy.txt |\n"
        )
        out = sanitize_llm_report(raw)
        assert "| Evidence ID | Description |" in out
        assert "| --- | --- |" in out
        assert "| [EVIDENCE:1] | policy.txt |" in out

    def test_legitimate_analysis_verification_headings_kept(self) -> None:
        """Pattern G: headings containing 'Analysis'/'Verification' survive."""
        raw = (
            "# Engineering Report\n"
            "## Verification of Claims\n"
            "Claims were verified. [EVIDENCE:1]\n\n"
            "## Analysis Methodology\n"
            "We analyze the source documents.\n"
        )
        out = sanitize_llm_report(raw)
        assert "## Verification of Claims" in out
        assert "## Analysis Methodology" in out

    def test_empty_and_none_input_safe(self) -> None:
        """Pattern H: empty/None input stays safe."""
        assert sanitize_llm_report(None) == ""
        assert sanitize_llm_report("") == ""
        assert sanitize_llm_report("   ") == ""

    def test_unclosed_reasoning_wrapper_does_not_delete_report(self) -> None:
        """A lone ' thinking' open tag must never delete the report."""
        out = sanitize_llm_report(" thinking\ninternal planning\n" + self._report())
        assert "internal planning" not in out
        assert out.startswith("# Analysis of Employee Travel Policy")
        assert "[EVIDENCE:1]" in out

    # ------------------------------------------------------------------
    # Regression tests for the production code-fence leak: LLM wraps the
    # whole deliverable in a fenced code block (``` ... ```), making the
    # renderer show raw ``| ... |`` pipes instead of a formatted report.
    # ------------------------------------------------------------------

    def test_fenced_code_wrapper_stripped(self) -> None:
        """A ``` ... ``` wrapper around the whole report is unwrapped to Markdown."""
        raw = (
            "```\n"
            "# Employee Travel Policy Analysis Report\n"
            "## Executive Summary\n"
            "Manager approval is required. [EVIDENCE:1]\n\n"
            "## Evidence Register\n"
            "| Evidence ID | Source | Supported Findings |\n"
            "| --- | --- | --- |\n"
            "| [EVIDENCE:1] | policy.txt | approval |\n"
            "```\n"
        )
        out = sanitize_llm_report(raw)
        assert "```" not in out
        assert out.startswith("# Employee Travel Policy Analysis Report")
        assert "## Executive Summary" in out
        # The inner Markdown (heading + table + markers) survives.
        assert "| Evidence ID | Source | Supported Findings |" in out
        assert "| [EVIDENCE:1] | policy.txt | approval |" in out
        assert "[EVIDENCE:1]" in out

    def test_fenced_wrapper_with_language_tag_stripped(self) -> None:
        """A ```markdown opening fence (language tag) is also stripped."""
        raw = (
            "```markdown\n"
            + self._report()
            + "\n```\n"
        )
        out = sanitize_llm_report(raw)
        assert "```" not in out
        assert out.startswith("# Analysis of Employee Travel Policy")
        assert "| Evidence ID | Description | Supported Findings |" in out

    def test_tilde_fenced_wrapper_stripped(self) -> None:
        """A ~~~ ... ~~~ wrapper is unwrapped to Markdown."""
        raw = (
            "~~~\n"
            "# Tilde Report\n"
            "## Findings\n"
            "1. Claim. [EVIDENCE:1]\n"
            "~~~\n"
        )
        out = sanitize_llm_report(raw)
        assert "~~~" not in out
        assert out.startswith("# Tilde Report")
        assert "[EVIDENCE:1]" in out

    def test_stray_trailing_fence_removed(self) -> None:
        """A lone trailing fence (no closing pair) does not leave an empty code box."""
        raw = self._report() + "\n```\n"
        out = sanitize_llm_report(raw)
        assert "```" not in out
        assert out.startswith("# Analysis of Employee Travel Policy")
        assert out.rstrip().endswith("| [EVIDENCE:1] | policy.txt | owner, approval |")

    def test_legitimate_markdown_without_fence_unchanged(self) -> None:
        """A clean report with no fence lines is not altered by fence stripping."""
        out = sanitize_llm_report(self._report())
        assert "```" not in out
        assert out == self._report().rstrip("\n")

    def test_bulleted_self_review_heading_stripped(self) -> None:
        """A '- Final Check:' bullet heading + trailing Q&A block is removed."""
        raw = self._report() + (
            "\n- Final Check:\n"
            "Does the output start with #? Yes.\n"
            "Are markers present? Yes.\n"
            "Is it Markdown? Yes.\n"
            "Is it just the report? Yes.\n"
        )
        out = sanitize_llm_report(raw)
        assert "Final Check" not in out
        assert "Does the output" not in out
        assert "Is it just the report" not in out
        assert out.rstrip().endswith("| [EVIDENCE:1] | policy.txt | owner, approval |")

    def test_single_trailing_checklist_line_stripped(self) -> None:
        """A lone trailing self-check Q&A line is removed (not just runs >= 2)."""
        raw = self._report() + "\nDoes the output start with #? Yes.\n"
        out = sanitize_llm_report(raw)
        assert out.rstrip().endswith("| [EVIDENCE:1] | policy.txt | owner, approval |")
        assert "Does the output" not in out

    def test_stray_html_tags_stripped(self) -> None:
        """A leaked HTML tag like ``</track>`` is removed from the report."""
        raw = (
            "# Analysis Report\n"
            "## Findings\n"
            "Approval is required </track> before travel. <track> extra.\n"
            "More content. [EVIDENCE:1]\n"
        )
        out = sanitize_llm_report(raw)
        assert "</track>" not in out
        assert "<track" not in out
        assert "Approval is required  before travel." in out
        assert "[EVIDENCE:1]" in out


class TestDeliverableUsesSanitizer:
    def test_llm_deliverable_sanitizes_output(self, monkeypatch) -> None:
        """The LLM deliverable path runs the sanitizer on result.text."""
        from types import SimpleNamespace

        from backend.app.services import deliverable_service as ds

        captured = {}

        class FakeClient:
            def chat(self, messages, temperature=0.2, max_tokens=4000):
                captured["prompt"] = messages[-1]["content"]
                captured["system"] = messages[0]["content"]
                return SimpleNamespace(
                    text=(
                        "# Report\n"
                        "## Evidence Register\n"
                        "| Finding | Claim | Supporting Evidence |\n"
                        "| 1 | Policy title | [EVIDENCE:1] |\n"
                    )
                )

        monkeypatch.setattr(ds, "get_llm_client", lambda: FakeClient())
        monkeypatch.setattr(ds.settings, "deliverable_max_evidence", 5)
        monkeypatch.setattr(ds.settings, "deliverable_max_tokens", 500)

        evidence = [
            SimpleNamespace(
                id=1,
                claim="Policy title",
                excerpt="TRV-2026-01",
                document_id="doc-1",
            )
        ]
        documents = [
            SimpleNamespace(
                filename="policy.txt",
                summary="A policy document.",
            )
        ]

        content, links = ds._llm_deliverable(documents, evidence)

        # Prompt now instructs the model to output ONLY the final report.
        assert "CRITICAL OUTPUT RULES" in captured["prompt"]
        assert "return only the final report" in captured["prompt"].lower()
        # Prompt also forbids post-report validation/drafting sections.
        assert "Review against Constraints" in captured["prompt"]
        assert "Resulting Output" in captured["prompt"]
        # Sanitized output is stored (a valid delimiter row is present).
        assert "# Report" in content
        assert "| --- | --- | --- |" in content
        assert "[EVIDENCE:1]" in content


class TestEvidenceRegisterRebuild:
    """The deliverable's Evidence Register is rebuilt from the DB so EVERY
    evidence item across all source documents is listed — never a truncated
    single-row table the model may have emitted."""

    @staticmethod
    def _item(i: int, filename: str, claim: str, excerpt: str):
        from types import SimpleNamespace
        return SimpleNamespace(
            document=SimpleNamespace(filename=filename),
            document_id=f"doc-{i}",
            claim=claim,
            excerpt=excerpt,
        )

    def test_rebuild_list_all_evidence_across_files(self) -> None:
        from backend.app.services.deliverable_service import _rebuild_evidence_register

        evidence = [
            self._item(1, "policy.txt", "Policy ID is TRV-2026-01", "Excerpt one"),
            self._item(2, "policy.txt", "Owner is People Ops", "Excerpt two"),
            self._item(3, "travel-form.docx", "Approval required", "Excerpt three"),
            self._item(4, "faq.md", "Effective date Aug 1 2026", "Excerpt four"),
        ]
        report = (
            "# Travel Analysis\n"
            "## Executive Summary\nBrief. [EVIDENCE:1]\n\n"
            "## Evidence Register\n"
            "| Evidence ID | x |\n"
            "| --- | --- |\n"
            "| [EVIDENCE:1] | only one row |\n"
        )
        out = _rebuild_evidence_register(report, evidence)
        # Every evidence item across all files appears.
        assert "[EVIDENCE:1]" in out and "[EVIDENCE:2]" in out
        assert "[EVIDENCE:3]" in out and "[EVIDENCE:4]" in out
        assert "policy.txt" in out and "travel-form.docx" in out and "faq.md" in out
        # The LLM's partial single-row table is replaced, not merged alongside.
        assert "only one row" not in out
        # Properly formatted GFM table with the right number of data rows.
        rows = [l for l in out.splitlines() if l.startswith("| ") and not l.startswith("| # ") and not l.startswith("| ---")]
        assert len(rows) == 4

    def test_rebuild_appends_register_when_missing(self) -> None:
        from backend.app.services.deliverable_service import _rebuild_evidence_register

        evidence = [self._item(1, "policy.txt", "Policy ID", "Excerpt")]
        report = "# Travel Analysis\n## Executive Summary\nBrief.\n"
        out = _rebuild_evidence_register(report, evidence)
        assert "## Evidence Register" in out
        assert "[EVIDENCE:1]" in out
        assert "policy.txt" in out

    def test_rebuild_preserves_sections_after_register(self) -> None:
        from backend.app.services.deliverable_service import _rebuild_evidence_register

        evidence = [
            self._item(1, "policy.txt", "Policy ID", "Excerpt one"),
            self._item(2, "travel-form.docx", "Approval required", "Excerpt two"),
        ]
        report = (
            "# Travel Analysis\n"
            "## Evidence Register\n"
            "| Evidence ID | x |\n"
            "| --- | --- |\n"
            "| [EVIDENCE:1] | partial |\n"
            "\n"
            "## Key Findings\n"
            "1. Approval required.\n"
        )
        out = _rebuild_evidence_register(report, evidence)
        assert "## Key Findings" in out
        assert "1. Approval required." in out
        assert "[EVIDENCE:1]" in out and "[EVIDENCE:2]" in out
        assert "partial" not in out

"""Stage 5: RAG enrichment.

For each rule-engine issue: retrieve authoritative references (deterministic by
rule_id) + supporting passages (hybrid vector search), then have Gemini write a
grounded reason/risk/recommendation. Issues are inputs here — RAG never decides
findings, it only explains and cites them (per rag.md).
"""
from __future__ import annotations

from app.models import Issue
from app.rag.explain import explain
from app.rag.retrieve import retrieve


def enrich_issues(issues: list[Issue]) -> list[str]:
    """Populate references/reason/risk/recommendation on each issue in place.

    Returns the de-duplicated list of all standards referenced across issues
    (for the report's 'Engineering References' section).
    """
    all_refs: list[str] = []
    for issue in issues:
        ctx = retrieve(issue.rule_id, issue.title)
        issue.references = ctx.references or ["CAD Drawing QC Reference (55 Rules)"]

        note = explain(issue, ctx)
        issue.reason = note["reason"]
        issue.risk = note["risk"]
        issue.recommendation = note["recommendation"] or issue.recommendation

        for ref in issue.references:
            if ref not in all_refs:
                all_refs.append(ref)
    return all_refs

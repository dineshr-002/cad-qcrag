"""Gemini explanation (Steps 10-11 of rag.md).

Given an issue and ONLY the retrieved references/passages, Gemini produces a
grounded explanation: why the issue exists, the risk, and the correction. The
prompt forbids inventing standards. Falls back to the rule's static
recommendation when the API is unavailable.
"""
from __future__ import annotations

import json

import google.generativeai as genai

from app.config import settings
from app.models import Issue
from app.rag.retrieve import RetrievedContext

EXPLAIN_PROMPT = """You are a mechanical drawing QC expert writing an audit note.
Use ONLY the supplied references and context passages. Do NOT invent standards
or cite anything not provided. If the context is thin, stay general but correct.

Return ONLY JSON: {{"reason": string, "risk": string, "recommendation": string}}

Issue: {title}
Detail: {detail}
Severity: {severity}

Allowed references:
{references}

Context passages:
{passages}

Write:
- reason: why this is a defect (1-2 sentences)
- risk: the manufacturing/quality risk if released uncorrected (1 sentence)
- recommendation: the concrete correction (1 sentence)
"""


def _fallback(issue: Issue) -> dict:
    return {
        "reason": issue.detail,
        "risk": "May cause manufacturing errors, inspection disputes, or use of the wrong part.",
        "recommendation": issue.recommendation or "Correct the noted item before release.",
    }


def explain(issue: Issue, ctx: RetrievedContext) -> dict:
    """Return {reason, risk, recommendation}. Never raises."""
    if not settings.resolved_api_key:
        return _fallback(issue)
    try:
        genai.configure(api_key=settings.resolved_api_key)
        model = genai.GenerativeModel(settings.gemini_explain_model or settings.gemini_model)
        prompt = EXPLAIN_PROMPT.format(
            title=issue.title,
            detail=issue.detail,
            severity=issue.severity.value,
            references="\n".join(f"- {r}" for r in ctx.references) or "- CAD Drawing QC Reference",
            passages="\n".join(f"- {p}" for p in ctx.passages) or "(none)",
        )
        resp = model.generate_content(
            prompt,
            generation_config={
                "temperature": 0,
                "top_p": 1,
                "top_k": 1,
                "response_mime_type": "application/json",
            },
        )
        text = (resp.text or "").strip()
        if text.startswith("```"):
            text = text.split("```", 2)[1].lstrip("json").strip()
        data = json.loads(text)
        return {
            "reason": data.get("reason") or issue.detail,
            "risk": data.get("risk") or _fallback(issue)["risk"],
            "recommendation": data.get("recommendation") or issue.recommendation,
        }
    except Exception:
        return _fallback(issue)

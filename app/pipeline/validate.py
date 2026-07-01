"""Stage 3-4 + 7: rule engine, scoring, release decision.

Changes vs original (per plan.md):
- Rules declare requires=[], min_confidence, drawing_types, list_only
- Low-confidence extractions -> NEEDS_REVIEW instead of FAIL
- Evidence objects (expected/found/confidence) attached to every Issue
- Drawing type gates rule eligibility
- list_only rules never block release
"""
from __future__ import annotations

import logging

from app.config import settings
from app.models import (
    DrawingType, Evidence, ExtractedDrawing, Issue, Severity, Verdict,
)
from app.pipeline.boxes import sanitize_bbox
from app.pipeline.rules import Rule, _undefined_gdt_datums, all_rules

log = logging.getLogger("cad.rules")


def _confidence_of(drawing: ExtractedDrawing, field: str) -> float:
    """Return extraction confidence for a title-block field."""
    e = drawing.title_block_entities.get(field)
    return e.confidence if e else 1.0


def _found_value(drawing: ExtractedDrawing, field: str | None) -> str | None:
    if not field:
        return None
    e = drawing.title_block_entities.get(field)
    if e:
        return e.value
    return getattr(drawing.title_block, field, None)


def _build_evidence(rule: Rule, drawing: ExtractedDrawing, confidence: float) -> Evidence:
    found = _found_value(drawing, rule.found_value_key)
    return Evidence(
        expected=rule.expected_value,
        found=found,
        confidence=confidence,
        source="rule",
        entity_id=rule.found_value_key,
    )


def _build_detail(rule: Rule, drawing: ExtractedDrawing) -> str:
    """Build the finding's detail text. Most rules use the static rule.detail,
    but a few need a per-instance detail that names the specific offending
    value (e.g. which datum letter is undefined) rather than a generic string.
    """
    if rule.id == "GDT001":
        undefined = sorted(_undefined_gdt_datums(drawing))
        if undefined:
            plural = "s" if len(undefined) > 1 else ""
            return (
                f"GD&T callout(s) reference undefined datum{plural}: "
                f"{', '.join(undefined)}. {rule.detail}"
            )
    return rule.detail


def _is_eligible(rule: Rule, drawing: ExtractedDrawing) -> bool:
    """Check drawing type and required entities before running the predicate."""
    if rule.drawing_types and drawing.drawing_type not in rule.drawing_types:
        return False
    for req in rule.requires:
        val = _found_value(drawing, req)
        if val is None:
            return False
    return True


def run_rules(drawing: ExtractedDrawing) -> list[Issue]:
    issues: list[Issue] = []
    seq = 1
    evaluated = 0
    skipped_ineligible = 0
    predicate_errors = 0

    for rule in all_rules():
        if not _is_eligible(rule, drawing):
            skipped_ineligible += 1
            continue

        evaluated += 1
        try:
            violated = bool(rule.predicate(drawing))
        except Exception as exc:
            predicate_errors += 1
            log.warning("Rule predicate failed: %s (%s)", rule.id, exc)
            violated = False

        if not violated:
            continue

        confidence = 1.0
        if rule.found_value_key:
            confidence = _confidence_of(drawing, rule.found_value_key)
        elif rule.min_confidence > 0:
            confidence = drawing.extraction_confidence

        if rule.advisory or confidence < rule.min_confidence:
            verdict = Verdict.NEEDS_REVIEW
        else:
            verdict = Verdict.FAIL

        bbox = None
        if rule.locator is not None:
            try:
                bbox = rule.locator(drawing)
            except Exception as exc:
                log.warning("Rule locator failed: %s (%s)", rule.id, exc)
                bbox = None
        if bbox is None and rule.location_key:
            bbox = drawing.locations.get(rule.location_key)
        bbox = sanitize_bbox(bbox)

        evidence = _build_evidence(rule, drawing, confidence)
        detail = _build_detail(rule, drawing)

        issues.append(Issue(
            id=f"I{seq:03d}",
            rule_id=rule.id,
            severity=rule.severity,
            category=rule.category,
            title=rule.title,
            detail=detail,
            verdict=verdict,
            location_key=rule.location_key,
            bbox=bbox,
            advisory=rule.advisory or verdict == Verdict.NEEDS_REVIEW,
            recommendation=rule.recommendation,
            evidence=evidence,
            group=rule.group,
        ))
        log.info(
            "Finding %s: %s | severity=%s verdict=%s location=%s confidence=%.2f",
            rule.id,
            rule.title,
            rule.severity.value,
            verdict.value,
            rule.location_key or "auto",
            confidence,
        )
        seq += 1

    _sev = {Severity.CRITICAL: 0, Severity.MAJOR: 1, Severity.MINOR: 2}
    _vrd = {Verdict.FAIL: 0, Verdict.NEEDS_REVIEW: 1}
    issues.sort(key=lambda issue: (_sev[issue.severity], _vrd.get(issue.verdict, 2)))

    for n, issue in enumerate(issues, start=1):
        issue.id = f"I{n:03d}"

    log.info(
        "Rule summary: evaluated=%s skipped_ineligible=%s predicate_errors=%s findings=%s",
        evaluated,
        skipped_ineligible,
        predicate_errors,
        len(issues),
    )
    return issues


def count_by_severity(issues: list[Issue]) -> dict[str, int]:
    counts = {s.value: 0 for s in Severity}
    for issue in issues:
        counts[issue.severity.value] += 1
    return counts


def score(issues: list[Issue]) -> int:
    """Deduct weighted points; NEEDS_REVIEW deducts half weight; list_only = 0."""
    rules_map = {rule.id: rule for rule in all_rules()}
    penalty = 0
    for issue in issues:
        rule = rules_map.get(issue.rule_id)
        if rule and rule.list_only:
            continue
        if issue.verdict == Verdict.NEEDS_REVIEW:
            factor = 0.5
        elif issue.advisory:
            continue
        else:
            factor = 1.0

        if issue.severity is Severity.CRITICAL:
            penalty += settings.weight_critical * factor
        elif issue.severity is Severity.MAJOR:
            penalty += settings.weight_major * factor
        else:
            penalty += settings.weight_minor * factor

    return max(0, int(100 - penalty))


def release_decision(issues: list[Issue], qc_score: int) -> str:
    rules_map = {rule.id: rule for rule in all_rules()}
    hard_fails = [
        issue for issue in issues
        if issue.verdict == Verdict.FAIL
        and not issue.advisory
        and not (rules_map.get(issue.rule_id) and rules_map[issue.rule_id].list_only)
    ]
    has_critical = any(issue.severity is Severity.CRITICAL for issue in hard_fails)
    if has_critical or qc_score < settings.pass_score_threshold:
        return "FAIL"
    has_review = any(issue.verdict == Verdict.NEEDS_REVIEW for issue in issues)
    if has_review and qc_score < 85:
        return "NEEDS_REVIEW"
    return "PASS"


def rule_lookup() -> dict[str, Rule]:
    return {rule.id: rule for rule in all_rules()}
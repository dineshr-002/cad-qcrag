"""End-to-end pipeline: one drawing in, full QCResult out.

Wires the seven stages from implement.txt:
  1-2 extract -> 3 rules -> 4 issues -> 5 RAG enrich -> 6 annotate
  -> 7 score/decide -> downloadable outputs.
"""
from __future__ import annotations

import hashlib
import json
import logging
import sys
import time
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from app.config import settings
from app.models import QCResult
from app.pipeline.annotate import annotate
from app.pipeline.boxes import bbox_to_box_2d, sanitize_box_2d
from app.pipeline.enrich import enrich_issues
from app.pipeline.extract import extract_drawing, locate_issue_on_drawing
from app.pipeline.imaging import load_as_image
from app.pipeline.report import build_annotated_pdf, build_qc_report_pdf, write_json
from app.pipeline.validate import (
    count_by_severity,
    release_decision,
    run_rules,
    score,
)


def _file_hash(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _cache_paths(file_hash: str) -> tuple[Path, Path]:
    drawing_id = file_hash[:12]
    out_dir = Path(settings.output_dir) / drawing_id
    return out_dir, out_dir / "_result_cache.json"


log = logging.getLogger("cad.pipeline")
if not log.handlers:
    _h = logging.StreamHandler(sys.stdout)
    _h.setFormatter(logging.Formatter("%(asctime)s INFO [%(name)s] %(message)s", "%H:%M:%S"))
    log.addHandler(_h)
    log.setLevel(logging.INFO)
    log.propagate = False


@contextmanager
def _stage(name: str):
    log.info("START %s", name)
    t0 = time.perf_counter()
    try:
        yield
        log.info("DONE  %s (%.2fs)", name, time.perf_counter() - t0)
    except Exception as exc:
        log.error("FAIL  %s (%.2fs) %s: %s", name, time.perf_counter() - t0, type(exc).__name__, exc)
        raise


def analyze(file_path: str | Path) -> QCResult:
    file_hash = _file_hash(file_path)
    drawing_id = file_hash[:12]
    out_dir, cache_path = _cache_paths(file_hash)
    out_dir.mkdir(parents=True, exist_ok=True)
    t_start = time.perf_counter()
    log.info("ANALYZE start id=%s file=%s", drawing_id, Path(file_path).name)

    if settings.enable_result_cache and cache_path.exists():
        try:
            payload = json.loads(cache_path.read_text(encoding="utf-8"))
            if payload.get("cache_version") == settings.qc_cache_version:
                result = QCResult.model_validate(payload["result"])
                log.info("ANALYZE cache hit id=%s total=%.2fs", drawing_id, time.perf_counter() - t_start)
                return result
        except Exception:
            log.warning("cache read failed for %s; recomputing", drawing_id)

    with _stage("Stage 1-2 load + Gemini vision extraction"):
        image = load_as_image(file_path)
        extracted = extract_drawing(image)

    with _stage("Stage 3-4 rule engine (55 rules) -> issues"):
        issues = run_rules(extracted)
    log.info("Rule engine produced %d issue(s)", len(issues))

    with _stage(f"Stage 5 RAG enrich ({len(issues)} Gemini explain call(s))"):
        references = enrich_issues(issues)

    with _stage("Stage 5b locate issue callouts"):
        missing = []
        direct_boxes = 0
        for issue in issues:
            issue.box_2d = bbox_to_box_2d(issue.bbox)
            if issue.box_2d:
                direct_boxes += 1
            else:
                missing.append(issue)

        if missing:
            with ThreadPoolExecutor(max_workers=min(6, len(missing))) as pool:
                future_map = {
                    pool.submit(
                        locate_issue_on_drawing,
                        image,
                        issue.title,
                        issue.category,
                        location_hint=issue.location_key,
                        issue_detail=issue.detail,
                        evidence_hint=issue.evidence.found if issue.evidence else None,
                    ): issue
                    for issue in missing
                }
                for future in as_completed(future_map):
                    issue = future_map[future]
                    try:
                        issue.box_2d = sanitize_box_2d(future.result())
                    except Exception:
                        issue.box_2d = None

        resolved_boxes = sum(1 for issue in issues if issue.box_2d)
        unresolved_boxes = len(issues) - resolved_boxes
        log.info(
            "Callout locations: direct=%s located=%s unresolved=%s",
            direct_boxes,
            resolved_boxes,
            unresolved_boxes,
        )

    with _stage("Stage 7 score + release decision"):
        qc_score = score(issues)
        counts = count_by_severity(issues)
        status = release_decision(issues, qc_score)
        needs_review_count = sum(1 for issue in issues if issue.verdict and issue.verdict.value == "Needs Review")
    log.info(
        "Decision: status=%s score=%s critical=%s major=%s minor=%s review=%s",
        status,
        qc_score,
        counts.get("Critical", 0),
        counts.get("Major", 0),
        counts.get("Minor", 0),
        needs_review_count,
    )

    with _stage("Stage 6 annotate drawing"):
        annotated_path = annotate(
            image,
            extracted,
            issues,
            out_dir / "annotated.png",
            score=qc_score,
            release_status=status,
        )

    result = QCResult(
        drawing_id=drawing_id,
        drawing_type=extracted.drawing_type,
        release_status=status,
        score=qc_score,
        counts=counts,
        needs_review_count=needs_review_count,
        issues=issues,
        extracted=extracted,
        references=references,
        annotated_image_path=annotated_path,
    )

    with _stage("Outputs write JSON + QC report PDF + annotated PDF"):
        json_path = write_json(result, out_dir / "result.json")
        report_pdf = build_qc_report_pdf(result, out_dir / "qc_report.pdf")
        annotated_pdf = build_annotated_pdf(annotated_path, out_dir / "annotated.pdf")
    result.downloads = {
        "annotated_pdf": annotated_pdf,
        "qc_report_pdf": report_pdf,
        "json": json_path,
        "annotated_image": annotated_path,
    }

    if settings.enable_result_cache:
        cache_payload = {
            "cache_version": settings.qc_cache_version,
            "result": result.to_public(),
        }
        cache_path.write_text(json.dumps(cache_payload, ensure_ascii=True, indent=2), encoding="utf-8")

    log.info("ANALYZE done id=%s status=%s score=%s total=%.2fs", drawing_id, status, qc_score, time.perf_counter() - t_start)
    return result

"""FastAPI application: upload a drawing, get the full QC result.

Endpoints:
  GET  /                  -> upload UI
  POST /analyze           -> run the pipeline on an uploaded drawing
  POST /retrieve-context  -> RAG retrieval by rule_id (rag.md Step 9)
  GET  /download/{id}/{kind} -> fetch a generated artifact
  GET  /health
"""
from __future__ import annotations

import logging
import shutil
import uuid
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel

from app.auth import router as auth_router
from app.config import settings
from app.pipeline.orchestrator import analyze
from app.rag.retrieve import retrieve_for_rule

if not logging.getLogger().handlers:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%H:%M:%S",
    )

log = logging.getLogger("cad.api")

app = FastAPI(title="CAD Drawing QC", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)

ALLOWED = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}
STATIC = Path(__file__).parent / "static"


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (STATIC / "index.html").read_text(encoding="utf-8")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "gemini_key_set": bool(settings.resolved_api_key)}


@app.post("/analyze")
async def analyze_endpoint(file: UploadFile = File(...)) -> JSONResponse:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED:
        log.warning("Rejected upload '%s': unsupported type '%s'", file.filename, suffix)
        raise HTTPException(400, f"Unsupported file type '{suffix}'. Allowed: {sorted(ALLOWED)}")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    tmp = upload_dir / f"{uuid.uuid4().hex}{suffix}"

    size = 0
    log.info(
        "Upload received: name=%s type=%s temp=%s",
        file.filename or "<unnamed>",
        file.content_type or "<unknown>",
        tmp.name,
    )
    with tmp.open("wb") as f:
        while chunk := await file.read(1 << 20):
            size += len(chunk)
            if size > settings.max_upload_mb * 1024 * 1024:
                f.close()
                tmp.unlink(missing_ok=True)
                log.warning(
                    "Upload rejected: name=%s size=%.2fMB exceeds %sMB",
                    file.filename or "<unnamed>",
                    size / (1024 * 1024),
                    settings.max_upload_mb,
                )
                raise HTTPException(413, f"File exceeds {settings.max_upload_mb} MB limit")
            f.write(chunk)
    log.info(
        "Upload saved: name=%s size=%.2fMB path=%s",
        file.filename or "<unnamed>",
        size / (1024 * 1024),
        tmp,
    )

    try:
        result = analyze(tmp)
    except Exception as exc:
        log.exception("Analyze failed for '%s': %s", file.filename or tmp.name, exc)
        raise HTTPException(502, detail=str(exc))
    finally:
        tmp.unlink(missing_ok=True)
        log.info("Temporary upload removed: %s", tmp.name)

    log.info(
        "Analyze complete: drawing_id=%s status=%s score=%s findings=%s annotated=%s",
        result.drawing_id,
        result.release_status,
        result.score,
        len(result.issues),
        result.annotated_image_path,
    )

    return JSONResponse(result.to_public())


class RetrieveRequest(BaseModel):
    rule_id: str


@app.post("/retrieve-context")
def retrieve_context(req: RetrieveRequest) -> dict:
    return retrieve_for_rule(req.rule_id)


@app.get("/download/{drawing_id}/{kind}")
def download(drawing_id: str, kind: str) -> FileResponse:
    mapping = {
        "annotated_pdf": ("annotated.pdf", "application/pdf"),
        "qc_report_pdf": ("qc_report.pdf", "application/pdf"),
        "json": ("result.json", "application/json"),
        "annotated_image": ("annotated.png", "image/png"),
    }
    if kind not in mapping:
        raise HTTPException(404, "Unknown artifact")
    name, media = mapping[kind]
    # Guard against path traversal via drawing_id.
    safe_id = Path(drawing_id).name
    path = Path(settings.output_dir) / safe_id / name
    if not path.exists():
        raise HTTPException(404, "Artifact not found")
    return FileResponse(path, media_type=media, filename=f"{safe_id}_{name}")

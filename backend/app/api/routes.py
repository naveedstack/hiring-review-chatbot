"""HTTP routes. Handlers are thin: validate the request, call a service, return its result.

Scoring and ranking are decided in app.core; these handlers never compute ratings or points.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field

from app.core import llm
from app.core.export import MEDIA_TYPE as XLSX_MEDIA_TYPE
from app.db import repo
from app.db.engine import session_scope
from app.db.models import FILE_NOT_ASSESSED
from app.services import pipeline, qa_service, views
from app.services.runner import REASON_TOO_LARGE, BatchRunner

router = APIRouter(prefix="/api")

_CHUNK = 1024 * 1024


def _runner(request: Request) -> BatchRunner:
    return request.app.state.runner


def _found(fn, *args):
    try:
        return fn(*args)
    except views.NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


async def _read_capped(upload: UploadFile, limit: int) -> bytes | None:
    """The file's bytes, or None if it is larger than the limit (read no further than needed)."""
    parts, size = [], 0
    while chunk := await upload.read(_CHUNK):
        size += len(chunk)
        if size > limit:
            return None
        parts.append(chunk)
    return b"".join(parts)


@router.get("/health")
def health(request: Request) -> dict:
    s = request.app.state.settings
    return {"status": "ok", "llm_provider": s.llm_provider, "prompt_version": s.prompt_version}


@router.get("/batches")
def list_batches(request: Request) -> list[dict]:
    return views.list_batches(_runner(request).engine)


@router.post("/batches", status_code=202)
async def upload_batch(request: Request, files: list[UploadFile]) -> dict:
    """Upload several resumes at once. Returns the batch id immediately; processing continues
    in the background. Every file is listed, readable or not."""
    settings = request.app.state.settings
    runner = _runner(request)
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")
    if len(files) > settings.max_files:
        raise HTTPException(status_code=413, detail=f"At most {settings.max_files} files per upload")
    try:
        runner.client()
    except llm.LLMError as exc:
        raise HTTPException(status_code=503, detail=f"AI provider not configured: {exc}") from exc

    limit = settings.max_upload_mb * 1024 * 1024
    received: list[tuple[str, bytes | None]] = []
    for f in files:
        received.append((f.filename or "unnamed file", await _read_capped(f, limit)))

    batch_id, ids = pipeline.create_batch_with_files(runner.engine, [(n, d or b"") for n, d in received])
    to_process = []
    with session_scope(runner.engine) as s:
        for fid, (name, data) in zip(ids, received):
            if data is None:
                repo.set_file_status(s, fid, FILE_NOT_ASSESSED, REASON_TOO_LARGE.format(mb=settings.max_upload_mb))
            else:
                to_process.append((fid, name, data))
        repo.refresh_batch_status(s, batch_id)
    if to_process:
        runner.submit(batch_id, to_process)
    return {"batch_id": batch_id, "file_count": len(files)}


@router.get("/batches/{batch_id}/status")
def batch_status(request: Request, batch_id: str) -> dict:
    return _found(views.batch_status, _runner(request).engine, batch_id)


@router.get("/batches/{batch_id}/ranking")
def batch_ranking(request: Request, batch_id: str) -> dict:
    return _found(views.ranking, _runner(request).engine, batch_id)


@router.get("/batches/{batch_id}/unreadable")
def batch_unreadable(request: Request, batch_id: str) -> dict:
    return _found(views.unreadable, _runner(request).engine, batch_id)


@router.get("/batches/{batch_id}/candidates/{candidate_id}")
def candidate_detail(request: Request, batch_id: str, candidate_id: int) -> dict:
    return _found(views.candidate_detail, _runner(request).engine, batch_id, candidate_id)


@router.get("/batches/{batch_id}/export.xlsx")
def export_batch(request: Request, batch_id: str) -> Response:
    """Excel workbook for a finished batch: Ranking, Evidence and Scoring Rules tabs."""
    try:
        name, content = _found(views.export_workbook, _runner(request).engine, batch_id)
    except views.NotReady as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return Response(content=content, media_type=XLSX_MEDIA_TYPE,
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.post("/batches/{batch_id}/retry", status_code=202)
def retry_failed(request: Request, batch_id: str) -> dict:
    """Re-run AI extraction for files that failed because of the AI (quota, errors)."""
    runner = _runner(request)
    _found(views.batch_status, runner.engine, batch_id)
    try:
        queued = runner.retry(batch_id)
    except llm.LLMError as exc:
        raise HTTPException(status_code=503, detail=f"AI provider not configured: {exc}") from exc
    return {"batch_id": batch_id, "queued": queued}


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    candidate_id: int | None = Field(default=None, description="Ask about this candidate only.")


def _qa(request: Request) -> qa_service.QAService:
    return request.app.state.qa


@router.post("/batches/{batch_id}/ask")
def ask(request: Request, batch_id: str, body: AskRequest) -> dict:
    """Question about one candidate (candidate_id, or a name in the question) or the whole batch.
    Returns the answer, or status "running" with an answer_id to poll. Never changes a score."""
    try:
        return _qa(request).ask(batch_id, body.question, body.candidate_id)
    except qa_service.NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except qa_service.BatchNotReady as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/batches/{batch_id}/answers")
def answer_history(request: Request, batch_id: str) -> list[dict]:
    try:
        return _qa(request).history(batch_id)
    except qa_service.NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/batches/{batch_id}/answers/{answer_id}")
def get_answer(request: Request, batch_id: str, answer_id: str) -> dict:
    try:
        return _qa(request).get(batch_id, answer_id)
    except qa_service.NotFound as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

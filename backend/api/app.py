"""API interna do Trajectory Analyzer.

Ela existe por um motivo so: deixar o Python (OpenCV, NumPy, SciPy) fazer o
trabalho pesado enquanto a interface cuida apenas do que o usuario ve.

Seguranca (requisito 16):
  * escuta em 127.0.0.1, ou seja, so o proprio computador acessa;
  * CORS restrito a origem local;
  * nenhuma rota administrativa, nenhuma rota de leitura livre de arquivos;
  * os caminhos de arquivo saem sempre de `media_service`, nunca do usuario.
"""

from __future__ import annotations

import traceback
from pathlib import Path
from typing import Any, Dict

from fastapi import FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from ..calculations.analysis import analyze
from ..core.config import settings
from ..core.security import SecurityError
from ..graphs import graph_data
from ..image_processing import image_service
from ..media.media_service import media_service
from ..object_tracking.base import BoundingBox, TrackerError
from ..object_tracking.opencv_tracker import get_tracker
from ..physics import constants
from ..storage.repository import repository
from ..video_processing import video_service
from .schemas import (AnalysisRequest, ChartRequest, SaveAnalysisRequest,
                      TrackRequest)

app = FastAPI(title="Trajectory Analyzer API", version="1.0.0",
              docs_url="/api/docs", redoc_url=None)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[f"http://{settings.host}:{settings.port}",
                   f"http://localhost:{settings.port}"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Tratamento de erros: o usuario nunca ve um stack trace
# ---------------------------------------------------------------------------

@app.exception_handler(SecurityError)
async def _security_error(_: Request, exc: SecurityError):
    return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.exception_handler(video_service.VideoError)
async def _video_error(_: Request, exc: video_service.VideoError):
    return JSONResponse(status_code=400, content={
        "ok": False, "error": str(exc),
        "hint": "Tente outro arquivo ou converta o vídeo para MP4."})


@app.exception_handler(image_service.ImageError)
async def _image_error(_: Request, exc: image_service.ImageError):
    return JSONResponse(status_code=400, content={"ok": False, "error": str(exc)})


@app.exception_handler(TrackerError)
async def _tracker_error(_: Request, exc: TrackerError):
    return JSONResponse(status_code=400, content={
        "ok": False, "error": str(exc),
        "hint": "Use a marcação manual para criar a trajetória."})


@app.exception_handler(Exception)
async def _unexpected(_: Request, exc: Exception):
    traceback.print_exc()
    return JSONResponse(status_code=500, content={
        "ok": False,
        "error": "Ocorreu um erro inesperado ao processar a mídia.",
        "hint": "Tente novamente com outro arquivo ou reinicie o servidor."})


# ---------------------------------------------------------------------------
# Sistema
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {"ok": True, "version": app.version,
            "gravity_presets": constants.GRAVITY_PRESETS,
            "materials": sorted(constants.MATERIAL_DENSITIES.keys()),
            "shapes": sorted(constants.DRAG_COEFFICIENTS.keys()),
            "limits": {"max_upload_mb": settings.max_upload_mb,
                       "max_video_seconds": settings.max_video_seconds}}


# ---------------------------------------------------------------------------
# Midia
# ---------------------------------------------------------------------------

@app.post("/api/media/upload")
async def upload_media(file: UploadFile = File(...)) -> Dict[str, Any]:
    content = await file.read()
    record = media_service.save_upload(file.filename or "midia", content)
    return {"ok": True, "media": record.to_dict()}


@app.get("/api/media/{media_id}")
def media_info(media_id: str) -> Dict[str, Any]:
    record = media_service.get(media_id)
    if not record:
        raise HTTPException(status_code=404, detail="Mídia não encontrada.")
    return {"ok": True, "media": record.to_dict()}


@app.get("/api/media/{media_id}/file")
def media_file(media_id: str):
    path: Path = media_service.path_of(media_id)
    return FileResponse(path)


@app.get("/api/media/{media_id}/frame/{index}")
def media_frame(media_id: str, index: int, quality: int = Query(85, ge=40, le=98)):
    record = media_service.get(media_id)
    if not record:
        raise HTTPException(status_code=404, detail="Mídia não encontrada.")
    path = media_service.path_of(media_id)
    if record.type != "video":
        raise HTTPException(status_code=400, detail="Esta mídia não é um vídeo.")
    frame = video_service.read_frame(path, index)
    return Response(content=video_service.encode_jpeg(frame, quality),
                    media_type="image/jpeg")


@app.get("/api/media/{media_id}/candidates")
def media_candidates(media_id: str, frame: int = 0):
    record = media_service.get(media_id)
    if not record:
        raise HTTPException(status_code=404, detail="Mídia não encontrada.")
    path = media_service.path_of(media_id)
    img = (video_service.read_frame(path, frame) if record.type == "video"
           else image_service.load(path))
    return {"ok": True, "candidates": image_service.detect_candidates(img)}


@app.delete("/api/media/{media_id}")
def media_delete(media_id: str):
    return {"ok": media_service.delete(media_id)}


# ---------------------------------------------------------------------------
# Rastreamento
# ---------------------------------------------------------------------------

@app.post("/api/tracking/auto")
def tracking_auto(req: TrackRequest) -> Dict[str, Any]:
    record = media_service.get(req.media_id)
    if not record:
        raise HTTPException(status_code=404, detail="Mídia não encontrada.")
    if record.type != "video":
        raise HTTPException(status_code=400,
                            detail="O rastreamento automático exige um vídeo.")
    path = media_service.path_of(req.media_id)
    fps = float(record.info.get("fps") or 30.0)

    end = req.end_frame
    max_end = req.start_frame + settings.max_tracking_frames
    end = min(end, max_end) if end is not None else max_end

    result = get_tracker().track(
        path, BoundingBox(req.x, req.y, req.w, req.h),
        start_frame=req.start_frame, end_frame=end, step=req.step, fps=fps)

    return {"ok": True, "points": result.points, "tracker": result.tracker_name,
            "confidence": result.confidence, "message": result.message,
            "lost_at_frame": result.lost_at_frame,
            "frames_processed": result.frames_processed}


# ---------------------------------------------------------------------------
# Analise
# ---------------------------------------------------------------------------

@app.post("/api/analysis")
def run_analysis(req: AnalysisRequest) -> Dict[str, Any]:
    payload = req.model_dump()
    result = analyze(payload)
    return result


@app.post("/api/charts/png")
def chart_png(req: ChartRequest):
    png = graph_data.render_png(req.chart)
    return Response(content=png, media_type="image/png")


# ---------------------------------------------------------------------------
# Analises salvas
# ---------------------------------------------------------------------------

@app.get("/api/analyses")
def list_analyses():
    return {"ok": True, "items": repository.list()}


@app.post("/api/analyses")
def save_analysis(req: SaveAnalysisRequest):
    record = repository.save(req.model_dump())
    return {"ok": True, "id": record["id"]}


@app.get("/api/analyses/{analysis_id}")
def get_analysis(analysis_id: str):
    data = repository.get(analysis_id)
    if not data:
        raise HTTPException(status_code=404, detail="Análise não encontrada.")
    return {"ok": True, "analysis": data}


@app.delete("/api/analyses/{analysis_id}")
def delete_analysis(analysis_id: str):
    return {"ok": repository.delete(analysis_id)}


# ---------------------------------------------------------------------------
# Interface (servida pelo mesmo processo, para nao precisar de dois servidores)
# ---------------------------------------------------------------------------

if settings.frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(settings.frontend_dir), html=True),
              name="frontend")

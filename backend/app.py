"""AI Reel Studio local API and background video jobs."""

import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from agents.script_agent import create_local_storyboard, generate_script
from services.storyboard import VideoRequest, normalize_storyboard
from services.storage import create_project, get_project, list_projects, project_directory, update_project
from services.workflow import PIPELINE, run_project_pipeline
from services.comfyui import asset_path as comfy_asset_path, get_status as comfyui_status
from services.blender import get_status as blender_status
from services.audio import available_voices
from services.video_providers import get_video_provider


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
LOGGER = logging.getLogger("ai_reel_studio.api")
ROOT = Path(__file__).resolve().parents[1]
GENERATED_PUBLIC = ROOT / "frontend" / "public" / "generated"

app = FastAPI(
    title="AI Reel Studio",
    description="Local-first AI video production studio",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def home():
    return {
        "project": "AI Reel Studio",
        "status": "running",
        "message": "Local video production studio is ready",
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "features": {
            "script_generation": "Gemini with local fallback",
            "image_generation": "Local ComfyUI with a prompt cache",
            "video_rendering": "Blender Eevee, Remotion overlays, and FFmpeg",
            "voiceover": "Local Windows speech synthesis when a system voice is installed",
            "storage": "Local JSON project storage",
            "optional_video_provider": get_video_provider().describe(),
        },
    }


@app.get("/api/comfyui/status")
async def comfyui_service_status():
    return comfyui_status()


@app.get("/api/blender/status")
async def blender_service_status():
    return await run_in_threadpool(blender_status)


@app.get("/api/voices")
async def local_voices():
    return {"voices": await run_in_threadpool(available_voices)}


@app.post("/api/generate-script")
async def create_script(request: VideoRequest):
    try:
        raw = await run_in_threadpool(
            generate_script,
            request.topic,
            request.duration,
            request.language,
            request.style,
        )
        mode = "gemini"
    except Exception as error:
        LOGGER.warning("Using local script fallback: %s", error)
        raw = create_local_storyboard(request.topic, request.duration, request.language, request.style)
        mode = "local-fallback"
        raw.setdefault("fact_check_notes", []).append(
            "Gemini was unavailable. Review factual claims and add sources before publishing."
        )
    storyboard = normalize_storyboard(raw, request)
    data = storyboard.model_dump()
    data["generation_mode"] = mode
    return {"success": True, "storyboard": data, "generation_mode": mode}


@app.post("/api/generate-video", status_code=status.HTTP_202_ACCEPTED)
async def generate_video(request: VideoRequest, background_tasks: BackgroundTasks):
    project_id = uuid.uuid4().hex[:12]
    now = datetime.now(timezone.utc).isoformat()
    project = {
        "id": project_id,
        "title": request.topic,
        "topic": request.topic,
        "duration": request.duration,
        "language": request.language,
        "style": request.style,
        "render_quality": request.render_quality,
        "voice_preference": request.voice_preference,
        "three_d_enabled": request.three_d_enabled,
        "status": "queued",
        "progress": 0,
        "current_step": "queued",
        "created_at": now,
        "updated_at": now,
        "steps": [
            {"id": key, "label": label, "status": "pending", "message": "Waiting"}
            for key, label in PIPELINE
        ],
        "storyboard": None,
        "visual_assets": [],
        "visual_generation": {
            "model": "Stable Diffusion 1.5 FP16",
            "status": "queued",
            "assets_generated": 0,
            "assets_failed": 0,
        },
        "blender_generation": {
            "engine": "Blender Eevee",
            "quality": request.render_quality,
            "status": "queued",
            "frames_rendered": 0,
        },
        "blender_video_url": None,
        "blender_preview_url": None,
        "error": None,
    }
    create_project(project)
    background_tasks.add_task(run_project_pipeline, project_id, request.model_dump())
    return {"success": True, "project_id": project_id, "status": "queued"}


@app.get("/api/projects")
async def projects(limit: int = Query(default=30, ge=1, le=100)):
    return {"projects": list_projects(limit)}


@app.get("/api/projects/{project_id}/status")
async def project_status(project_id: str):
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return {
        "id": project["id"],
        "status": project["status"],
        "progress": project.get("progress", 0),
        "current_step": project.get("current_step"),
        "steps": project.get("steps", []),
        "error": project.get("error"),
        "updated_at": project.get("updated_at"),
    }


@app.get("/api/projects/{project_id}")
async def project_detail(project_id: str):
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return project


@app.get("/api/projects/{project_id}/assets/{filename}")
async def project_visual_asset(project_id: str, filename: str):
    path = comfy_asset_path(project_id, filename)
    if path is None:
        raise HTTPException(status_code=404, detail="Generated visual asset not found.")
    return FileResponse(path, media_type="image/png", filename=path.name, headers={"Cache-Control": "public, max-age=31536000, immutable"})


@app.post("/api/projects/{project_id}/retry", status_code=status.HTTP_202_ACCEPTED)
async def retry_project(project_id: str, background_tasks: BackgroundTasks):
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    if project.get("status") != "failed":
        raise HTTPException(status_code=409, detail="Only failed projects can be retried.")

    storyboard = project.get("storyboard")
    if not storyboard:
        storyboard_path = project_directory(project_id) / "storyboard.json"
        if storyboard_path.is_file():
            try:
                storyboard = json.loads(storyboard_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                storyboard = None
    if not storyboard:
        raise HTTPException(status_code=409, detail="This project has no saved storyboard to retry.")

    steps = [
        {"id": key, "label": label, "status": "pending", "message": "Waiting"}
        for key, label in PIPELINE
    ]
    update_project(project_id, status="queued", progress=0, current_step="queued", steps=steps, error=None)
    request_data = {
        "topic": project["topic"],
        "duration": project["duration"],
        "language": project["language"],
        "style": project["style"],
        "render_quality": project.get("render_quality", "final"),
        "voice_preference": project.get("voice_preference", "Auto"),
        "three_d_enabled": project.get("three_d_enabled", True),
    }
    background_tasks.add_task(run_project_pipeline, project_id, request_data, storyboard)
    return {"success": True, "project_id": project_id, "status": "queued", "ai_requests": 0}


@app.get("/api/projects/{project_id}/download")
async def download_project_file(
    project_id: str,
    file: Literal["video", "blender_video", "blender_preview", "contact_sheet", "thumbnail", "subtitles", "storyboard"] = "video",
):
    project = get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    files = {
        "video": ("video.mp4", "video/mp4"),
        "blender_video": ("blender-scene.mp4", "video/mp4"),
        "blender_preview": ("blender-preview.png", "image/png"),
        "contact_sheet": ("contact-sheet.jpg", "image/jpeg"),
        "thumbnail": ("thumbnail.jpg", "image/jpeg"),
        "subtitles": ("subtitles.srt", "application/x-subrip"),
        "storyboard": ("storyboard.json", "application/json"),
    }
    filename, media_type = files[file]
    path = project_directory(project_id) / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail=f"The {file} export is not ready.")
    return FileResponse(path, media_type=media_type, filename=f"{project_id}-{filename}")


GENERATED_PUBLIC.mkdir(parents=True, exist_ok=True)
app.mount("/generated", StaticFiles(directory=GENERATED_PUBLIC, check_dir=False), name="generated")

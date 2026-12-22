"""Background Blender scene construction, animation, rendering, and MP4 encoding."""

from __future__ import annotations

import json
import logging
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from typing import Callable

from config import BLENDER_EXECUTABLE, BLENDER_TEMP_DIR, BLENDER_TIMEOUT_SECONDS
from services.comfyui import release_gpu_memory
from services.storage import project_directory


LOGGER = logging.getLogger("ai_reel_studio.blender")
ROOT = Path(__file__).resolve().parents[2]
ENGINE_SCRIPT = ROOT / "backend" / "video_engine" / "blender" / "scene_builder.py"
GPU_RENDER_STATUS = BLENDER_TEMP_DIR / "gpu-render-status.json"
Progress = Callable[[int, str], None]


class BlenderError(RuntimeError):
    """Raised when Blender setup, rendering, or encoding fails."""


def _emit(callback: Progress | None, progress: int, message: str):
    if callback:
        callback(max(0, min(100, int(progress))), message)


def get_status() -> dict:
    """Detect the installed background renderer without exposing local paths."""
    if not BLENDER_EXECUTABLE.is_file():
        return {"installed": False, "version": None, "engine": "Eevee", "gpu_render_tested": False}
    try:
        result = subprocess.run(
            [str(BLENDER_EXECUTABLE), "--version"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=12,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"installed": True, "version": None, "engine": "Eevee", "gpu_render_tested": False, "error": str(error)[:240]}
    version = next((line.strip() for line in result.stdout.splitlines() if line.startswith("Blender ")), None)
    gpu_test = {}
    try:
        candidate = json.loads(GPU_RENDER_STATUS.read_text(encoding="utf-8"))
        if candidate.get("engine") == "Blender Eevee" and candidate.get("blender_version") == version:
            gpu_test = candidate
    except (OSError, json.JSONDecodeError, AttributeError):
        pass
    return {
        "installed": result.returncode == 0,
        "version": version,
        "engine": "Eevee",
        "gpu_render_tested": bool(gpu_test),
        "gpu_name": gpu_test.get("gpu_name"),
        "gpu_tested_at": gpu_test.get("tested_at"),
        "mode": "background",
    }


def _record_gpu_render(version: str | None, gpu_name: str | None, engine: str) -> None:
    """Persist evidence of a successful Eevee render for the status endpoint."""
    if engine != "Blender Eevee" or not version or not gpu_name:
        return
    BLENDER_TEMP_DIR.mkdir(parents=True, exist_ok=True)
    GPU_RENDER_STATUS.write_text(json.dumps({
        "engine": engine,
        "blender_version": version,
        "gpu_name": gpu_name,
        "tested_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }, indent=2), encoding="utf-8")


def _run_blender(phase: str, job_path: Path, callback: Progress | None, start: int, span: int) -> list[str]:
    command = [str(BLENDER_EXECUTABLE), "--background", "--factory-startup", "--python", str(ENGINE_SCRIPT), "--", str(job_path)]
    environment = os.environ.copy()
    user_config = BLENDER_TEMP_DIR / "user-config"
    user_scripts = BLENDER_TEMP_DIR / "user-scripts"
    for directory in (BLENDER_TEMP_DIR, user_config, user_scripts):
        directory.mkdir(parents=True, exist_ok=True)
    environment["TEMP"] = str(BLENDER_TEMP_DIR)
    environment["TMP"] = str(BLENDER_TEMP_DIR)
    environment["BLENDER_USER_CONFIG"] = str(user_config)
    environment["BLENDER_USER_SCRIPTS"] = str(user_scripts)

    try:
        process = subprocess.Popen(
            command,
            cwd=str(BLENDER_EXECUTABLE.parent),
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
    except OSError as error:
        raise BlenderError(f"Could not start Blender: {error}") from error

    messages: queue.Queue[str | None] = queue.Queue()

    def collect_output():
        try:
            assert process.stdout is not None
            for line in process.stdout:
                messages.put(line.rstrip())
        finally:
            messages.put(None)

    reader = threading.Thread(target=collect_output, daemon=True)
    reader.start()
    deadline = time.monotonic() + BLENDER_TIMEOUT_SECONDS
    log_tail: deque[str] = deque(maxlen=90)
    full_log: list[str] = []
    reader_finished = False
    traceback_seen = False
    while not reader_finished or process.poll() is None:
        if time.monotonic() > deadline:
            process.kill()
            process.wait(timeout=5)
            raise BlenderError(f"Blender {phase} exceeded the {BLENDER_TIMEOUT_SECONDS}-second render limit.")
        try:
            line = messages.get(timeout=0.8)
        except queue.Empty:
            continue
        if line is None:
            reader_finished = True
            continue
        if line:
            log_tail.append(line)
            full_log.append(line)
            if line.startswith("AI_REEL:PROGRESS:"):
                _, _, value, detail = (line.split(":", 3) + [""])[:4]
                try:
                    _emit(callback, start + span * int(value) // 100, detail or "Rendering Blender frames")
                except ValueError:
                    pass
            elif line.startswith("AI_REEL:SCENE_BUILT:"):
                _emit(callback, start + 3, line.partition(":")[2].replace(":", " — "))
            elif line.startswith("AI_REEL:BLEND_SAVED:"):
                _emit(callback, start + max(1, span // 3), "Blender scene saved; rendering a composition preview")
            elif line.startswith("AI_REEL:RENDER_START:"):
                _emit(callback, start + 2, line.partition(":")[2].replace(":", " frames at "))
            elif line.startswith("AI_REEL:RENDER_COMPLETE"):
                _emit(callback, start + span, "Blender animation frames rendered")
            elif "Traceback (most recent call last)" in line:
                traceback_seen = True
                LOGGER.error("Blender %s reported a traceback", phase)
    exit_code = process.wait()
    output = list(log_tail)
    (job_path.parent / f"blender-{phase.replace(' ', '-')}.log").write_text("\n".join(full_log), encoding="utf-8")
    if exit_code != 0 or traceback_seen:
        raise BlenderError(f"Blender {phase} failed: {' '.join(output[-16:])[-2600:]}")
    return output


def _encode_frames(frames_dir: Path, output_path: Path, quality: str, callback: Progress | None) -> dict:
    ffmpeg = shutil.which("ffmpeg.exe") or shutil.which("ffmpeg")
    if not ffmpeg:
        fallback = ROOT / "frontend" / "node_modules" / "@remotion" / "compositor-win32-x64-msvc" / "ffmpeg.exe"
        ffmpeg = str(fallback) if fallback.is_file() else None
    if not ffmpeg:
        raise BlenderError("FFmpeg is unavailable; Blender rendered the frames, but the MP4 could not be encoded.")
    frames = list(frames_dir.glob("frame_*.png"))
    if len(frames) < 30:
        raise BlenderError(f"Blender produced only {len(frames)} frames; the scene render is incomplete.")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    preset = "ultrafast" if quality == "preview" else "medium"
    crf = "22" if quality == "preview" else "18"
    command = [
        str(ffmpeg), "-hide_banner", "-loglevel", "error", "-y",
        "-framerate", "30", "-start_number", "0", "-i", str(frames_dir / "frame_%04d.png"),
        "-an", "-c:v", "libx264", "-preset", preset, "-crf", crf, "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", str(output_path),
    ]
    try:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                   encoding="utf-8", errors="replace", bufsize=1)
    except OSError as error:
        raise BlenderError(f"Could not start FFmpeg: {error}") from error
    total = max(len(frames), 1)
    for line in process.stdout or []:
        line = line.strip()
        if line.startswith("frame="):
            try:
                frame = int(line.partition("=")[2])
                _emit(callback, 94 + min(5, 5 * frame // total), f"Encoding MP4 ({frame}/{total} frames)")
            except ValueError:
                pass
    code = process.wait()
    if code != 0 or not output_path.is_file() or output_path.stat().st_size < 100_000:
        raise BlenderError("FFmpeg could not encode the Blender image sequence into a valid MP4.")
    return {"frames": len(frames), "file_size_bytes": output_path.stat().st_size}


def _remove_render_frames(frames_dir: Path):
    root = BLENDER_TEMP_DIR.resolve()
    target = frames_dir.resolve()
    if root not in target.parents or target == root:
        raise BlenderError("Refusing to clean a render directory outside Blender's Disk D temporary folder.")
    shutil.rmtree(target, ignore_errors=True)


def _project_job(project_id: str, storyboard: dict, quality: str):
    if not BLENDER_EXECUTABLE.is_file():
        raise BlenderError("The configured Blender background executable was not found.")
    if not ENGINE_SCRIPT.is_file():
        raise BlenderError("The deterministic Blender scene-builder script is missing from the project.")
    project_dir = project_directory(project_id)
    project_dir.mkdir(parents=True, exist_ok=True)
    workspace = BLENDER_TEMP_DIR / "ai-reel-studio" / project_id
    frames_dir = workspace / "frames"
    workspace.mkdir(parents=True, exist_ok=True)
    blend_path = project_dir / "scene.blend"
    preview_path = workspace / "scene-preview.png"
    scene_video_path = project_dir / "blender-scene.mp4"
    job_path = workspace / "job.json"
    payload = {
        "storyboard": storyboard,
        "blend_path": str(blend_path),
        "preview_path": str(preview_path),
        "frames_path": str(frames_dir),
        "quality": quality,
    }
    return project_dir, frames_dir, blend_path, scene_video_path, (payload, job_path, preview_path)


def build_project_scene(project_id: str, storyboard: dict, quality: str = "final", callback: Progress | None = None) -> dict:
    """Construct and save a reusable .blend scene plus a practical still preview."""
    status = get_status()
    if not status.get("installed"):
        raise BlenderError("The configured Blender background executable was not found or failed its version check.")
    project_dir, _, blend_path, _, detail = _project_job(project_id, storyboard, quality)
    payload, job_path, preview_path = detail
    started = time.monotonic()
    payload["phase"] = "build"
    job_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _emit(callback, 1, "Building reusable 3D hardware, circuit paths, materials, and lighting")
    build_log = _run_blender("scene construction", job_path, callback, 1, 6)
    if not blend_path.is_file():
        raise BlenderError("Blender exited without saving the procedural scene file.")
    if preview_path.is_file():
        shutil.copy2(preview_path, project_dir / "blender-preview.png")
    return {
        "status": "complete",
        "engine": "Blender Eevee",
        "blender_version": status.get("version"),
        "quality": quality,
        "scene_file": blend_path.name,
        "preview": (project_dir / "blender-preview.png").name if (project_dir / "blender-preview.png").is_file() else None,
        "build_seconds": round(time.monotonic() - started, 2),
        "build_log_tail": build_log[-6:],
    }


def render_project_animation(project_id: str, storyboard: dict, quality: str = "final",
                             callback: Progress | None = None) -> dict:
    """Animate the saved scene to actual voice timings and render image frames."""
    status = get_status()
    if not status.get("installed"):
        raise BlenderError("The configured Blender background executable was not found or failed its version check.")
    project_dir, frames_dir, blend_path, scene_video_path, detail = _project_job(project_id, storyboard, quality)
    payload, job_path, _ = detail
    if not blend_path.is_file():
        raise BlenderError("Build the Blender scene before starting its animation render.")
    payload["phase"] = "render"
    vram_status = release_gpu_memory()
    payload["engine"] = "BLENDER_EEVEE" if vram_status.get("ready") else "CYCLES"
    job_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _remove_render_frames(frames_dir)
    started = time.monotonic()
    _emit(callback, 1, "Animating one continuous camera path to the measured narration timings")
    if payload["engine"] == "CYCLES":
        LOGGER.warning("ComfyUI did not release enough VRAM; using the conservative CPU Cycles renderer")
        _emit(callback, 2, "GPU memory is busy; rendering safely on CPU with Cycles")
        render_log = _run_blender("CPU Cycles low-VRAM render", job_path, callback, 2, 88)
        engine = "Blender Cycles CPU fallback"
    else:
        try:
            render_log = _run_blender("animation render", job_path, callback, 1, 88)
            engine = "Blender Eevee"
        except BlenderError as eevee_error:
            LOGGER.warning("Eevee animation failed; retrying on CPU Cycles: %s", eevee_error)
            _remove_render_frames(frames_dir)
            payload["engine"] = "CYCLES"
            job_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            _emit(callback, 2, "Eevee failed; retrying with conservative CPU Cycles settings")
            render_log = _run_blender("CPU Cycles fallback", job_path, callback, 2, 88)
            engine = "Blender Cycles CPU fallback"
    encoded = _encode_frames(frames_dir, scene_video_path, quality, callback)
    _remove_render_frames(frames_dir)
    _record_gpu_render(status.get("version"), vram_status.get("gpu_name"), engine)
    elapsed = round(time.monotonic() - started, 2)
    _emit(callback, 99, "3D animation encoded; adding timed overlays and audio in Remotion")
    return {
        "status": "complete",
        "engine": engine,
        "blender_version": status.get("version"),
        "quality": quality,
        "scene_file": blend_path.name,
        "scene_video": scene_video_path.name,
        "preview": (project_dir / "blender-preview.png").name if (project_dir / "blender-preview.png").is_file() else None,
        "frames_rendered": encoded["frames"],
        "render_resolution": "1080x1920" if quality == "final" else "540x960",
        "rendered_seconds": round(encoded["frames"] / 30, 2),
        "file_size_bytes": encoded["file_size_bytes"],
        "elapsed_seconds": elapsed,
        "gpu_memory": vram_status,
        "render_log_tail": render_log[-6:],
    }


def render_project(project_id: str, storyboard: dict, quality: str = "final", callback: Progress | None = None) -> dict:
    """Convenience entry point for a complete build and render cycle."""
    build_result = build_project_scene(project_id, storyboard, quality, callback)
    render_result = render_project_animation(project_id, storyboard, quality, callback)
    return {**build_result, **render_result}


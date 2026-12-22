"""Background orchestration for script, voice, render, and quality jobs."""

import json
import logging
import math
import re
import shutil
import subprocess
from pathlib import Path

from agents.script_agent import create_local_storyboard, generate_script
from config import AI_REEL_STUDIO_API_URL, COMFYUI_MODEL_NAME
from services.audio import prepare_project_audio
from services.visual_assets import generate_project_assets
from services.blender import BlenderError, build_project_scene, render_project_animation
from services.quality import create_contact_sheet, inspect_video
from services.storyboard import Storyboard, VideoRequest, normalize_storyboard
from services.storage import get_project, project_directory, update_project


LOGGER = logging.getLogger("ai_reel_studio.workflow")
ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
PIPELINE = (
    ("research", "Research Agent"),
    ("script", "Script Agent"),
    ("storyboard", "Storyboard Agent"),
    ("visual", "ComfyUI Supporting Assets"),
    ("scene3d", "3D Scene Generation"),
    ("voice", "Voiceover"),
    ("animation", "3D Animation"),
    ("render", "Final Rendering"),
    ("quality", "Quality Check"),
)


def _update_step(project_id: str, key: str, state: str, message: str, progress: int) -> None:
    project = update_project(project_id)
    steps = project.get("steps", [])
    for step in steps:
        if step["id"] == key:
            step.update(status=state, message=message)
        elif state == "running" and step["status"] == "running":
            step.update(status="complete", message="Complete")
    project_status = "processing" if state in ("running", "complete") else state
    update_project(project_id, steps=steps, status=project_status, progress=progress, current_step=key)


def _format_srt_time(seconds: float) -> str:
    total_ms = max(0, int(seconds * 1000))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, milliseconds = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"


def _write_subtitles(project_id: str, scenes: list[dict]) -> Path:
    elapsed = 0.0
    cues = []
    for index, scene in enumerate(scenes, start=1):
        duration = float(scene["duration_seconds"])
        narration = str(scene.get("narration", "")).strip()
        start = elapsed
        speech_duration = min(duration, float(scene.get("audio_duration_seconds") or duration))
        end = elapsed + speech_duration
        if narration:
            cues.append(f"{index}\n{_format_srt_time(start)} --> {_format_srt_time(end)}\n{narration}\n")
        # Preserve each scene's visual hold after the voice ends so the next
        # subtitle begins at the same frame as its Remotion sequence.
        elapsed += duration
    path = project_directory(project_id) / "subtitles.srt"
    path.write_text("\n".join(cues), encoding="utf-8")
    return path


def run_project_pipeline(project_id: str, request_data: dict, initial_storyboard: dict | None = None) -> None:
    """Run the full workflow away from the FastAPI request thread."""
    try:
        request = VideoRequest.model_validate(request_data)
        project_before = get_project(project_id) or {}
        _update_step(
            project_id,
            "research",
            "running",
            "Restoring the saved storyboard for a local retry." if initial_storyboard else "Checking the topic and gathering a concise fact set.",
            3,
        )
        if initial_storyboard:
            raw_storyboard = initial_storyboard
            model_error = project_before.get("model_error")
            ai_requests = project_before.get("ai_requests", 1)
        else:
            try:
                raw_storyboard = generate_script(
                    topic=request.topic,
                    duration=request.duration,
                    language=request.language,
                    style=request.style,
                )
                raw_storyboard["generation_mode"] = "gemini"
                model_error = None
                ai_requests = 1
            except Exception as error:  # API quota and model changes should not block local production.
                LOGGER.warning("Gemini storyboard request failed; using local fallback: %s", error)
                raw_storyboard = create_local_storyboard(
                    request.topic,
                    request.duration,
                    request.language,
                    request.style,
                )
                raw_storyboard.setdefault("fact_check_notes", []).append(
                    "Gemini was unavailable for this job. Review the local draft before publishing."
                )
                model_error = str(error)[:500]
                ai_requests = 1
        _update_step(
            project_id,
            "research",
            "complete",
            "Topic notes are ready." if raw_storyboard.get("generation_mode") == "gemini" else "Offline draft created; source review is recommended.",
            14,
        )

        _update_step(project_id, "script", "running", "Writing narration in the selected language.", 15)
        _update_step(project_id, "script", "complete", "Narration is ready.", 24)

        _update_step(project_id, "storyboard", "running", "Validating scene timing and required fields.", 25)
        storyboard = normalize_storyboard(raw_storyboard, request)
        scene_data = [scene.model_dump() for scene in storyboard.scenes]
        project_dir = project_directory(project_id)
        project_dir.mkdir(parents=True, exist_ok=True)
        storyboard_path = project_dir / "storyboard.json"
        storyboard_path.write_text(
            json.dumps(storyboard.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        update_project(project_id, title=storyboard.title, storyboard=storyboard.model_dump())
        _update_step(project_id, "storyboard", "complete", f"{len(scene_data)} timed scenes are ready.", 34)

        _update_step(project_id, "visual", "running", "Preparing consistent supplementary ComfyUI assets.", 34)

        def save_visual_progress(assets: list[dict]) -> None:
            generated = sum(1 for asset in assets if asset.get("status") == "complete")
            failed = sum(1 for asset in assets if asset.get("status") == "failed")
            running_asset = next((asset for asset in assets if asset.get("status") == "running"), None)
            total = max(1, len(assets))
            completed_weight = generated + failed
            if running_asset:
                completed_weight += float(running_asset.get("progress", 0)) / 100
            visual_progress = round(34 + 7 * completed_weight / total)
            visual_message = f"{generated} generated, {failed} failed, {len(assets) - generated - failed} remaining."
            if running_asset:
                visual_message = f"{running_asset.get('title')}: {running_asset.get('message')} ({running_asset.get('progress', 0)}%)."
            visual_generation = {
                "model": COMFYUI_MODEL_NAME,
                "model_display_name": "Stable Diffusion 1.5 FP16",
                "resolution": "512x512",
                "status": "complete" if generated + failed == len(assets) else "running",
                "assets_total": len(assets),
                "assets_generated": generated,
                "assets_failed": failed,
                "current_scene": running_asset.get("scene_number") if running_asset else None,
            }
            update_project(project_id, visual_assets=assets, visual_generation=visual_generation)
            _update_step(project_id, "visual", "running", visual_message, visual_progress)

        visual_assets, visual_summary = generate_project_assets(
            project_id=project_id,
            scenes=scene_data,
            style=request.style,
            on_update=save_visual_progress,
        )
        visual_message = (
            f"{visual_summary['assets_generated']} of {visual_summary['assets_total']} illustrations generated at 512x512."
        )
        if visual_summary["assets_failed"]:
            visual_message += f" {visual_summary['assets_failed']} scene(s) use the animated SVG fallback."
        update_project(
            project_id,
            visual_assets=visual_assets,
            visual_generation={**visual_summary, "status": "complete"},
        )
        _update_step(project_id, "visual", "complete", visual_message, 41)

        if request.three_d_enabled:
            _update_step(project_id, "scene3d", "running", "Building the procedural Blender environment and reusable 3D objects.", 42)

            def save_scene_progress(progress: int, message: str) -> None:
                generation = update_project(project_id).get("blender_generation", {})
                update_project(project_id, blender_generation={
                    **generation,
                    "engine": "Blender Eevee",
                    "quality": request.render_quality,
                    "status": "building",
                    "progress": progress,
                    "current_message": message,
                })
                _update_step(project_id, "scene3d", "running", message, 42 + round(progress * 0.06))

            scene_build = build_project_scene(
                project_id,
                storyboard.model_dump(),
                request.render_quality,
                save_scene_progress,
            )
            update_project(
                project_id,
                blender_generation={**scene_build, "status": "built", "progress": 100},
                blender_preview_url=f"/api/projects/{project_id}/download?file=blender_preview",
            )
            _update_step(project_id, "scene3d", "complete", "Procedural 3D objects, lighting, and a saved Blender scene are ready.", 48)
        else:
            scene_build = None
            project = update_project(project_id)
            for step in project.get("steps", []):
                if step["id"] == "scene3d":
                    step.update(status="skipped", message="3D animation was disabled in production settings.")
            update_project(project_id, steps=project.get("steps", []))

        _update_step(project_id, "voice", "running", "Generating the selected local narration and music bed.", 49)
        audio_info = prepare_project_audio(
            project_id,
            scene_data,
            request.language,
            request.duration,
            request.voice_preference,
            request.style,
        )
        for scene in scene_data:
            if scene.get("audio_duration_seconds"):
                # Let the final word finish. TTS can be slower than the estimate
                # used by the language model, so the actual video may run longer.
                scene["duration_seconds"] = max(
                    int(scene["duration_seconds"]),
                    math.ceil(float(scene["audio_duration_seconds"]) + 0.9),
                )
        storyboard_data = storyboard.model_dump()
        storyboard_data["scenes"] = scene_data
        storyboard_data["total_duration"] = sum(int(scene["duration_seconds"]) for scene in scene_data)
        storyboard = Storyboard.model_validate(storyboard_data)
        storyboard_path.write_text(
            json.dumps(storyboard.model_dump(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        update_project(project_id, storyboard=storyboard.model_dump(), final_duration=storyboard.total_duration)
        subtitles_path = _write_subtitles(project_id, scene_data)
        voice_message = (
            f"Local voiceover on {audio_info['narration_ready']} of {len(scene_data)} scenes; music and transition sound are ready."
        )
        _update_step(project_id, "voice", "complete", voice_message, 57)

        blender_result = None
        blender_video_url = None
        if request.three_d_enabled:
            _update_step(project_id, "animation", "running", "Setting a continuous camera path to the measured voice timing.", 58)

            def save_animation_progress(progress: int, message: str) -> None:
                generation = update_project(project_id).get("blender_generation", {})
                match = re.search(r"(?:Rendered frame )?(\d+)/(\d+)(?: frames)?", message)
                frames_rendered = int(match.group(1)) if match else generation.get("frames_rendered", 0)
                frames_total = int(match.group(2)) if match else generation.get("frames_total", 0)
                update_project(project_id, blender_generation={
                    **generation,
                    "status": "rendering",
                    "progress": progress,
                    "current_message": message,
                    "frames_rendered": frames_rendered,
                    "frames_total": frames_total,
                })
                _update_step(project_id, "animation", "running", message, 58 + round(progress * 0.26))

            try:
                blender_result = render_project_animation(
                    project_id,
                    storyboard.model_dump(),
                    request.render_quality,
                    save_animation_progress,
                )
            except BlenderError as error:
                update_project(project_id, blender_generation={"status": "failed", "error": str(error)[:600]})
                raise
            blender_video_url = f"/api/projects/{project_id}/download?file=blender_video"
            update_project(
                project_id,
                blender_generation={**(scene_build or {}), **blender_result},
                blender_video_url=blender_video_url,
            )
            _update_step(project_id, "animation", "complete", f"{blender_result['frames_rendered']} Eevee frames rendered with one continuous camera path.", 84)
        else:
            project = update_project(project_id)
            for step in project.get("steps", []):
                if step["id"] == "animation":
                    step.update(status="skipped", message="3D animation was disabled in production settings.")
            update_project(project_id, steps=project.get("steps", []))

        _update_step(project_id, "render", "running", "Compositing Blender footage, frame-timed typography, narration, and sound.", 85)
        project_dir = project_directory(project_id)
        props_path = project_dir / "render-props.json"
        props_path.write_text(
            json.dumps({
                "storyboard": storyboard.model_dump(),
                "apiBaseUrl": AI_REEL_STUDIO_API_URL,
                "musicUrl": audio_info["music_url"],
                "sfxUrl": audio_info["sfx_url"],
                "blenderVideoUrl": blender_video_url,
                "renderQuality": request.render_quality,
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        video_path = project_dir / "video.mp4"
        renderer = FRONTEND / "render-video.mjs"
        process = subprocess.Popen(
            ["node", str(renderer), str(props_path), str(video_path)],
            cwd=str(FRONTEND),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        render_log: list[str] = []
        last_progress = 85
        assert process.stdout is not None
        for line in process.stdout:
            line = line.rstrip()
            if not line:
                continue
            render_log.append(line)
            if len(render_log) > 40:
                render_log.pop(0)
            if line.startswith("PROGRESS:"):
                try:
                    fraction = min(1.0, max(0.0, float(line.partition(":")[2])))
                    progress = 85 + int(fraction * 10)
                    if progress > last_progress:
                        _update_step(project_id, "render", "running", "Rendering the Remotion composition.", progress)
                        last_progress = progress
                except ValueError:
                    pass
        exit_code = process.wait()
        if exit_code != 0:
            raise RuntimeError("Remotion render failed: " + "\n".join(render_log[-12:])[-3000:])

        thumbnail_path = project_dir / "thumbnail.jpg"
        ffmpeg = shutil.which("ffmpeg.exe") or shutil.which("ffmpeg")
        if ffmpeg:
            thumbnail = subprocess.run(
                [ffmpeg, "-y", "-ss", "00:00:02", "-i", str(video_path), "-frames:v", "1", "-q:v", "3", str(thumbnail_path)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=90,
                check=False,
            )
            if thumbnail.returncode != 0:
                LOGGER.warning("Thumbnail generation failed: %s", thumbnail.stderr[-800:])
        _update_step(project_id, "render", "complete", "Final MP4 compositing finished.", 95)

        _update_step(project_id, "quality", "running", "Checking the render, narration timing, codecs, blank frames, and contact sheet.", 96)
        quality = inspect_video(
            video_path,
            expected_duration=storyboard.total_duration,
            scene_count=len(scene_data),
            narration_ready=audio_info["narration_ready"],
            expected_width=1080 if request.render_quality == "final" else 540,
            expected_height=1920 if request.render_quality == "final" else 960,
        )
        contact_sheet_path = project_dir / "contact-sheet.jpg"
        contact_sheet_result = create_contact_sheet(video_path, contact_sheet_path)
        quality["contact_sheet"] = f"/api/projects/{project_id}/download?file=contact_sheet" if contact_sheet_result.get("created") else None
        quality["contact_sheet_frames"] = contact_sheet_result.get("sample_frames", 0)
        quality["warnings"].extend(audio_info.get("warnings", []))
        fictional_brief = any(word in request.topic.casefold() for word in ("story", "fiction", "कहानी", "भूत")) or "horror" in request.style.casefold()
        if not storyboard.sources and storyboard.research_notes and not fictional_brief:
            quality["warnings"].append("No source links are attached; independently verify the research notes before publishing.")
        if model_error:
            quality["warnings"].append("Gemini was unavailable during this job; review the offline draft before publishing.")
        if visual_summary["assets_failed"]:
            quality["warnings"].append(
                f"{visual_summary['assets_failed']} ComfyUI illustration(s) failed; those scenes use the editable Remotion SVG fallback."
            )
        if not quality["passed"]:
            raise RuntimeError("Quality check failed: " + "; ".join(quality["issues"]))
        _update_step(project_id, "quality", "complete", "Video checks passed.", 100)

        update_project(
            project_id,
            title=storyboard.title,
            status="complete",
            progress=100,
            current_step="complete",
            storyboard=storyboard.model_dump(),
            final_duration=storyboard.total_duration,
            generation_mode=storyboard.generation_mode,
            visual_assets=visual_assets,
            visual_generation={**visual_summary, "status": "complete"},
            blender_generation={**(scene_build or {}), **(blender_result or {"status": "disabled"})},
            blender_video_url=blender_video_url,
            blender_preview_url=(f"/api/projects/{project_id}/download?file=blender_preview" if scene_build else None),
            ai_requests=ai_requests,
            model_error=model_error,
            audio={**audio_info, "subtitles_available": subtitles_path.is_file()},
            quality=quality,
            video_url=f"/api/projects/{project_id}/download?file=video",
            thumbnail_url=f"/api/projects/{project_id}/download?file=thumbnail" if thumbnail_path.is_file() else None,
            subtitle_url=f"/api/projects/{project_id}/download?file=subtitles",
            storyboard_url=f"/api/projects/{project_id}/download?file=storyboard",
            error=None,
        )
    except Exception as error:
        LOGGER.exception("Project %s failed", project_id)
        project = update_project(project_id)
        steps = project.get("steps", [])
        for step in steps:
            if step["status"] == "running":
                step.update(status="failed", message=str(error)[:500])
        update_project(
            project_id,
            status="failed",
            current_step="failed",
            steps=steps,
            error=str(error)[:2000],
        )

"""Cohesive, prompt-cached image plans for animation-ready scene assets."""

from __future__ import annotations

import logging
from typing import Callable

from config import COMFYUI_MODEL_NAME
from services.comfyui import ComfyUIError, generate_image


LOGGER = logging.getLogger("ai_reel_studio.visual_assets")

STYLE_PRESETS = {
    "isometric tech": "warm editorial isometric technology illustration, precise geometry, matte components, calm negative space",
    "precision cutaway": "clean technical cutaway illustration, crisp layers, restrained annotation-free engineering geometry",
    "warm editorial": "warm editorial illustration, expressive simple forms, tactile paper finish, purposeful visual metaphor",
    "horror noir": "cinematic Indian horror film still, atmospheric practical lighting, deep shadows, restrained crimson and amber highlights, unsettling but non-graphic composition",
}

NEGATIVE_PROMPT = (
    "text, letters, numbers, labels, typography, logos, watermark, frame, border, collage, "
    "unrelated objects, extra components, tangled wires, impossible connections, distorted geometry, "
    "photorealistic people, duplicate subject, cluttered background, oversaturated neon"
)


def build_visual_style_profile(style: str) -> dict[str, str]:
    name = style.strip() or "Cinematic editorial"
    preset = STYLE_PRESETS.get(name.casefold(), f"{name}, consistently applied across a cinematic short-form video")
    return {
        "name": name,
        "illustration": preset,
        "palette": "a cohesive palette suited to the subject and requested visual direction",
        "lighting": "motivated scene lighting suited to the location, genre, and mood",
        "materials": "tactile, scene-appropriate surfaces with clear subject separation",
        "composition": "one scene-specific focal subject, clear silhouette, deliberate depth and readable framing",
        "background": "a location-specific setting with cinematic depth",
    }


def _plan_dict(scene: dict) -> dict:
    plan = scene.get("visual_plan") or {}
    if hasattr(plan, "model_dump"):
        plan = plan.model_dump()
    return plan if isinstance(plan, dict) else {}


def make_image_prompt(scene: dict, profile: dict[str, str]) -> str:
    plan = _plan_dict(scene)
    scene_description = str(scene.get("visual_description") or scene.get("title") or "").strip()
    authored_prompt = str(plan.get("image_prompt") or "").strip()
    details = plan.get("important_details") or []
    if not isinstance(details, list):
        details = [str(details)]
    details = [str(value).strip() for value in details if str(value).strip()][:6]
    parts = [
        profile["illustration"],
        f"Subject: {plan.get('subject') or scene_description}",
        f"Scene: {scene_description}",
        f"Environment: {plan.get('environment') or 'A quiet editorial technology studio'}",
        f"Perspective: {plan.get('perspective') or 'Three-quarter isometric technical view'}",
        f"Composition: {plan.get('composition') or profile['composition']}",
        f"Lighting: {plan.get('lighting') or profile['lighting']}",
        f"Palette: {plan.get('colour_palette') or profile['palette']}",
        f"Background: {plan.get('background') or profile['background']}",
    ]
    if details:
        parts.append("Important visual details: " + "; ".join(details))
    if authored_prompt:
        parts.append("Storyboard image direction: " + authored_prompt)
    parts.extend([
        "Cohesive visual style profile: " + ", ".join(profile.values()),
        "Single scene illustration for a vertical 9:16 reel, keep all story-critical subjects inside the central half of the square frame, no written words or logos.",
    ])
    return ", ".join(parts)[:3000]


def create_asset_records(scenes: list[dict]) -> list[dict]:
    return [
        {
            "scene_number": index + 1,
            "title": str(scene.get("title") or f"Scene {index + 1}"),
            "status": "queued",
            "progress": 0,
            "message": "Waiting for the local image worker",
            "url": None,
            "cache_hit": False,
            "error": None,
        }
        for index, scene in enumerate(scenes)
    ]


def generate_project_assets(
    project_id: str,
    scenes: list[dict],
    style: str,
    on_update: Callable[[list[dict]], None],
) -> tuple[list[dict], dict]:
    """Generate one precise illustration per scene, sequentially on the GPU."""
    profile = build_visual_style_profile(style)
    assets = create_asset_records(scenes)
    on_update(assets)
    success_count = 0
    failed_count = 0

    for index, scene in enumerate(scenes):
        asset = assets[index]
        asset["status"] = "running"
        asset["message"] = "Preparing the scene-specific illustration"
        on_update(assets)
        prompt = make_image_prompt(scene, profile)

        def progress(value: int, message: str, current_index=index, current_asset=asset) -> None:
            current_asset["progress"] = value
            current_asset["message"] = message
            completed_fraction = (current_index + value / 100) / max(1, len(scenes))
            current_asset["project_progress"] = round(completed_fraction * 100)
            on_update(assets)

        try:
            image_path, cache_hit, prompt_hash = generate_image(
                project_id=project_id,
                scene_number=index + 1,
                prompt=prompt,
                negative_prompt=NEGATIVE_PROMPT,
                on_progress=progress,
            )
            asset.update(
                status="complete",
                progress=100,
                message="Reused a cached image" if cache_hit else "Image generated and saved on Disk D",
                url=f"/api/projects/{project_id}/assets/{image_path.name}",
                cache_hit=cache_hit,
                prompt_hash=prompt_hash,
                error=None,
            )
            scene["visual_asset_url"] = asset["url"]
            success_count += 1
        except ComfyUIError as error:
            LOGGER.warning("Project %s scene %s image generation failed: %s", project_id, index + 1, error)
            asset.update(status="failed", progress=0, message="Vector fallback will be used", error=str(error)[:500])
            failed_count += 1
        on_update(assets)

    summary = {
        "model": COMFYUI_MODEL_NAME,
        "model_display_name": "Stable Diffusion 1.5 FP16",
        "resolution": "512x512",
        "assets_total": len(assets),
        "assets_generated": success_count,
        "assets_failed": failed_count,
        "cache_hits": sum(1 for asset in assets if asset.get("cache_hit")),
        "style_profile": profile,
    }
    return assets, summary


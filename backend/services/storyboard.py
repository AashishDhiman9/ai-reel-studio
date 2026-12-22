"""Storyboard validation and normalization shared by the API and renderer."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from agents.script_agent import MICROCHIP_SOURCES, create_local_storyboard


VISUAL_TYPES = {
    "transformation", "crystal", "wafer", "transistor", "binary",
    "circuit", "device", "network", "energy", "chip", "image",
}


class VisualPlan(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    subject: str = Field(default="", max_length=240)
    environment: str = Field(default="", max_length=240)
    perspective: str = Field(default="", max_length=180)
    composition: str = Field(default="", max_length=240)
    lighting: str = Field(default="", max_length=180)
    colour_palette: str = Field(default="", max_length=160)
    background: str = Field(default="", max_length=200)
    important_details: list[str] = Field(default_factory=list, max_length=12)
    required_layers: list[str] = Field(default_factory=list, max_length=8)
    camera_movement: str = Field(default="Slow camera push with gentle parallax.", max_length=240)
    image_prompt: str = Field(default="", max_length=1800)


class SceneObjectPlan(BaseModel):
    """Allowlisted geometry instructions; this data never executes as Python."""

    model_config = ConfigDict(str_strip_whitespace=True)

    kind: Literal[
        "smartphone", "computer", "board", "processor", "silicon", "crystal",
        "transistor", "signal", "binary", "chip", "sensor", "robot", "mechanical", "generic",
    ] = "generic"
    label: str = Field(default="", max_length=80)
    position: list[float] = Field(default_factory=lambda: [0.0, 0.0, 0.0], min_length=3, max_length=3)
    scale: float = Field(default=1.0, ge=0.15, le=5.0)
    motion: Literal["idle", "rise", "rotate", "pulse", "switch", "travel", "open"] = "idle"

    @field_validator("position")
    @classmethod
    def bound_position(cls, value: list[float]) -> list[float]:
        if any(abs(coordinate) > 12 for coordinate in value):
            raise ValueError("Object positions must remain inside the local scene bounds.")
        return value


class BlenderPlan(BaseModel):
    """Validated scene parameters consumed by deterministic Blender builders."""

    model_config = ConfigDict(str_strip_whitespace=True)

    environment: Literal[
        "technical_bench", "silicon_micro_world", "transistor_macro", "signal_route", "data_canyon", "chip_stage",
    ] = "technical_bench"
    objects: list[SceneObjectPlan] = Field(default_factory=list, max_length=10)
    camera_move: Literal["dolly", "orbit", "pan", "track", "crane", "macro", "follow", "pullback"] = "track"
    camera_focus: str = Field(default="main subject", max_length=120)
    camera_distance: float = Field(default=8.0, ge=2.0, le=16.0)
    camera_elevation: float = Field(default=40.0, ge=5.0, le=75.0)
    lighting: Literal["warm_workbench", "cool_macro", "signal_glow", "balanced"] = "warm_workbench"
    effects: list[Literal["signal_pulse", "particles", "glow", "dust", "none"]] = Field(default_factory=list, max_length=6)
    transition: Literal["camera_travel", "match_move", "light_wipe", "scale_through", "pullback"] = "camera_travel"
    sound_effect: Literal["soft_whoosh", "pulse", "switch", "none"] = "soft_whoosh"


class VideoRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    topic: str = Field(min_length=3, max_length=300)
    duration: int = Field(default=45, ge=30, le=90)
    language: str = Field(default="English", min_length=2, max_length=40)
    style: str = Field(default="Isometric Tech", min_length=2, max_length=60)
    render_quality: Literal["preview", "final"] = "final"
    voice_preference: str = Field(default="Auto", min_length=2, max_length=80)
    three_d_enabled: bool = False


class Scene(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    scene_number: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=100)
    duration_seconds: int = Field(ge=3, le=90)
    narration: str = Field(min_length=1, max_length=1800)
    visual_description: str = Field(min_length=1, max_length=1200)
    animation_direction: str = Field(default="Slow frame-based camera push and animated details.", max_length=1200)
    on_screen_text: str = Field(default="", max_length=100)
    transition: str = Field(default="Soft light sweep.", max_length=500)
    visual_type: str = Field(default="circuit", max_length=30)
    visual_plan: VisualPlan = Field(default_factory=VisualPlan)
    blender_plan: BlenderPlan = Field(default_factory=BlenderPlan)
    visual_asset_url: str | None = None
    audio_url: str | None = None
    audio_duration_seconds: float | None = None


class Storyboard(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=120)
    hook: str = Field(default="", max_length=500)
    total_duration: int = Field(ge=1, le=180)
    language: str = Field(default="English", max_length=40)
    visual_style: str = Field(default="Isometric Tech", max_length=60)
    research_notes: list[str] = Field(default_factory=list)
    fact_check_notes: list[str] = Field(default_factory=list)
    sources: list[dict[str, str]] = Field(default_factory=list)
    scenes: list[Scene] = Field(min_length=1, max_length=12)
    ending: str = Field(default="", max_length=500)
    generation_mode: str = "gemini"


def _visual_type(scene: dict[str, Any]) -> str:
    existing = str(scene.get("visual_type", "")).strip().lower()
    if existing in VISUAL_TYPES:
        return existing
    text = " ".join(str(scene.get(key, "")) for key in ("title", "visual_description", "narration")).casefold()
    if any(word in text for word in ("sand", "wafer", "from sand", "silicon material")):
        return "transformation"
    if any(word in text for word in ("transistor", "switch", "gate")):
        return "transistor"
    if any(word in text for word in ("binary", "bit", "zero", "ones and zeros")):
        return "binary"
    if any(word in text for word in ("crystal", "silicon lattice", "molecule")):
        return "crystal"
    if any(word in text for word in ("phone", "smartphone", "computer", "device")):
        return "device"
    if any(word in text for word in ("network", "connected", "internet")):
        return "network"
    if any(word in text for word in ("energy", "power", "electric")):
        return "energy"
    return "image"


def _short_string_list(value: Any, limit: int, max_length: int) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item)[:max_length] for item in value if item][:limit]


def _default_blender_plan(visual_type: str, index: int) -> dict[str, Any]:
    beat = {
        "device": ("technical_bench", [{"kind": "smartphone", "motion": "open"}], "dolly", "warm_workbench"),
        "transformation": ("silicon_micro_world", [{"kind": "silicon", "motion": "rise"}], "macro", "cool_macro"),
        "wafer": ("silicon_micro_world", [{"kind": "silicon", "motion": "rotate"}], "orbit", "cool_macro"),
        "crystal": ("silicon_micro_world", [{"kind": "crystal", "motion": "pulse"}], "macro", "cool_macro"),
        "transistor": ("transistor_macro", [{"kind": "transistor", "motion": "switch"}], "track", "signal_glow"),
        "binary": ("data_canyon", [{"kind": "binary", "motion": "travel"}], "follow", "signal_glow"),
        "circuit": ("signal_route", [{"kind": "board"}, {"kind": "signal", "position": [0.0, 0.0, 0.35], "scale": 0.7, "motion": "travel"}], "follow", "signal_glow"),
        "chip": ("chip_stage", [{"kind": "chip", "motion": "rise"}], "pullback", "warm_workbench"),
        "network": ("signal_route", [{"kind": "board"}, {"kind": "signal", "motion": "travel"}], "follow", "balanced"),
        "energy": ("signal_route", [{"kind": "signal", "motion": "pulse"}], "track", "signal_glow"),
    }
    environment, objects, camera_move, lighting = beat.get(visual_type, beat["circuit"])
    return {
        "environment": environment,
        "objects": objects,
        "camera_move": camera_move,
        "camera_focus": "scene subject",
        "camera_distance": 7.2 if visual_type != "device" else 15.5,
        "camera_elevation": 40.0,
        "lighting": lighting,
        "effects": ["signal_pulse", "glow"],
        "transition": "camera_travel",
        "sound_effect": "pulse" if visual_type in {"transistor", "circuit", "binary"} else "soft_whoosh",
    }


def normalize_storyboard(raw: dict[str, Any], request: VideoRequest) -> Storyboard:
    if not isinstance(raw, dict) or not isinstance(raw.get("scenes"), list) or not raw["scenes"]:
        raise ValueError("Storyboard must contain at least one scene.")

    raw_scenes = [scene for scene in raw["scenes"] if isinstance(scene, dict)]
    max_scenes = max(1, request.duration // 3)
    microchip = any(word in request.topic.casefold() for word in ("microchip", "processor", "cpu"))
    if microchip and len(raw_scenes) < 7:
        # Preserve all seven requested explanatory beats when Gemini returns a
        # shorter storyboard than requested. Its research and language remain.
        raw_scenes = create_local_storyboard(
            request.topic,
            request.duration,
            request.language,
            request.style,
        )["scenes"]
    raw_scenes = raw_scenes[: min(12, max_scenes)]
    positive_durations = [max(3, int(scene.get("duration_seconds", 5))) for scene in raw_scenes]
    if not positive_durations:
        raise ValueError("Storyboard scenes did not contain usable timings.")
    count = len(raw_scenes)

    # Preserve the requested runtime exactly before TTS duration checks. Keep the
    # six-second opening smartphone-and-processor beat for the microchip example.
    first_duration = 6 if microchip and count > 1 else max(4, round(request.duration / count))
    first_duration = min(first_duration, request.duration - (count - 1) * 3)
    remaining = request.duration - first_duration
    rest_raw = positive_durations[1:] if len(positive_durations) > 1 else [positive_durations[0]]
    rest_budget = max(3 * (count - 1), remaining)
    rest_weight = sum(rest_raw)
    rest_durations = [max(3, round(rest_budget * value / rest_weight)) for value in rest_raw]
    # Rounding correction goes into the last scene.
    if len(rest_durations) > 1:
        rest_durations[-1] = max(3, request.duration - first_duration - sum(rest_durations[:-1]))
    else:
        rest_durations[0] = request.duration - first_duration
    durations = [first_duration, *rest_durations] if count > 1 else [request.duration]
    if len(durations) != count:
        durations = [max(3, round(request.duration / count)) for _ in raw_scenes]
        durations[-1] += request.duration - sum(durations)

    scenes = []
    for index, raw_scene in enumerate(raw_scenes):
        if not isinstance(raw_scene, dict):
            continue
        title = str(raw_scene.get("title") or raw_scene.get("on_screen_text") or f"Scene {index + 1}").strip()
        narration = str(raw_scene.get("narration") or raw_scene.get("voiceover") or "").strip()
        description = str(raw_scene.get("visual_description") or raw_scene.get("visual") or title).strip()
        raw_plan = raw_scene.get("visual_plan")
        raw_plan = raw_plan if isinstance(raw_plan, dict) else {}
        visual_type = _visual_type(raw_scene)
        raw_blender_plan = raw_scene.get("blender_plan")
        if not isinstance(raw_blender_plan, dict):
            raw_blender_plan = _default_blender_plan(visual_type, index)
        try:
            blender_plan = BlenderPlan.model_validate(raw_blender_plan)
        except Exception:
            blender_plan = BlenderPlan.model_validate(_default_blender_plan(visual_type, index))
        if not narration:
            narration = f"Here is the key idea: {title}."
        scene = {
            "scene_number": index + 1,
            "title": title[:100],
            "duration_seconds": durations[index],
            "narration": narration[:1800],
            "visual_description": description[:1200],
            "animation_direction": str(raw_scene.get("animation_direction") or "Use a steady camera move and animate the parts that explain the narration.")[:1200],
            "on_screen_text": str(raw_scene.get("on_screen_text") or title).strip()[:100],
            "transition": str(raw_scene.get("transition") or "A warm light sweep leads into the next scene.")[:500],
            "visual_type": visual_type,
            "visual_plan": {
                "subject": str(raw_plan.get("subject") or description)[:240],
                "environment": str(raw_plan.get("environment") or "A clean editorial studio setting")[:240],
                "perspective": str(raw_plan.get("perspective") or "Three-quarter isometric technical view")[:180],
                "composition": str(raw_plan.get("composition") or "One clear centered subject with room around it")[:240],
                "lighting": str(raw_plan.get("lighting") or "Soft warm studio light with restrained highlights")[:180],
                "colour_palette": str(raw_plan.get("colour_palette") or request.style)[:160],
                "background": str(raw_plan.get("background") or "Quiet warm ivory background")[:200],
                "important_details": _short_string_list(raw_plan.get("important_details"), 12, 180),
                "required_layers": _short_string_list(raw_plan.get("required_layers"), 8, 100),
                "camera_movement": str(raw_plan.get("camera_movement") or raw_scene.get("animation_direction") or "Slow camera push with gentle parallax.")[:240],
                "image_prompt": str(raw_plan.get("image_prompt") or "")[:1800],
            },
            "blender_plan": blender_plan.model_dump(),
        }
        scenes.append(Scene.model_validate(scene))

    if not scenes:
        raise ValueError("Storyboard did not contain any valid scenes.")
    research_notes = [str(note)[:1000] for note in raw.get("research_notes", []) if note][:12]
    fact_check_notes = [str(note)[:1000] for note in raw.get("fact_check_notes", []) if note][:12]
    sources = [source for source in raw.get("sources", []) if isinstance(source, dict)][:12]
    if microchip and not sources:
        sources = MICROCHIP_SOURCES.copy()
    generation_mode = str(raw.get("generation_mode") or "gemini")
    if generation_mode == "gemini" and research_notes and not sources:
        fact_check_notes.append("Gemini returned research notes without citations. Verify claims with reliable sources before publishing.")
    return Storyboard(
        title=str(raw.get("title") or f"A Clear Look at {request.topic}")[:120],
        hook=str(raw.get("hook") or scenes[0].narration)[:500],
        total_duration=sum(scene.duration_seconds for scene in scenes),
        language=str(raw.get("language") or request.language)[:40],
        visual_style=str(raw.get("visual_style") or request.style)[:60],
        research_notes=research_notes,
        fact_check_notes=fact_check_notes,
        sources=sources,
        scenes=scenes,
        ending=str(raw.get("ending") or scenes[-1].narration)[:500],
        generation_mode=generation_mode,
    )

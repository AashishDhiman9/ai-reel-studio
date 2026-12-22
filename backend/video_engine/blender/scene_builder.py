"""Safe procedural Blender entry point for static scene build and animation render."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


ENGINE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ENGINE_DIR))
from camera_system import animate_camera, camera_pose, track_to  # noqa: E402
from materials import build_materials  # noqa: E402
from objects.library import box, build_planned_object, curve, cylinder, empty_group, sphere, text_object  # noqa: E402


def emit(message: str):
    print(f"AI_REEL:{message}", flush=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_world(materials):
    world = bpy.data.worlds.new("AR • deep technical atmosphere")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.006, 0.018, 0.017, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.16
    bpy.context.scene.world = world


def add_ground_and_board(m, station_count: int):
    last_x = max(1, station_count - 1) * 6.15
    center_x = last_x * 0.5
    width = last_x + 12.0
    box("Endless dark-green cutting mat", (width + 12, 112.0, 0.32), (center_x, 48.0, -1.05), m["mat"], bevel=0.12)
    box("Continuous multilayer PCB", (width, 8.6, 0.52), (center_x, 0.0, -0.62), m["pcb_edge"], bevel=0.2)
    box("Emerald solder mask", (width - 0.14, 8.35, 0.12), (center_x, 0.0, -0.31), m["pcb"], bevel=0.08)
    for x in range(int(-6), int(last_x + 8), 1):
        curve("Fine work-mat grid • vertical", [(float(x), -8.2, -0.87), (float(x), 104.0, -0.87)], m["pcb_edge"], width=0.009)
    for y in range(-8, 105):
        curve("Fine work-mat grid • horizontal", [(-7.0, float(y), -0.87), (last_x + 8.0, float(y), -0.87)], m["pcb_edge"], width=0.009)
    for y in (-3.2, -1.8, 1.65, 3.0):
        curve("Continuous gold data bus", [(-4.8, y, -0.245), (last_x + 4.8, y, -0.245)], m["gold"], width=0.025)
    for y in (-2.45, 0.0, 2.35):
        curve("Continuous cyan trace", [(-4.8, y, -0.24), (last_x + 4.8, y, -0.24)], m["cyan"], width=0.012)
    station_xs = [index * 6.15 for index in range(station_count)]
    for station, x in enumerate(station_xs):
        box(f"Station {station + 1:02d} • board inset", (5.35, 6.5, 0.1), (x, 0.0, -0.19), m["pcb"], bevel=0.14)
        for y in (-2.85, 2.85):
            for dx in (-2.25, -1.5, -0.75, 0.75, 1.5, 2.25):
                cylinder("PCB plated via", 0.075, 0.045, (x + dx, y, -0.11), m["gold"], vertices=14, bevel=0.01)
        for y in (-2.3, -1.7, 1.55, 2.25):
            curve("Explainer trace fan-out", [(x - 2.55, y, -0.08), (x - 1.75, y, -0.07), (x - 1.05, y * 0.55, -0.04), (x - 0.4, 0.0, -0.02)], m["gold"], width=0.018)
            curve("Explainer trace fan-out", [(x + 2.55, y, -0.08), (x + 1.75, y, -0.07), (x + 1.05, y * 0.55, -0.04), (x + 0.4, 0.0, -0.02)], m["gold"], width=0.018)
        for corner_x in (-2.45, 2.45):
            for corner_y in (-3.0, 3.0):
                cylinder("Board retaining screw", 0.12, 0.12, (x + corner_x, corner_y, -0.08), m["silver"], vertices=20, bevel=0.02)
    return station_xs


def add_lighting(m, station_xs, storyboard):
    for index, x in enumerate(station_xs):
        mode = (storyboard["scenes"][index].get("blender_plan") or {}).get("lighting", "balanced")
        warm = mode in {"warm_workbench", "balanced"}
        key_colour = (1.0, 0.53, 0.28) if warm else (0.21, 0.72, 1.0)
        fill_colour = (0.08, 0.45, 1.0) if warm else (0.41, 0.24, 1.0)
        for name, local, colour, energy, size in (
            ("Warm softbox", (x - 1.2, -4.0, 7.0), key_colour, 760, 5.0),
            ("Cool edge strip", (x + 4.4, 2.0, 5.0), fill_colour, 480, 3.5),
        ):
            data = bpy.data.lights.new(f"AR • {name} {index + 1:02d}", "AREA")
            data.energy = energy
            data.color = colour
            data.shape = "DISK"
            data.size = size
            # The broad cool fill keeps the hardware readable; only the key
            # light for each shot renders shadows on the RTX 2050.
            data.use_shadow = name == "Warm softbox"
            light = bpy.data.objects.new(data.name, data)
            bpy.context.collection.objects.link(light)
            light.location = local
            target = Vector((x, 0.0, 0.1)) - light.location
            light.rotation_euler = target.to_track_quat("-Z", "Y").to_euler()


def add_scene_objects(m, storyboard):
    stations = []
    for index, scene in enumerate(storyboard["scenes"]):
        plan = scene.get("blender_plan") or {}
        objects = plan.get("objects") or [{"kind": scene.get("visual_type", "generic")}]
        groups = []
        for object_index, object_plan in enumerate(objects[:10]):
            adjusted = dict(object_plan)
            position = list(adjusted.get("position") or [0.0, 0.0, 0.0])
            if object_index:
                position[0] += (object_index - (len(objects) - 1) * 0.5) * 1.1
            adjusted["position"] = position
            groups.append(build_planned_object(m, adjusted, scene.get("visual_type", "generic"), index))
        stations.append({"scene": scene, "plan": plan, "groups": groups, "x": index * 6.15})
        emit(f"SCENE_BUILT:{index + 1}:{scene.get('title', '')}")
    return stations


def add_camera(scene, first_plan=None):
    distance = float((first_plan or {}).get("camera_distance", 8.5))
    elevation = float((first_plan or {}).get("camera_elevation", 24.0))
    environment = (first_plan or {}).get("environment", "technical_bench")
    focus_height = 2.1 if environment == "technical_bench" else 0.95
    location, focus = camera_pose(0.0, distance, elevation, target_z=focus_height)
    camera_data = bpy.data.cameras.new("AR • continuous macro camera")
    camera_data.lens = 46
    camera_data.sensor_width = 36
    camera = bpy.data.objects.new("AR • continuous macro camera", camera_data)
    bpy.context.collection.objects.link(camera)
    camera.location = location
    target = bpy.data.objects.new("AR • camera focus target", None)
    bpy.context.collection.objects.link(target)
    target.location = focus
    track_to(camera, target)
    scene.camera = camera
    return camera, target


def configure_scene(scene, quality="final", engine="BLENDER_EEVEE"):
    scene.render.engine = engine
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100 if quality == "final" else 50
    scene.render.fps = 30
    if engine == "CYCLES":
        scene.cycles.device = "CPU"
        scene.cycles.samples = 8 if quality == "final" else 3
        scene.cycles.use_denoising = True
    else:
        scene.eevee.taa_render_samples = 8 if quality == "final" else 4
        scene.eevee.use_raytracing = False
        scene.eevee.use_fast_gi = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.image_settings.compression = 16
    scene.render.film_transparent = False
    scene.render.resolution_percentage = 100 if quality == "final" else 50
    scene.render.use_file_extension = True
    scene.render.use_compositing = True
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = "//render/frame_"
    scene.render.use_motion_blur = False
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 8
    scene.render.use_overwrite = True
    scene.render.use_placeholder = False
    scene.render.use_stamp = False
    scene.render.use_compositing = True
    scene.render.use_sequencer = False
    scene.render.image_settings.color_mode = "RGB"
    # Emission and local colored lights create the signal glow without a
    # compositor dependency, keeping the background renderer portable.


def build_blend(job):
    clear_scene()
    storyboard = job["storyboard"]
    scene = bpy.context.scene
    configure_scene(scene, "preview")
    materials = build_materials()
    add_world(materials)
    station_xs = add_ground_and_board(materials, len(storyboard["scenes"]))
    add_scene_objects(materials, storyboard)
    add_lighting(materials, station_xs, storyboard)
    camera, target = add_camera(scene, storyboard["scenes"][0].get("blender_plan"))
    scene.frame_start = 0
    scene.frame_end = max(30, int(sum(item["duration_seconds"] for item in storyboard["scenes"]) * scene.render.fps))
    scene.frame_set(0)
    blend_path = Path(job["blend_path"])
    blend_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)
    emit(f"BLEND_SAVED:{blend_path}")
    if job.get("preview_path"):
        preview = Path(job["preview_path"])
        preview.parent.mkdir(parents=True, exist_ok=True)
        # Show the revealed processor in the still preview; the saved .blend
        # remains closed so the animation can perform the reveal.
        assembly = bpy.data.objects.get("Processor Reveal Assembly")
        if assembly:
            assembly.location.y = 0.0
            assembly.scale = (1.0, 1.0, 1.0)
        scene.render.resolution_percentage = 35
        scene.render.filepath = str(preview.with_suffix(""))
        bpy.ops.render.render(write_still=True)
        emit(f"PREVIEW_SAVED:{preview}")


def animate_motion(groups, scene_start: int, scene_end: int):
    for group, plan in groups:
        motion = plan.get("motion", "idle")
        base_location = group.location.copy()
        base_scale = group.scale.copy()
        if motion == "rise":
            group.location.z = base_location.z - 0.48
            group.scale = base_scale * 0.86
            group.keyframe_insert(data_path="location", frame=scene_start)
            group.keyframe_insert(data_path="scale", frame=scene_start)
            group.location = base_location
            group.scale = base_scale
            group.keyframe_insert(data_path="location", frame=scene_start + max(10, (scene_end - scene_start) // 4))
            group.keyframe_insert(data_path="scale", frame=scene_start + max(10, (scene_end - scene_start) // 4))
            group.keyframe_insert(data_path="location", frame=scene_end)
            group.keyframe_insert(data_path="scale", frame=scene_end)
        elif motion == "rotate":
            group.rotation_euler.z = -0.22
            group.keyframe_insert(data_path="rotation_euler", frame=scene_start)
            group.rotation_euler.z = 0.0
            group.keyframe_insert(data_path="rotation_euler", frame=scene_start + (scene_end - scene_start) // 2)
            group.rotation_euler.z = 0.22
            group.keyframe_insert(data_path="rotation_euler", frame=scene_end)
        elif motion == "pulse":
            for frame, factor in ((scene_start, 0.94), (scene_start + (scene_end - scene_start) // 2, 1.08), (scene_end, 0.96)):
                group.scale = base_scale * factor
                group.keyframe_insert(data_path="scale", frame=frame)
        elif motion == "switch":
            gate = next((child for child in group.children if child.name == "Metal gate"), None)
            if gate:
                base_z = gate.location.z
                for frame, offset in ((scene_start, -0.16), (scene_start + (scene_end - scene_start) // 2, 0.0), (scene_end, -0.16)):
                    gate.location.z = base_z + offset
                    gate.keyframe_insert(data_path="location", frame=frame)
        elif motion == "travel":
            packets = [child for child in group.children if child.name == "Moving signal packet" and child.get("route_points")]
            for packet_index, packet in enumerate(packets):
                flattened = list(packet.get("route_points"))
                points = [flattened[offset:offset + 3] for offset in range(0, len(flattened), 3)]
                if len(points) < 2:
                    continue
                count = len(points) - 1
                packet.location = points[0]
                packet.keyframe_insert(data_path="location", frame=scene_start + packet_index * 5)
                for point_index, point in enumerate(points[1:], start=1):
                    frame = scene_start + int((scene_end - scene_start) * point_index / count)
                    packet.location = point
                    packet.keyframe_insert(data_path="location", frame=frame)
        elif motion == "open":
            assembly = next((child for child in group.children if child.name == "Processor Reveal Assembly"), None)
            if assembly:
                hidden_location = assembly.location.copy()
                hidden_scale = assembly.scale.copy()
                reveal_frame = scene_start + max(18, int((scene_end - scene_start) * 0.18))
                assembly.location = hidden_location
                assembly.scale = hidden_scale
                assembly.keyframe_insert(data_path="location", frame=scene_start)
                assembly.keyframe_insert(data_path="scale", frame=scene_start)
                assembly.location = (hidden_location.x, 0.0, hidden_location.z)
                assembly.scale = (1.0, 1.0, 1.0)
                assembly.keyframe_insert(data_path="location", frame=reveal_frame)
                assembly.keyframe_insert(data_path="scale", frame=reveal_frame)
                assembly.keyframe_insert(data_path="location", frame=scene_end)
                assembly.keyframe_insert(data_path="scale", frame=scene_end)
        if group.animation_data and group.animation_data.action:
            for fcurve in getattr(group.animation_data.action, "fcurves", ()):
                for key in fcurve.keyframe_points:
                    key.interpolation = "BEZIER"
                    key.handle_left_type = "AUTO_CLAMPED"
                    key.handle_right_type = "AUTO_CLAMPED"


def render_animation(job):
    blend_path = Path(job["blend_path"])
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    scene = bpy.context.scene
    storyboard = job["storyboard"]
    quality = job.get("quality", "final")
    configure_scene(scene, quality, job.get("engine", "BLENDER_EEVEE"))
    camera = scene.camera
    target = bpy.data.objects.get("AR • camera focus target")
    animate_camera(scene, camera, target, storyboard)
    start = 0
    by_station: dict[str, list] = {}
    for obj in bpy.data.objects:
        if obj.parent and obj.parent.name.startswith("Beat "):
            by_station.setdefault(obj.parent.name[:7], [])
            if obj.parent not in by_station[obj.parent.name[:7]]:
                by_station[obj.parent.name[:7]].append(obj.parent)
    for index, item in enumerate(storyboard["scenes"]):
        end = start + int(item["duration_seconds"]) * scene.render.fps
        prefix = f"Beat {index + 1:02d} •"
        groups = by_station.get(f"Beat {index + 1:02d}", [])
        raw_plans = (item.get("blender_plan") or {}).get("objects") or []
        animate_motion([(group, raw_plans[group_index] if group_index < len(raw_plans) else {})
                        for group_index, group in enumerate(groups)], start, end)
        start = end
    frames = Path(job["frames_path"])
    frames.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(frames / "frame_")
    scene.frame_set(0)
    total_frames = max(1, scene.frame_end - scene.frame_start + 1)
    last_bucket = [-1]

    def report_frame(rendered_scene):
        bucket = rendered_scene.frame_current // 30
        if bucket != last_bucket[0]:
            last_bucket[0] = bucket
            progress = min(99, int(100 * rendered_scene.frame_current / total_frames))
            emit(f"PROGRESS:{progress}:Rendered frame {rendered_scene.frame_current}/{total_frames}")

    bpy.app.handlers.render_write.append(report_frame)
    emit(f"RENDER_START:{scene.frame_end + 1}:{scene.render.resolution_x}x{scene.render.resolution_y}")
    bpy.ops.render.render(animation=True)
    emit("RENDER_COMPLETE")


def main():
    try:
        job_path = Path(sys.argv[sys.argv.index("--") + 1])
    except (ValueError, IndexError):
        raise SystemExit("Expected a Blender job JSON path after --.")
    job = json.loads(job_path.read_text(encoding="utf-8"))
    phase = job.get("phase")
    if phase == "build":
        build_blend(job)
    elif phase == "render":
        render_animation(job)
    else:
        raise SystemExit("Unsupported Blender job phase.")


if __name__ == "__main__":
    main()

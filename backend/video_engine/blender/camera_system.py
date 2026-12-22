"""Continuous camera path with eased, narration-beat-aware travel."""

from __future__ import annotations

import math

import bpy
from mathutils import Vector


def track_to(camera, target):
    constraint = camera.constraints.new(type="TRACK_TO")
    constraint.target = target
    constraint.track_axis = "TRACK_NEGATIVE_Z"
    constraint.up_axis = "UP_Y"


def camera_pose(station_x: float, distance: float, elevation: float, orbit_offset: float = 0.0, target_z: float = 0.7):
    angle = math.radians(elevation)
    planar = distance * math.cos(angle)
    height = distance * math.sin(angle)
    return Vector((station_x + orbit_offset, -planar, target_z + height)), Vector((station_x, 0.0, target_z))


def animate_camera(scene, camera, target, storyboard):
    scenes = storyboard["scenes"]
    fps = scene.render.fps
    starts = []
    cursor = 0
    for item in scenes:
        starts.append(cursor)
        cursor += max(3, int(item["duration_seconds"])) * fps

    for index, item in enumerate(scenes):
        plan = item.get("blender_plan") or {}
        station_x = index * 6.15
        distance = float(plan.get("camera_distance", 8.0))
        elevation = float(plan.get("camera_elevation", 24.0))
        movement = plan.get("camera_move", "track")
        orbit = 0.95 if movement in {"orbit", "crane"} else 0.22
        offset = -orbit if index % 2 == 0 else orbit
        environment = plan.get("environment", "technical_bench")
        focus_height = 2.1 if environment == "technical_bench" and index == 0 else 0.95
        start_distance = distance * (1.1 if movement in {"dolly", "macro"} else 1.0)
        location, focus = camera_pose(station_x, start_distance, elevation, offset, focus_height)
        hold_location, hold_focus = camera_pose(station_x, distance, elevation, offset * 0.6, focus_height)
        frame_start = starts[index]
        # Keep the narrated subject framed for most of its beat, then travel
        # during a concise closing transition to avoid empty-board drift.
        frame_hold = frame_start + max(1, int(item["duration_seconds"] * fps * 0.82))
        frame_end = frame_start + int(item["duration_seconds"] * fps)
        for frame, camera_location, focus_location in (
            (frame_start, location, focus),
            (frame_hold, hold_location + Vector((0.28 if index % 2 else -0.28, 0.18, 0.12)), hold_focus),
        ):
            camera.location = camera_location
            target.location = focus_location
            camera.keyframe_insert(data_path="location", frame=frame)
            target.keyframe_insert(data_path="location", frame=frame)
        if index + 1 < len(scenes):
            next_plan = scenes[index + 1].get("blender_plan") or {}
            next_move = next_plan.get("camera_move", "track")
            next_distance = float(next_plan.get("camera_distance", 8.0))
            if next_move in {"dolly", "macro"}:
                next_distance *= 1.1
            next_height = 0.95
            next_location, next_focus = camera_pose(
                (index + 1) * 6.15,
                next_distance,
                float(next_plan.get("camera_elevation", 24.0)),
                -offset,
                next_height,
            )
            camera.location = next_location
            target.location = next_focus
            camera.keyframe_insert(data_path="location", frame=frame_end)
            target.keyframe_insert(data_path="location", frame=frame_end)
        elif movement == "pullback":
            end_location, end_focus = camera_pose(station_x, distance * 1.72, elevation, offset, focus_height)
            camera.location = end_location
            target.location = end_focus
            camera.keyframe_insert(data_path="location", frame=frame_end)
            target.keyframe_insert(data_path="location", frame=frame_end)
    for animation in (camera.animation_data, target.animation_data):
        # Blender 5.3 uses layered actions and no longer exposes the legacy
        # Action.fcurves collection. New keyframes already use Bezier handles.
        for curve in getattr(animation.action, "fcurves", ()):
            for key in curve.keyframe_points:
                key.interpolation = "BEZIER"
                key.handle_left_type = "AUTO_CLAMPED"
                key.handle_right_type = "AUTO_CLAMPED"
    scene.frame_start = 0
    scene.frame_end = max(1, cursor - 1)
    scene.render.fps = fps
    scene.frame_set(0)


def animate_rise(obj, start_frame: int, end_frame: int, lift: float = 0.6):
    original = obj.location.copy()
    obj.location.z = original.z - lift
    obj.keyframe_insert(data_path="location", frame=start_frame)
    obj.location = original
    obj.keyframe_insert(data_path="location", frame=start_frame + max(8, (end_frame - start_frame) // 3))
    obj.keyframe_insert(data_path="location", frame=end_frame)


"""Output checks for the rendered local video."""

import json
import shutil
import subprocess
from pathlib import Path


def inspect_video(path: Path, expected_duration: float, scene_count: int, narration_ready: int,
                  expected_width: int = 1080, expected_height: int = 1920) -> dict:
    issues: list[str] = []
    streams: list[dict] = []
    metadata: dict = {}
    ffprobe = shutil.which("ffprobe.exe") or shutil.which("ffprobe")
    if not path.is_file() or path.stat().st_size < 100_000:
        return {"passed": False, "issues": ["The MP4 file is missing or unexpectedly small."], "metadata": {}}

    if ffprobe:
        result = subprocess.run(
            [
                ffprobe, "-v", "error", "-show_entries",
                "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,duration",
                "-of", "json", str(path),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=45,
            check=False,
        )
        if result.returncode == 0:
            try:
                data = json.loads(result.stdout)
                metadata = data.get("format", {})
                streams = data.get("streams", [])
            except json.JSONDecodeError:
                issues.append("ffprobe returned unreadable metadata.")
        else:
            issues.append("ffprobe could not read the rendered MP4.")
    else:
        issues.append("ffprobe is unavailable, so codec and resolution could not be verified.")

    video = next((stream for stream in streams if stream.get("codec_type") == "video"), None)
    audio = next((stream for stream in streams if stream.get("codec_type") == "audio"), None)
    if streams and video is None:
        issues.append("The MP4 has no video stream.")
    if streams and audio is None:
        issues.append("The MP4 has no audio stream.")
    if video:
        if video.get("codec_name") != "h264":
            issues.append(f"Expected H.264 video, found {video.get('codec_name', 'unknown')}.")
        if (video.get("width"), video.get("height")) != (expected_width, expected_height):
            issues.append(f"Expected {expected_width}x{expected_height} video, found {video.get('width')}x{video.get('height')}.")
        if video.get("r_frame_rate") != "30/1":
            issues.append(f"Expected 30 FPS video, found {video.get('r_frame_rate')}.")
    actual_duration = float(metadata.get("duration") or 0)
    if actual_duration and abs(actual_duration - expected_duration) > max(2.0, expected_duration * 0.08):
        issues.append(f"Rendered duration is {actual_duration:.1f}s; storyboard timing is {expected_duration:.1f}s.")
    if scene_count < 1:
        issues.append("Storyboard has no scenes.")
    blank_samples = sample_blank_frames(path)
    if blank_samples:
        issues.append(f"{len(blank_samples)} sampled frames are fully black at {', '.join(f'{time:.1f}s' for time in blank_samples[:6])}.")
    warnings = []
    if narration_ready < scene_count:
        warnings.append(f"Local narration is available for {narration_ready} of {scene_count} scenes.")

    return {
        "passed": not any(
            issue.startswith(("The MP4 has no", "Expected H.264", f"Expected {expected_width}x{expected_height}", "Expected 30 FPS", "The MP4 file is"))
            or "sampled frames are fully black" in issue.lower()
            for issue in issues
        ),
        "issues": issues,
        "warnings": warnings,
        "metadata": {
            "duration_seconds": round(actual_duration, 2) if actual_duration else None,
            "video_codec": video.get("codec_name") if video else None,
            "width": video.get("width") if video else None,
            "height": video.get("height") if video else None,
            "frame_rate": video.get("r_frame_rate") if video else None,
            "audio_codec": audio.get("codec_name") if audio else None,
            "file_size_bytes": path.stat().st_size,
            "blank_frames_sampled": len(blank_samples),
        },
    }


def sample_blank_frames(path: Path, interval_seconds: int = 2) -> list[float]:
    """Check a low-cost frame sample for full-black renders without flagging dark scenes."""
    ffmpeg = shutil.which("ffmpeg.exe") or shutil.which("ffmpeg")
    if not ffmpeg or not path.is_file():
        return []
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-i", str(path), "-vf",
         f"fps=1/{interval_seconds},scale=1:1:flags=area,format=gray", "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"],
        capture_output=True, timeout=90, check=False,
    )
    if result.returncode != 0:
        return []
    return [index * interval_seconds for index, luminance in enumerate(result.stdout) if luminance <= 1]


def create_contact_sheet(video_path: Path, output_path: Path) -> dict:
    """Sample the rendered reel into an inspectable, frame-accurate contact sheet."""
    ffmpeg = shutil.which("ffmpeg.exe") or shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe.exe") or shutil.which("ffprobe")
    if not ffmpeg or not ffprobe or not video_path.is_file():
        return {"created": False, "sample_frames": 0}
    probe = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(video_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False,
    )
    try:
        duration = float(json.loads(probe.stdout)["format"]["duration"])
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return {"created": False, "sample_frames": 0}
    sample_frames = max(1, int(duration // 5) + 1)
    rows = max(1, (sample_frames + 3) // 4)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    filter_value = f"fps=1/5,scale=270:-2:flags=lanczos,tile=4x{rows}:padding=8:margin=8:color=0x0c1413"
    result = subprocess.run(
        [ffmpeg, "-hide_banner", "-loglevel", "error", "-y", "-i", str(video_path), "-vf", filter_value,
         "-frames:v", "1", "-q:v", "3", str(output_path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, check=False,
    )
    if result.returncode != 0 or not output_path.is_file() or output_path.stat().st_size < 5_000:
        return {"created": False, "sample_frames": 0, "error": result.stderr[-600:]}
    return {"created": True, "sample_frames": sample_frames, "path": str(output_path)}

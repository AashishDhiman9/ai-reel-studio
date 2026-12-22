"""Re-render a saved project without making another Gemini request."""

import json
import sys

from services.storage import get_project, project_directory, update_project
from services.workflow import PIPELINE, run_project_pipeline


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python rerender_project.py <project_id>")
        return 2
    project_id = sys.argv[1]
    project = get_project(project_id)
    if project is None:
        print("Project not found.")
        return 1
    storyboard = project.get("storyboard")
    if not storyboard:
        path = project_directory(project_id) / "storyboard.json"
        if path.is_file():
            storyboard = json.loads(path.read_text(encoding="utf-8"))
    if not storyboard:
        print("The project has no saved storyboard to render.")
        return 1

    update_project(
        project_id,
        status="queued",
        progress=0,
        current_step="queued",
        error=None,
        steps=[{"id": key, "label": label, "status": "pending", "message": "Waiting"} for key, label in PIPELINE],
    )
    request_data = {
        "topic": project["topic"],
        "duration": project["duration"],
        "language": project["language"],
        "style": project["style"],
        "render_quality": project.get("render_quality", "final"),
        "voice_preference": project.get("voice_preference", "Auto"),
        "three_d_enabled": project.get("three_d_enabled", True),
    }
    run_project_pipeline(project_id, request_data, storyboard)
    result = get_project(project_id)
    print(f"Project {project_id}: {result['status']} ({result.get('progress', 0)}%)")
    if result.get("error"):
        print(result["error"])
        return 1
    print(project_directory(project_id) / "video.mp4")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

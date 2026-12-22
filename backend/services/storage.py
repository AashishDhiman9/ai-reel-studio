"""Small, atomic JSON project store suitable for a local single-user studio."""

import json
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PROJECTS_DIR = Path(__file__).resolve().parents[2] / "generated_videos" / "projects"
_LOCK = threading.RLock()


def _project_file(project_id: str) -> Path:
    if not project_id or any(character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for character in project_id):
        raise ValueError("Invalid project ID.")
    return PROJECTS_DIR / project_id / "project.json"


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        for attempt in range(6):
            try:
                temporary.replace(path)
                break
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.04 * (2 ** attempt))
    finally:
        temporary.unlink(missing_ok=True)


def create_project(project: dict[str, Any]) -> dict[str, Any]:
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    with _LOCK:
        _write(_project_file(project["id"]), project)
    return project


def get_project(project_id: str) -> dict[str, Any] | None:
    path = _project_file(project_id)
    with _LOCK:
        if not path.is_file():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None


def update_project(project_id: str, **changes: Any) -> dict[str, Any]:
    path = _project_file(project_id)
    with _LOCK:
        project = get_project(project_id)
        if project is None:
            raise FileNotFoundError(f"Project {project_id} was not found.")
        project.update(changes)
        project["updated_at"] = datetime.now(timezone.utc).isoformat()
        _write(path, project)
        return project


def list_projects(limit: int = 30) -> list[dict[str, Any]]:
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    projects = []
    for path in PROJECTS_DIR.glob("*/project.json"):
        try:
            project = json.loads(path.read_text(encoding="utf-8"))
            projects.append({
                key: project.get(key)
                for key in ("id", "title", "topic", "duration", "status", "progress", "created_at", "updated_at", "thumbnail_url")
            })
        except (OSError, json.JSONDecodeError):
            continue
    return sorted(projects, key=lambda project: project.get("created_at") or "", reverse=True)[:limit]


def project_directory(project_id: str) -> Path:
    return _project_file(project_id).parent

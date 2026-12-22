"""Small, local-only ComfyUI client with serialized and cached generation."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import threading
import time
import uuid
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

from config import (
    COMFYUI_ASSET_ROOT,
    COMFYUI_CFG,
    COMFYUI_HEIGHT,
    COMFYUI_MODEL_NAME,
    COMFYUI_OUTPUT_DIR,
    COMFYUI_STEPS,
    COMFYUI_TIMEOUT_SECONDS,
    COMFYUI_URL,
    COMFYUI_WIDTH,
)


LOGGER = logging.getLogger("ai_reel_studio.comfyui")
_GPU_LOCK = threading.Lock()
_CACHE_LOCK = threading.RLock()
_CACHE_FILE = COMFYUI_ASSET_ROOT / "prompt-cache.json"
_DEFAULT_TIMEOUT = 8


class ComfyUIError(RuntimeError):
    """Raised for a service, workflow, or generated-file error."""


def _json_request(path: str, *, method: str = "GET", payload: dict | None = None, timeout: float = _DEFAULT_TIMEOUT) -> dict:
    body = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = Request(f"{COMFYUI_URL}{path}", data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:1600]
        raise ComfyUIError(f"ComfyUI returned HTTP {error.code}: {detail}") from error
    except (URLError, TimeoutError, OSError, json.JSONDecodeError) as error:
        raise ComfyUIError(f"Cannot reach ComfyUI at {COMFYUI_URL}: {error}") from error
    if not isinstance(result, dict):
        raise ComfyUIError("ComfyUI returned an invalid JSON response.")
    return result


def get_status(timeout: float = 2.5) -> dict:
    """Return connection, checkpoint, and available GPU information."""
    try:
        stats = _json_request("/system_stats", timeout=timeout)
        devices = stats.get("devices") or []
        gpu = next((device for device in devices if "cuda" in str(device.get("type", "")).casefold()), None)
        if gpu is None and devices:
            gpu = devices[0]
        checkpoint_available = False
        try:
            info = _json_request("/object_info/CheckpointLoaderSimple", timeout=timeout)
            loader = info.get("CheckpointLoaderSimple", {})
            required = loader.get("input", {}).get("required", {})
            names = required.get("ckpt_name", [[]])[0]
            checkpoint_available = COMFYUI_MODEL_NAME in names
        except (ComfyUIError, TypeError, IndexError):
            pass
        return {
            "running": True,
            "url": COMFYUI_URL,
            "model": COMFYUI_MODEL_NAME,
            "checkpoint_available": checkpoint_available,
            "gpu": {
                "name": (gpu or {}).get("name"),
                "vram_total_bytes": (gpu or {}).get("vram_total"),
                "vram_free_bytes": (gpu or {}).get("vram_free"),
            },
            "resolution": {"width": COMFYUI_WIDTH, "height": COMFYUI_HEIGHT},
            "steps": COMFYUI_STEPS,
        }
    except ComfyUIError as error:
        return {
            "running": False,
            "url": COMFYUI_URL,
            "model": COMFYUI_MODEL_NAME,
            "checkpoint_available": False,
            "gpu": None,
            "resolution": {"width": COMFYUI_WIDTH, "height": COMFYUI_HEIGHT},
            "steps": COMFYUI_STEPS,
            "error": str(error),
        }


def release_gpu_memory(minimum_free_bytes: int = 2_800_000_000, timeout: float = 20.0) -> dict:
    """Ask idle ComfyUI models to leave room for a Blender render, then verify free VRAM."""
    request = Request(
        f"{COMFYUI_URL}/free",
        data=json.dumps({"unload_models": True, "free_memory": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=5) as response:
            if response.status < 200 or response.status >= 300:
                return {"service_running": True, "ready": False, "error": f"ComfyUI returned HTTP {response.status}."}
    except (URLError, TimeoutError, OSError) as error:
        # A stopped ComfyUI service cannot hold any VRAM, so Blender may proceed.
        return {"service_running": False, "ready": True, "error": str(error)[:240]}

    deadline = time.monotonic() + max(1.0, timeout)
    last_free = 0
    gpu_name = None
    while time.monotonic() < deadline:
        try:
            stats = _json_request("/system_stats", timeout=3)
            devices = stats.get("devices") or []
            gpu = next((device for device in devices if "cuda" in str(device.get("type", "")).casefold()), None)
            last_free = int((gpu or {}).get("vram_free", 0))
            gpu_name = (gpu or {}).get("name")
            if last_free >= minimum_free_bytes:
                return {
                    "service_running": True,
                    "release_requested": True,
                    "ready": True,
                    "vram_free_bytes": last_free,
                    "gpu_name": gpu_name,
                }
        except (ComfyUIError, TypeError, ValueError):
            pass
        time.sleep(0.5)
    return {
        "service_running": True,
        "release_requested": True,
        "ready": False,
        "vram_free_bytes": last_free,
        "gpu_name": gpu_name,
        "minimum_free_bytes": minimum_free_bytes,
    }
def _cache_key(prompt: str, negative_prompt: str, seed: int) -> str:
    params = {
        "model": COMFYUI_MODEL_NAME,
        "width": COMFYUI_WIDTH,
        "height": COMFYUI_HEIGHT,
        "steps": COMFYUI_STEPS,
        "cfg": COMFYUI_CFG,
        "seed": seed,
        "prompt": prompt,
        "negative_prompt": negative_prompt,
    }
    packed = json.dumps(params, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(packed.encode("utf-8")).hexdigest()


def _read_cache() -> dict:
    try:
        data = json.loads(_CACHE_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _write_cache(cache: dict) -> None:
    _CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temporary = _CACHE_FILE.with_suffix(".json.tmp")
    try:
        temporary.write_text(json.dumps(cache, indent=2), encoding="utf-8")
        temporary.replace(_CACHE_FILE)
    finally:
        temporary.unlink(missing_ok=True)


def _safe_output_path(subfolder: str, filename: str) -> Path:
    root = COMFYUI_OUTPUT_DIR.resolve()
    candidate = (root / subfolder / filename).resolve()
    if candidate != root and root not in candidate.parents:
        raise ComfyUIError("ComfyUI returned an image path outside its configured output directory.")
    if not candidate.is_file():
        raise ComfyUIError(f"ComfyUI reported an image that was not found: {candidate}")
    return candidate


def _link_project_asset(source: Path, project_id: str, scene_number: int) -> Path:
    project_dir = COMFYUI_ASSET_ROOT / "projects" / project_id
    project_dir.mkdir(parents=True, exist_ok=True)
    target = project_dir / f"scene-{scene_number:02d}{source.suffix.lower()}"
    target.unlink(missing_ok=True)
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)
    return target


def _workflow(prompt: str, negative_prompt: str, seed: int, project_prefix: str) -> dict:
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": COMFYUI_MODEL_NAME}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["1", 1]}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": negative_prompt, "clip": ["1", 1]}},
        "4": {"class_type": "EmptyLatentImage", "inputs": {"width": COMFYUI_WIDTH, "height": COMFYUI_HEIGHT, "batch_size": 1}},
        "5": {
            "class_type": "KSampler",
            "inputs": {
                "seed": seed,
                "steps": COMFYUI_STEPS,
                "cfg": COMFYUI_CFG,
                "sampler_name": "euler",
                "scheduler": "normal",
                "denoise": 1.0,
                "model": ["1", 0],
                "positive": ["2", 0],
                "negative": ["3", 0],
                "latent_image": ["4", 0],
            },
        },
        "6": {"class_type": "VAEDecode", "inputs": {"samples": ["5", 0], "vae": ["1", 2]}},
        "7": {"class_type": "SaveImage", "inputs": {"filename_prefix": project_prefix, "images": ["6", 0]}},
    }


def _websocket_url(client_id: str) -> str:
    parsed = urlparse(COMFYUI_URL)
    scheme = "wss" if parsed.scheme == "https" else "ws"
    return f"{scheme}://{parsed.netloc}/ws?clientId={quote(client_id)}"


def _history(prompt_id: str) -> dict | None:
    try:
        result = _json_request(f"/history/{quote(prompt_id)}", timeout=10)
    except ComfyUIError:
        return None
    value = result.get(prompt_id)
    return value if isinstance(value, dict) else None


def generate_image(
    project_id: str,
    scene_number: int,
    prompt: str,
    negative_prompt: str,
    on_progress: Callable[[int, str], None] | None = None,
) -> tuple[Path, bool, str]:
    """Generate exactly one image, reusing an existing matching prompt cache."""
    if not _GPU_LOCK.acquire(timeout=COMFYUI_TIMEOUT_SECONDS):
        raise ComfyUIError("Another image generation is still using the GPU. Try this asset again shortly.")

    def report(value: int, message: str) -> None:
        if on_progress:
            on_progress(max(0, min(100, value)), message)

    try:
        seed_hash = hashlib.sha256(f"{COMFYUI_MODEL_NAME}|{COMFYUI_WIDTH}|{COMFYUI_HEIGHT}|{prompt}".encode("utf-8")).hexdigest()
        seed = int(seed_hash[:15], 16)
        key = _cache_key(prompt, negative_prompt, seed)
        with _CACHE_LOCK:
            cache = _read_cache()
            cached = cache.get(key)
            if isinstance(cached, dict):
                try:
                    source = _safe_output_path(cached.get("subfolder", ""), cached["filename"])
                    target = _link_project_asset(source, project_id, scene_number)
                    report(100, "Reused cached illustration")
                    return target, True, key
                except (ComfyUIError, KeyError, TypeError):
                    cache.pop(key, None)

        report(2, "Connecting to the local ComfyUI queue")
        client_id = str(uuid.uuid4())
        websocket = None
        try:
            from websockets.sync.client import connect

            websocket = connect(_websocket_url(client_id), open_timeout=6, close_timeout=1, max_size=None)
        except Exception as error:  # History polling remains available without WebSockets.
            LOGGER.debug("ComfyUI progress WebSocket unavailable: %s", error)

        try:
            response = _json_request(
                "/prompt",
                method="POST",
                payload={"client_id": client_id, "prompt": _workflow(prompt, negative_prompt, seed, f"ai-reel-studio/cache/{key}")},
                timeout=30,
            )
            prompt_id = response.get("prompt_id")
            if not prompt_id:
                raise ComfyUIError(f"ComfyUI did not return a prompt ID: {response}")
            report(5, "Queued on ComfyUI")
            deadline = time.monotonic() + COMFYUI_TIMEOUT_SECONDS
            progress_seen = False
            while time.monotonic() < deadline:
                if websocket is not None:
                    try:
                        event = websocket.recv(timeout=0.5)
                        if isinstance(event, str):
                            payload = json.loads(event)
                            data = payload.get("data", {})
                            if data.get("prompt_id") == prompt_id:
                                kind = payload.get("type")
                                if kind == "progress":
                                    maximum = max(1, int(data.get("max", COMFYUI_STEPS)))
                                    value = max(0, int(data.get("value", 0)))
                                    progress_seen = True
                                    report(8 + int(86 * value / maximum), f"Sampling {value}/{maximum}")
                                elif kind == "execution_error":
                                    detail = data.get("exception_message") or data.get("error") or "ComfyUI workflow failed."
                                    raise ComfyUIError(str(detail)[:1200])
                                elif kind == "execution_start":
                                    report(8, "Loading the checkpoint and preparing the latent")
                    except TimeoutError:
                        pass
                    except (json.JSONDecodeError, ValueError):
                        pass

                history = _history(prompt_id)
                if history is not None:
                    status = history.get("status", {})
                    status_name = str(status.get("status_str", "")).casefold()
                    if status_name in {"error", "failed"}:
                        messages = status.get("messages") or []
                        detail = json.dumps(messages, ensure_ascii=False)[:1200]
                        raise ComfyUIError(f"ComfyUI workflow failed: {detail}")
                    outputs = history.get("outputs") or {}
                    images = [image for node in outputs.values() for image in node.get("images", [])]
                    if images:
                        item = images[0]
                        source = _safe_output_path(str(item.get("subfolder", "")), str(item.get("filename", "")))
                        target = _link_project_asset(source, project_id, scene_number)
                        with _CACHE_LOCK:
                            cache = _read_cache()
                            cache[key] = {"filename": source.name, "subfolder": str(source.parent.relative_to(COMFYUI_OUTPUT_DIR.resolve())), "seed": seed}
                            _write_cache(cache)
                        report(100, "Image saved and cached")
                        return target, False, key

                if not progress_seen:
                    report(6, "Waiting for the ComfyUI worker")
                time.sleep(0.8)
            raise ComfyUIError(f"Image generation timed out after {COMFYUI_TIMEOUT_SECONDS} seconds.")
        finally:
            if websocket is not None:
                try:
                    websocket.close()
                except Exception:
                    pass
    finally:
        _GPU_LOCK.release()


def asset_path(project_id: str, filename: str) -> Path | None:
    if not project_id or any(character not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for character in project_id):
        return None
    if not filename or Path(filename).name != filename or any(character in filename for character in "\\/"):
        return None
    root = (COMFYUI_ASSET_ROOT / "projects" / project_id).resolve()
    path = (root / filename).resolve()
    if root not in path.parents or not path.is_file():
        return None
    return path


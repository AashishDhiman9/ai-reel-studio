"""Backend settings loaded from the backend-local environment file."""

import os
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parent / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

COMFYUI_URL = os.getenv("COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
COMFYUI_MODEL_NAME = os.getenv("COMFYUI_MODEL_NAME", "v1-5-pruned-emaonly-fp16.safetensors")
COMFYUI_WIDTH = int(os.getenv("COMFYUI_WIDTH", "512"))
COMFYUI_HEIGHT = int(os.getenv("COMFYUI_HEIGHT", "512"))
COMFYUI_STEPS = int(os.getenv("COMFYUI_STEPS", "20"))
COMFYUI_CFG = float(os.getenv("COMFYUI_CFG", "6.5"))
COMFYUI_TIMEOUT_SECONDS = int(os.getenv("COMFYUI_TIMEOUT_SECONDS", "900"))
AI_REEL_STUDIO_API_URL = os.getenv("AI_REEL_STUDIO_API_URL", "http://127.0.0.1:8000").rstrip("/")
COMFYUI_OUTPUT_DIR = Path(os.getenv(
    "COMFYUI_OUTPUT_DIR",
    r"D:\AI-Tools\ComfyUI\ComfyUI\output",
)).expanduser()
COMFYUI_ASSET_ROOT = COMFYUI_OUTPUT_DIR / "ai-reel-studio"

BLENDER_EXECUTABLE = Path(os.getenv(
    "BLENDER_EXECUTABLE",
    r"D:\AI-Tools\Blender\blender-5.3.0-windows-x64\blender.exe",
)).expanduser()
BLENDER_TEMP_DIR = Path(os.getenv(
    "BLENDER_TEMP_DIR",
    r"D:\AI-Tools\Blender\temp",
)).expanduser()
BLENDER_TIMEOUT_SECONDS = int(os.getenv("BLENDER_TIMEOUT_SECONDS", "2400"))

VIDEO_PROVIDER = os.getenv("VIDEO_PROVIDER", "disabled").casefold()

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is missing. Check your backend/.env file.")

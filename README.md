# AI Reel Studio

AI Reel Studio turns a brief into a storyboard, local narration, subtitles, scene artwork, and a rendered vertical MP4. Its creative agent can make explainers, fictional stories, documentaries, tutorials, comedy, and other short-form formats. Describe the visual direction in your own words; the local image pipeline creates a matching illustration for each scene. Blender 3D remains available as an optional production mode. Remotion adds narration, captions, titles, and music; FFmpeg encodes and checks the result. Gemini creates the research or story, script, and storyboard in one API request per video. If Gemini is unavailable, the studio can render a local draft.

## Start the studio

Open two PowerShell terminals from the project folder.

**Terminal 1 — FastAPI**

```powershell
cd backend
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app:app --reload --port 8000
```

**Terminal 2 — React and Remotion preview**

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:5173`. The backend uses `backend/.env`; `GEMINI_API_KEY` stays on the server. Copy `backend/.env.example` to `.env` if setting up a new checkout.

## Generate a video

1. Enter a topic or story brief, choose 30–90 seconds, language, and any visual direction.
2. Select **Generate video**.
3. Watch the agent, storyboard, ComfyUI scene artwork, voiceover, rendering, and quality stages update from the backend job. Enable Blender when you want the procedural 3D production mode.
4. When the job is ready, play the MP4 and export the Blender scene, 3D footage, still preview, contact sheet, thumbnail, SRT subtitles, and storyboard JSON.

Projects and exports are stored under `generated_videos/projects/`. Voice, procedural music, and transition audio are generated locally. Windows System.Speech voices are used when installed; voice language support depends on the voices available on Windows. Factual drafts should be source-checked before publication.

For offline Hindi narration, install the pinned `piper-tts` backend dependency
and download the `hi_IN-rohan-medium` voice into `assets/voices/` using:

```powershell
cd backend
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m piper_tts.download_voices --download-dir ..\assets\voices hi_IN-rohan-medium
```

The Rohan voice uses the IIT Madras Indic TTS corpus; keep its model card and
license notice with the downloaded model. The voice runs on this machine, and
the generated narration is stored with the project.

Blender is installed separately from the project's Python environment at
`D:\AI-Tools\Blender\blender-5.3.0-windows-x64`. The backend launches it in
background mode with Eevee, 1080x1920 at 30 FPS for final output, or 540x960
for previews. Blender scene files and the final MP4 remain with their project
on Disk C; render frames, logs, and Blender temporary files go under
`D:\AI-Tools\Blender\temp`. Before an animation render, the backend asks
ComfyUI to release its loaded model from VRAM and checks free memory. ComfyUI
remains available and can load the checkpoint again for the next image job.
If there is not enough free VRAM, Blender uses its conservative CPU Cycles path.

## Remotion Studio and local checks

```powershell
cd frontend
npm.cmd run video:studio
npm.cmd run video:render
npm.cmd run build
npm.cmd run lint
```

Backend unit tests:

```powershell
cd backend
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

To re-render an existing storyboard after changing visual code, without making another Gemini request:

```powershell
cd backend
.\venv\Scripts\python.exe rerender_project.py <project_id>
```

FFmpeg and ffprobe should be available on `PATH` for thumbnail creation and final MP4 checks. The current workflow uses local rendering and does not call paid image or video generation services.

## Local ComfyUI image generation

ComfyUI is a separate local service. This setup keeps it and its generated assets on Disk D:

- Installation: `D:\AI-Tools\ComfyUI\ComfyUI`
- Models: `D:\AI-Tools\ComfyUI\ComfyUI\models`
- Input: `D:\AI-Tools\ComfyUI\ComfyUI\input`
- Output and generated project images: `D:\AI-Tools\ComfyUI\ComfyUI\output`
- FastAPI project files and MP4s remain under this repository on Disk C.

Start it with `D:\AI-Tools\ComfyUI\start-comfyui.ps1`. It listens only on
`127.0.0.1:8188`. The backend uses `COMFYUI_URL` from `backend/.env` and the
independent Python environment bundled with ComfyUI; it does not use the
FastAPI `backend/venv` for image inference.

The installed checkpoint is Stable Diffusion 1.5 FP16 at 512x512, batch size 1,
20 steps, with ComfyUI's NVIDIA memory management and CPU VAE. The single
checkpoint is about 2.13 GB and is published under CreativeML OpenRAIL-M; use
the checkpoint in accordance with that license. No video model or second
checkpoint is installed. The backend serializes GPU jobs, caches image prompts,
and stores generated supporting images in Disk D's ComfyUI output tree. Blender
is responsible for the 3D scenes and motion; ComfyUI artwork remains available
as supporting project assets and for the non-3D SVG fallback.

To change the endpoint, model, image size, steps, or output folder, set the
`COMFYUI_*` values in `backend/.env`; `backend/.env.example` lists the defaults.
The optional video provider interface is disabled by default.

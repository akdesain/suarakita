import shutil
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from engine import BASE_DIR, DEFAULT_MODELS, OUTPUTS_DIR, VOICES_DIR, VoiceStudioEngine

app = FastAPI(title="SuaraKita — Studio Suara Human-Interest Unlimited")

# Allow Android Capacitor / PWA / remote web clients to connect cleanly
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = VoiceStudioEngine()
STATIC_DIR = BASE_DIR / "static"
DOCS_DIR = BASE_DIR / "docs"

jobs: Dict[str, Dict[str, Any]] = {}
gen_lock = threading.Lock()

app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")
app.mount("/voices-audio", StaticFiles(directory=str(VOICES_DIR)), name="voices-audio")
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class GenerateRequest(BaseModel):
    text: str
    model_id: str = "Qwen/Qwen3-TTS-12Hz-0.6B-Base"
    voice_id: Optional[str] = None
    language: str = "Auto"
    x_vector_only: bool = False
    strip_tags: bool = True
    apply_tag_dynamics: bool = True
    speed: float = 1.0
    pause_sec: float = 0.25
    temperature: float = 0.7
    top_p: float = 0.9


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse((STATIC_DIR / "index.html").read_text(encoding="utf-8"))


@app.get("/privacy", response_class=HTMLResponse)
def privacy() -> HTMLResponse:
    privacy_file = DOCS_DIR / "privacy.html"
    if privacy_file.exists():
        return HTMLResponse(privacy_file.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Kebijakan Privasi SuaraKita</h1>")


@app.get("/manifest.json")
def manifest() -> FileResponse:
    return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/api/status")
def status() -> Dict[str, Any]:
    return {
        "app": "SuaraKita",
        "version": "2.0.0",
        "hardware": engine.get_hardware_info(),
        "models": DEFAULT_MODELS,
    }


@app.get("/api/voices")
def list_voices() -> Dict[str, Any]:
    return {"voices": engine.list_voices()}


@app.post("/api/voices")
async def upload_voice(
    name: str = Form(...),
    ref_text: str = Form(""),
    file: UploadFile = File(...),
) -> Dict[str, Any]:
    if not file.filename:
        raise HTTPException(status_code=400, detail="File audio tidak valid.")
    ext = Path(file.filename).suffix or ".webm"
    tmp_path = VOICES_DIR / f"_upload_{uuid.uuid4().hex}{ext}"
    try:
        with tmp_path.open("wb") as f:
            shutil.copyfileobj(file.file, f)
        entry = engine.add_voice(name=name, src_path=tmp_path, ref_text=ref_text)
        return {"voice": entry}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Gagal memproses audio: {exc}")
    finally:
        tmp_path.unlink(missing_ok=True)


@app.delete("/api/voices/{voice_id}")
def delete_voice(voice_id: str) -> Dict[str, Any]:
    ok = engine.delete_voice(voice_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Suara tidak ditemukan.")
    return {"deleted": True}


@app.get("/api/history")
def list_history() -> Dict[str, Any]:
    return {"history": engine.list_history()}


@app.post("/api/generate")
def start_generate(req: GenerateRequest) -> Dict[str, Any]:
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Cerita atau naskah tidak boleh kosong.")

    job_id = uuid.uuid4().hex[:12]
    jobs[job_id] = {
        "id": job_id,
        "status": "queued",
        "progress": 0,
        "total": 1,
        "message": "Menyiapkan studio suara...",
        "result": None,
        "error": None,
    }

    def worker() -> None:
        with gen_lock:
            jobs[job_id]["status"] = "running"

            def on_progress(done: int, total: int, msg: str) -> None:
                jobs[job_id]["progress"] = done
                jobs[job_id]["total"] = max(1, total)
                jobs[job_id]["message"] = msg

            try:
                res = engine.generate(
                    text=req.text,
                    model_id=req.model_id,
                    voice_id=req.voice_id,
                    language=req.language,
                    x_vector_only=req.x_vector_only,
                    strip_tags=req.strip_tags,
                    apply_tag_dynamics=req.apply_tag_dynamics,
                    speed=req.speed,
                    pause_sec=req.pause_sec,
                    temperature=req.temperature,
                    top_p=req.top_p,
                    progress_cb=on_progress,
                )
                jobs[job_id]["status"] = "done"
                jobs[job_id]["progress"] = jobs[job_id]["total"]
                jobs[job_id]["message"] = "Selesai!"
                jobs[job_id]["result"] = res
            except Exception as exc:
                jobs[job_id]["status"] = "error"
                jobs[job_id]["error"] = str(exc)
                jobs[job_id]["message"] = f"Terjadi kendala: {exc}"

    threading.Thread(target=worker, daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str) -> Dict[str, Any]:
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job tidak ditemukan.")
    return job


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=7860, reload=False)

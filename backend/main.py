import os
import threading
import traceback
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

try:
    from .translator import translate_file
except ImportError:
    from translator import translate_file

BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "data" / "uploads"
OUTPUT_DIR = BASE_DIR / "data" / "outputs"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Offline Translation MVP", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TASKS: Dict[str, dict] = {}
FRONTEND_DIR = BASE_DIR / "frontend"


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def build_output_name(input_name: str) -> str:
    stem, ext = os.path.splitext(input_name)
    return f"{stem}_en{ext}"


def serve_frontend_file(name: str) -> FileResponse:
    file_path = FRONTEND_DIR / name
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"Frontend file not found: {name}")
    return FileResponse(path=file_path)


def update_task(task_id: str, **fields):
    if task_id in TASKS:
        TASKS[task_id].update(fields)
        TASKS[task_id]["updated_at"] = now_str()


def run_translation(task_id: str):
    task = TASKS[task_id]
    try:
        update_task(task_id, status="preparing_model", progress=10, message="Checking language package")
        update_task(task_id, status="translating", progress=40, message="Translating file")

        translate_file(task["input_path"], task["output_path"], "zh", "en")

        update_task(task_id, status="writing_output", progress=90, message="Finalizing output")
        update_task(task_id, status="completed", progress=100, message="Done")
    except Exception as exc:
        error_type = type(exc).__name__
        trace = traceback.format_exc()
        short_detail = trace[-2000:]
        print(f"[task:{task_id}] {error_type}: {exc}")
        print(trace)
        update_task(
            task_id,
            status="failed",
            message=f"{error_type}: {exc}",
            error_type=error_type,
            error_detail=short_detail,
        )


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "time": now_str(),
        "supported": [".md", ".docx"],
        "mode": "offline",
    }


@app.get("/")
def frontend_index():
    return serve_frontend_file("index.html")


@app.get("/app.js")
def frontend_app_js():
    return serve_frontend_file("app.js")


@app.get("/style.css")
def frontend_style_css():
    return serve_frontend_file("style.css")


@app.post("/api/tasks")
async def create_task(file: UploadFile = File(...)):
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in {".md", ".docx"}:
        raise HTTPException(status_code=400, detail="Only .md and .docx are supported")

    task_id = str(uuid.uuid4())
    input_name = f"{task_id}_{file.filename}"
    input_path = UPLOAD_DIR / input_name

    content = await file.read()
    input_path.write_bytes(content)

    output_name = build_output_name(file.filename)
    output_path = OUTPUT_DIR / f"{task_id}_{output_name}"

    TASKS[task_id] = {
        "task_id": task_id,
        "input_name": file.filename,
        "output_name": output_name,
        "status": "created",
        "progress": 0,
        "message": "Ready to start",
        "error_type": "",
        "error_detail": "",
        "input_path": str(input_path),
        "output_path": str(output_path),
        "created_at": now_str(),
        "updated_at": now_str(),
    }

    return {"task_id": task_id}


@app.post("/api/tasks/{task_id}/start")
def start_task(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task["status"] not in {"created", "failed"}:
        raise HTTPException(status_code=400, detail="Task cannot be started in current state")

    update_task(task_id, status="queued", progress=1, message="Queued")
    thread = threading.Thread(target=run_translation, args=(task_id,), daemon=True)
    thread.start()
    return {"ok": True}


@app.get("/api/tasks/{task_id}")
def get_task(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return {
        "task_id": task["task_id"],
        "input_name": task["input_name"],
        "output_name": task["output_name"],
        "status": task["status"],
        "progress": task["progress"],
        "message": task["message"],
        "error_type": task.get("error_type", ""),
        "error_detail": task.get("error_detail", ""),
        "created_at": task["created_at"],
        "updated_at": task["updated_at"],
    }


@app.get("/api/tasks/{task_id}/download")
def download_result(task_id: str):
    task = TASKS.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task["status"] != "completed":
        raise HTTPException(status_code=400, detail="Task not completed")

    output_path = Path(task["output_path"])
    if not output_path.exists():
        raise HTTPException(status_code=404, detail="Output file missing")

    return FileResponse(path=output_path, filename=task["output_name"])

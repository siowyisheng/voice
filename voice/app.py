from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from .engines import REQUIREMENTS, engine_available
from .estimate import estimate_seconds
from .script import count_words, split_chunks
from .studio import Studio
from .takes import TakeStore
from .voices import load_voices

STATIC = Path(__file__).resolve().parent.parent / "static"


class ScriptIn(BaseModel):
    script: str
    voice: str


def create_app(studio: Studio | None = None) -> FastAPI:
    studio = studio or Studio(load_voices(), TakeStore())
    app = FastAPI(title="Voice")

    def voice_or_404(voice_id: str):
        if voice_id not in studio.voices:
            raise HTTPException(404, f"No such voice: {voice_id}")
        return studio.voices[voice_id]

    def take_json(take):
        return asdict(take)

    def job_json(job):
        return {
            "id": job.id,
            "state": job.state,
            "chunk": job.chunk,
            "chunks": job.chunks,
            "error": job.error,
            "take": take_json(job.take) if job.take else None,
        }

    @app.get("/")
    def index():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/voices")
    def voices():
        return [
            {
                "id": v.id,
                "name": v.name,
                "engine": v.engine,
                "traits": v.traits,
                "available": engine_available(v.engine),
                "install": f"uv sync --extra {v.engine}" if v.engine in REQUIREMENTS else None,
            }
            for v in studio.voices.values()
        ]

    @app.post("/api/estimate")
    def estimate(body: ScriptIn):
        voice_or_404(body.voice)
        rate = studio.rate(body.voice)
        return {
            "words": count_words(body.script),
            "chunks": len(split_chunks(body.script)),
            "seconds": round(estimate_seconds(body.script, rate), 1),
        }

    @app.post("/api/takes", status_code=202)
    def create_take(body: ScriptIn):
        voice_or_404(body.voice)
        try:
            return job_json(studio.submit(body.script, body.voice))
        except ValueError as e:
            raise HTTPException(400, str(e))

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str):
        if job_id not in studio.jobs:
            raise HTTPException(404)
        return job_json(studio.jobs[job_id])

    @app.delete("/api/jobs/{job_id}")
    def cancel_job(job_id: str):
        if job_id not in studio.jobs:
            raise HTTPException(404)
        studio.jobs[job_id].cancel.set()
        return job_json(studio.jobs[job_id])

    @app.get("/api/takes")
    def takes(limit: int = 20):
        return [take_json(t) for t in studio.store.recent(limit)]

    @app.get("/api/takes/{take_id}/audio")
    def take_audio(take_id: str, format: str = "mp3", download: bool = False):
        if format not in ("mp3", "wav"):
            raise HTTPException(400, "format must be mp3 or wav")
        if studio.store.get(take_id) is None:
            raise HTTPException(404)
        path = studio.store.audio_path(take_id, format)
        media = "audio/mpeg" if format == "mp3" else "audio/wav"
        return FileResponse(path, media_type=media, filename=f"{take_id}.{format}" if download else None)

    @app.delete("/api/takes/{take_id}", status_code=204)
    def delete_take(take_id: str):
        if not studio.store.delete(take_id):
            raise HTTPException(404)

    return app


app = create_app()

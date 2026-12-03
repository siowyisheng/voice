"""Producing Takes: Script -> Chunks -> Engine -> joined audio -> stored Take.

Generation runs on one background worker so the GPU only does one Take at a
time. Each job reports which Chunk it's on and can be cancelled between Chunks.
"""

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable

import numpy as np

from .engines import Engine, get_engine
from .estimate import seconds_per_word
from .script import count_words, keep_cues, split_chunks
from .takes import Take, TakeStore
from .voices import Voice

CHUNK_GAP_SECONDS = 0.25


class Cancelled(Exception):
    pass


def render(
    script: str,
    voice: Voice,
    engine: Engine,
    on_chunk: Callable[[int, int], None] = lambda done, total: None,
    cancelled: Callable[[], bool] = lambda: False,
) -> tuple[np.ndarray, int]:
    chunks = split_chunks(script)
    if not chunks:
        raise ValueError("Script has no words to speak")
    parts: list[np.ndarray] = []
    sr = 0
    on_chunk(0, len(chunks))
    for i, chunk in enumerate(chunks):
        if cancelled():
            raise Cancelled()
        audio, sr = engine.synthesize(keep_cues(chunk, engine.cues), voice.engine_settings)
        if parts:
            parts.append(np.zeros(int(CHUNK_GAP_SECONDS * sr), np.float32))
        parts.append(audio.astype(np.float32))
        on_chunk(i + 1, len(chunks))
    return np.concatenate(parts), sr


@dataclass
class Job:
    id: str
    state: str = "queued"  # queued | running | done | cancelled | failed
    chunk: int = 0
    chunks: int = 0
    take: Take | None = None
    error: str | None = None
    cancel: threading.Event = field(default_factory=threading.Event)


class Studio:
    def __init__(self, voices: dict[str, Voice], store: TakeStore, engine_lookup=get_engine):
        self.voices = voices
        self.store = store
        self.engine_lookup = engine_lookup
        self.jobs: dict[str, Job] = {}
        self.worker = ThreadPoolExecutor(max_workers=1)

    def rate(self, voice_id: str) -> float:
        voice = self.voices[voice_id]
        history = [(t.words, t.duration) for t in self.store.recent() if t.voice == voice_id and t.words]
        return seconds_per_word(voice.default_seconds_per_word, history)

    def submit(self, script: str, voice_id: str) -> Job:
        if voice_id not in self.voices:
            raise KeyError(voice_id)
        if count_words(script) == 0:
            raise ValueError("Script has no words to speak")
        job = Job(uuid.uuid4().hex[:12])
        self.jobs[job.id] = job
        self.worker.submit(self._run, job, script, self.voices[voice_id])
        return job

    def _run(self, job: Job, script: str, voice: Voice) -> None:
        if job.cancel.is_set():
            job.state = "cancelled"
            return
        job.state = "running"
        try:
            engine = self.engine_lookup(voice.engine)

            def progress(done: int, total: int) -> None:
                job.chunk, job.chunks = done, total

            audio, sr = render(script, voice, engine, progress, job.cancel.is_set)
            job.take = self.store.save(
                voice=voice.id, engine=engine.name, script=script, words=count_words(script), audio=audio, sr=sr
            )
            job.state = "done"
        except Cancelled:
            job.state = "cancelled"
        except Exception as e:  # surfaced to the page rather than killing the worker
            job.state = "failed"
            job.error = str(e)

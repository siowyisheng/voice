import time

import pytest
from fastapi.testclient import TestClient

from voice.app import create_app
from voice.engines.placeholder import PlaceholderEngine
from voice.estimate import PRIOR_WORDS, seconds_per_word
from voice.script import count_words, keep_cues, split_chunks
from voice.studio import Studio
from voice.takes import TakeStore
from voice.voices import Voice

SCRIPT = (
    "Okay, so here's the thing. Nobody asked for this run [laughs] and yet here we are. "
    "The build is held together by tape... and optimism! Does it work? Absolutely not."
)


# --- Script ---------------------------------------------------------------

def test_cues_are_not_counted_as_words():
    assert count_words("hello [laughs] world [sighs]") == 2


def test_unsupported_cues_are_removed_supported_kept():
    assert keep_cues("hi [laughs] there [sighs] ok", frozenset({"laughs"})) == "hi [laughs] there ok"


def test_chunks_keep_whole_sentences_and_respect_size():
    chunks = split_chunks(SCRIPT, max_chars=60)
    assert len(chunks) > 1
    assert all(c[-1] in ".!?" for c in chunks)
    assert " ".join(chunks) == " ".join(SCRIPT.split())


def test_overlong_sentence_is_its_own_chunk_not_cut():
    long = "word " * 100 + "end."
    assert split_chunks(f"Hi. {long} Bye.", max_chars=50) == ["Hi.", long.strip(), "Bye."]


def test_paragraph_breaks_split_sentences():
    assert split_chunks("Title line\n\nBody text.", max_chars=5) == ["Title line", "Body text."]


def test_empty_or_cue_only_script_has_no_chunks():
    assert split_chunks("   ") == []
    assert split_chunks("[laughs]") == []


# --- Estimate ---------------------------------------------------------------

def test_rate_starts_at_default_and_moves_toward_history():
    assert seconds_per_word(0.4, []) == 0.4
    learned = seconds_per_word(0.4, [(PRIOR_WORDS * 10, PRIOR_WORDS * 10 * 0.3)])
    assert 0.3 < learned < 0.31


# --- Studio + API ---------------------------------------------------------------

@pytest.fixture
def client(tmp_path):
    voice = Voice(id="test", name="Test", engine="placeholder", default_seconds_per_word=0.38)
    studio = Studio({"test": voice}, TakeStore(tmp_path), engine_lookup=lambda name: PlaceholderEngine())
    return TestClient(create_app(studio))


def wait_for(client, job_id):
    for _ in range(200):
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["state"] not in ("queued", "running"):
            return job
        time.sleep(0.02)
    raise AssertionError("job never finished")


def test_generate_take_reports_measured_duration_and_serves_audio(client):
    est = client.post("/api/estimate", json={"script": SCRIPT, "voice": "test"}).json()
    assert est["words"] == count_words(SCRIPT)
    assert est["seconds"] > 0

    job = client.post("/api/takes", json={"script": SCRIPT, "voice": "test"}).json()
    job = wait_for(client, job["id"])
    assert job["state"] == "done"
    assert job["chunk"] == job["chunks"] == len(split_chunks(SCRIPT))
    take = job["take"]
    # The placeholder speaks at roughly commentary pace, so the estimate should be in the right ballpark.
    assert 0.5 * est["seconds"] < take["duration"] < 2 * est["seconds"]

    wav = client.get(f"/api/takes/{take['id']}/audio?format=wav")
    assert wav.status_code == 200 and wav.content[:4] == b"RIFF"
    mp3 = client.get(f"/api/takes/{take['id']}/audio?format=mp3&download=true")
    assert mp3.status_code == 200 and mp3.headers["content-type"] == "audio/mpeg"
    assert "attachment" in mp3.headers["content-disposition"]

    assert [t["id"] for t in client.get("/api/takes").json()] == [take["id"]]


def test_estimate_calibrates_from_past_takes(client):
    before = client.post("/api/estimate", json={"script": SCRIPT, "voice": "test"}).json()["seconds"]
    for _ in range(5):
        wait_for(client, client.post("/api/takes", json={"script": SCRIPT * 3, "voice": "test"}).json()["id"])
    after = client.post("/api/estimate", json={"script": SCRIPT, "voice": "test"}).json()["seconds"]
    actual = client.get("/api/takes").json()[0]["duration"] / 3
    assert abs(after - actual) < abs(before - actual)


def test_cancel_stops_between_chunks(tmp_path):
    class Slow(PlaceholderEngine):
        def synthesize(self, text, settings):
            time.sleep(0.05)
            return super().synthesize(text, settings)

    voice = Voice(id="test", name="Test", engine="slow")
    studio = Studio({"test": voice}, TakeStore(tmp_path), engine_lookup=lambda name: Slow())
    client = TestClient(create_app(studio))
    job = client.post("/api/takes", json={"script": "Sentence. " * 400, "voice": "test"}).json()
    time.sleep(0.1)
    client.delete(f"/api/jobs/{job['id']}")
    job = wait_for(client, job["id"])
    assert job["state"] == "cancelled"
    assert job["chunk"] < job["chunks"]
    assert client.get("/api/takes").json() == []


def test_rejects_empty_script_and_unknown_voice(client):
    assert client.post("/api/takes", json={"script": "  [laughs] ", "voice": "test"}).status_code == 400
    assert client.post("/api/takes", json={"script": "Hi.", "voice": "nope"}).status_code == 404


def test_delete_take(client):
    take = wait_for(client, client.post("/api/takes", json={"script": "Hi.", "voice": "test"}).json()["id"])["take"]
    assert client.delete(f"/api/takes/{take['id']}").status_code == 204
    assert client.get(f"/api/takes/{take['id']}/audio").status_code == 404


def test_take_ids_cannot_escape_the_store(client):
    assert client.get("/api/takes/..%2F..%2Fetc/audio").status_code == 404

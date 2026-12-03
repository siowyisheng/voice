import email.parser
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import numpy as np

from voice.engines import engine_available
from voice.engines.breeze import BreezeEngine
from voice.voices import load_voices


def test_every_shipped_voice_points_at_real_donor_files():
    from voice.engines.common import REPO

    for voice in load_voices().values():
        for key in ("reference_audio", "reference_text"):
            if key in voice.engine_settings:
                assert (REPO / voice.engine_settings[key]).exists(), (voice.id, key)


def test_engine_availability():
    assert engine_available("placeholder")
    assert engine_available("breeze")  # needs no packages, only its server


def test_breeze_sends_reference_instruction_and_mapped_cues():
    seen = {}

    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            msg = email.parser.BytesParser().parsebytes(
                b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body
            )
            for part in msg.get_payload():
                name = part.get_param("name", header="content-disposition")
                seen[name] = part.get_payload(decode=True)
            seen["path"] = self.path
            pcm = (np.ones(2400) * 1000).astype("<i2").tobytes()  # 0.1 s
            self.send_response(200)
            self.end_headers()
            self.wfile.write(pcm)

        def log_message(self, *a):
            pass

    server = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=server.handle_request, daemon=True).start()
    settings = {
        "reference_audio": "donors/libritts-r-3000/reference.wav",
        "reference_text": "donors/libritts-r-3000/reference.txt",
        "instruction": "Dry and quick.",
        "seed": 42,
        "url": f"http://127.0.0.1:{server.server_port}",
    }
    audio, sr = BreezeEngine().synthesize("Well [laughs] that went great.", settings)
    assert sr == 24000 and len(audio) == 2400 and abs(audio[0] - 1000 / 32768) < 1e-6
    assert seen["path"] == "/v1/audio/speech"
    assert seen["text"] == b"Well (laugh) that went great."
    assert seen["instruction"] == b"Dry and quick."
    assert seen["seed"] == b"42"
    assert seen["ref_text"].startswith(b"When I first stood there")
    assert seen["ref_audio"][:4] == b"RIFF"

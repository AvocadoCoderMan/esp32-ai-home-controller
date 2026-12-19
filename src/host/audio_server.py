"""Serve generated speech from data/audio_output for the ESP32 player."""

from functools import partial
import http.server
from pathlib import Path
import socketserver

AUDIO_DIR = Path(__file__).resolve().parents[2] / "data" / "audio_output"


def start_server(port=5000, directory=AUDIO_DIR):
    Path(directory).mkdir(parents=True, exist_ok=True)
    handler = partial(http.server.SimpleHTTPRequestHandler, directory=directory)
    with socketserver.TCPServer(("", port), handler) as httpd:
        print(f"Web server running on port {port}")
        httpd.serve_forever()

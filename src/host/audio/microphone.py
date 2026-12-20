"""Capture mono audio from the system's default microphone."""

from contextlib import contextmanager

import pyaudio

SAMPLE_RATE = 16_000
CHUNK_SIZE = 1_280  # 80 ms at 16 kHz


@contextmanager
def open_microphone():
    audio = pyaudio.PyAudio()
    try:
        stream = audio.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=CHUNK_SIZE,
        )
        try:
            yield stream
        finally:
            stream.close()
    finally:
        audio.terminate()

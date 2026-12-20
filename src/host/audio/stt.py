"""Transcribe a single in-memory WAV with Groq Whisper."""

import os
from io import BytesIO
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq, GroqError

load_dotenv(Path(__file__).resolve().parents[3] / ".env")


def transcribe(wav: BytesIO) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        print("Set GROQ_API_KEY in .env to enable transcription.")
        return ""

    try:
        with Groq(api_key=api_key, timeout=15, max_retries=0) as client:
            result = client.audio.transcriptions.create(
                file=("request.wav", wav, "audio/wav"),
                model="whisper-large-v3",
            )
            return result.text.strip()
    except GroqError as error:
        print(f"Groq transcription failed: {type(error).__name__}")
        return ""

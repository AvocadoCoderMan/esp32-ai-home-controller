"""Listen for Hey Billy and print one complete reply to each request."""

import wave
from enum import Enum, auto
from io import BytesIO

import ai
from audio import stt, vad, wake_word
from audio.microphone import CHUNK_SIZE, SAMPLE_RATE, open_microphone


class State(Enum):
    IDLE = auto()
    LISTENING = auto()
    TRANSCRIBING = auto()
    THINKING = auto()
    RESPONDING = auto()


def make_wav(pcm: bytes) -> BytesIO:
    buffer = BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)  # 16-bit samples
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(pcm)
    buffer.seek(0)  # Groq reads from the start of the WAV.
    return buffer


def main():
    model = wake_word.load_model()
    state = State.IDLE
    wav = None
    text = ""
    reply = ""
    calls = []
    with open_microphone() as mic:
        print("Listening for Hey Billy. Press Ctrl+C to stop.")
        while True:
            if state == State.IDLE:
                chunk = mic.read(CHUNK_SIZE)
                if wake_word.detect(model, chunk):
                    print("Hey Billy detected! Waiting for speech...")
                    state = State.LISTENING

            elif state == State.LISTENING:
                pcm = vad.record_request(mic)
                model.reset()  # Billy's wake-word detector missed the recording.
                if not pcm:
                    print("No speech detected. Listening for Hey Billy...")
                    state = State.IDLE
                    continue

                wav = make_wav(pcm)
                state = State.TRANSCRIBING

            elif state == State.TRANSCRIBING:
                assert wav is not None
                print("Transcribing...")
                # Pause capture while waiting for Groq and OpenRouter.
                mic.stop_stream()
                try:
                    text = stt.transcribe(wav)
                finally:
                    wav.close()

                if not text:
                    mic.start_stream()
                    state = State.IDLE
                    print("No transcript. Listening for Hey Billy...")
                    continue
                state = State.THINKING

            elif state == State.THINKING:
                print("Thinking...")
                reply, calls = ai.handle(text)
                state = State.RESPONDING

            elif state == State.RESPONDING:
                if reply:
                    print(f"Billy: {reply}")
                if not calls:
                    print("Tool call: none")
                for call in calls:
                    print(f"Tool call: {call.function.name} {call.function.arguments}")

                # Reuse the speech timeout for follow-ups. Silence takes us back to IDLE.
                mic.start_stream()
                state = State.LISTENING
                print(f"Listening for a follow-up ({vad.WAIT_MS / 1000:g}s)...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
    except OSError as error:
        raise SystemExit(f"Audio or file error: {error}") from error

"""Record a first request or follow-up using WebRTC voice detection."""

from collections import deque

import webrtcvad

from audio.microphone import SAMPLE_RATE

FRAME_MS = 20
FRAME_SAMPLES = SAMPLE_RATE * FRAME_MS // 1000
WAIT_MS = 5_000
SILENCE_MS = 1_200
MAX_MS = 20_000


def record_request(mic) -> bytes:
    """Return mono PCM, or empty bytes if nobody starts speaking."""
    vad = webrtcvad.Vad(2)
    # Keep the last 300 ms so the first syllable doesn't get cut off.
    lead_in = deque(maxlen=300 // FRAME_MS)
    speech_frames = 0

    # Wait for 60 ms of consecutive speech before committing to a recording.
    for _ in range(WAIT_MS // FRAME_MS):
        frame = mic.read(FRAME_SAMPLES)
        lead_in.append(frame)
        if vad.is_speech(frame, SAMPLE_RATE):
            speech_frames += 1
            if speech_frames == 3:
                break
        else:
            speech_frames = 0
    else:
        return b""

    print("Speech detected. Recording...")
    frames = list(lead_in)
    silence_ms = 0
    while len(frames) * FRAME_MS < MAX_MS:
        frame = mic.read(FRAME_SAMPLES)
        frames.append(frame)
        if vad.is_speech(frame, SAMPLE_RATE):
            silence_ms = 0
        else:
            silence_ms += FRAME_MS
            if silence_ms >= SILENCE_MS:
                break

    return b"".join(frames)

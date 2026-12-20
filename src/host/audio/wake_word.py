"""Local Hey Billy detection with openWakeWord."""

from pathlib import Path

import numpy as np
from openwakeword import Model

MODELS = Path(__file__).resolve().parents[3] / "assets" / "models"
THRESHOLD = 0.4


def load_model() -> Model:
    return Model(
        wakeword_models=[str(MODELS / "hey_billy.onnx")],
        melspec_model_path=str(MODELS / "melspectrogram.onnx"),
        embedding_model_path=str(MODELS / "embedding_model.onnx"),
        inference_framework="onnx",
    )


def detect(model: Model, chunk: bytes) -> bool:
    frame = np.frombuffer(chunk, dtype=np.int16)
    prediction = model.predict(
        frame,
        threshold={"hey_billy": THRESHOLD},
        debounce_time=1.5,  # Avoid repeated triggers from the same phrase.
    )
    return float(prediction["hey_billy"]) >= THRESHOLD # type: ignore

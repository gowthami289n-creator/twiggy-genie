"""Transcribe mono 16 kHz PCM in memory. No audio files or external requests."""

import os, re
from pathlib import Path
from threading import Lock
import numpy as np
from fastapi import HTTPException

lock = Lock()
model = None
MAX_BYTES = 45 * 16000 * 2


def transcribe(audio, language):
    global model
    if len(audio) < 12800 or len(audio) % 2 or len(audio) > MAX_BYTES:
        raise HTTPException(422, "Record between half a second and 45 seconds.")
    samples = np.frombuffer(audio, dtype="<i2").astype(np.float32) / 32768
    if np.sqrt(np.mean(samples**2)) < 0.001:
        raise HTTPException(
            422, "I couldn’t hear you. Check the microphone and try again."
        )
    samples -= samples.mean()
    peak = float(np.max(np.abs(samples)))
    if peak < 0.003:
        raise HTTPException(
            422, "No clear speech. Please move closer to the microphone."
        )
    samples *= min(6.0, 0.9 / peak)
    with lock:
        if model is None:
            from pywhispercpp.model import Model

            path = Path(os.getenv("TWIGGY_WHISPER_MODEL", "ggml-base.bin")).resolve()
            if not path.is_file():
                raise HTTPException(
                    503,
                    "Voice input is unavailable on this server. Please type your request.",
                )
            model = Model(
                str(path),
                context_params={"use_gpu": False},
                n_threads=1 if os.getenv("RENDER_EXTERNAL_HOSTNAME") else 4,
                no_context=True,
                print_progress=False,
                print_realtime=False,
                print_timestamps=False,
                redirect_whispercpp_logs_to=None,
            )
        segments = model.transcribe(
            samples,
            language=language,
            translate=False,
            temperature=0.0,
            no_context=True,
            initial_prompt="Food delivery in India. Prices in rupees. Butter chicken, masala dosa, idli, sambar, biryani, paneer, rasmalai, eggs, peanuts, gluten, shellfish.",
        )
        text = " ".join(x.text.strip() for x in segments).strip()
    text = re.sub(
        r"(?i)\[(?:music|silence|blank_audio|noise|applause|inaudible|unintelligible)\]|\((?:music|silence|noise|inaudible)\)|[♪♫]",
        " ",
        text,
    ).strip()
    if not any(c.isalnum() for c in text):
        raise HTTPException(422, "No words detected. Try speaking closer to the mic.")
    return {"text": text}

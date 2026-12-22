"""Build-time only. Pin and verify the multilingual whisper.cpp model."""
import hashlib
import os
from pathlib import Path
import httpx

URL = (
    "https://huggingface.co/ggerganov/whisper.cpp/resolve/"
    "5359861c739e955e79d9a303bcbc70fb988958b1/ggml-tiny-q5_1.bin"
)
SHA256 = "818710568da3ca15689e31a743197b520007872ff9576237bda97bd1b469c3d7"


def install(path):
    tmp = path.with_suffix(".part")
    digest = hashlib.sha256()
    try:
        with httpx.stream("GET", URL, follow_redirects=True, timeout=90) as response:
            response.raise_for_status()
            with tmp.open("wb") as out:
                for chunk in response.iter_bytes():
                    digest.update(chunk)
                    out.write(chunk)
        if digest.hexdigest() != SHA256:
            raise ValueError("Speech model checksum mismatch")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    install(Path(os.environ["TWIGGY_WHISPER_MODEL"]))

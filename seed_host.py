"""Read only the six authenticated-by-checksum files from an operator-supplied archive."""

import hashlib, os, io, zipfile
from pathlib import Path
import httpx


def verified_files(blob):
    expected = {
        Path(path).name: digest
        for digest, path in (
            line.split() for line in Path("SHA256SUMS").read_text().splitlines()
        )
    }
    result = {}
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        for entry in archive.infolist():
            name = Path(entry.filename).name
            if name not in expected:
                continue
            if name in result or entry.file_size > 8_000_000:
                raise ValueError("Unexpected data entry")
            data = archive.read(entry)
            if hashlib.sha256(data).hexdigest() != expected[name]:
                raise ValueError("Dataset checksum mismatch")
            result[name] = data
    if set(result) != set(expected):
        raise ValueError("Incomplete dataset")
    return result


if __name__ == "__main__":
    url = os.getenv("TWIGGY_DATA_ZIP_URL")
    if url and not Path("data/dishes.json").exists():
        if not url.startswith("https://"):
            raise SystemExit("HTTPS dataset URL required")
        try:
            with httpx.stream("GET", url, timeout=30, trust_env=False) as r:
                r.raise_for_status()
                blob = bytearray()
                for chunk in r.iter_bytes():
                    blob.extend(chunk)
                    if len(blob) > 10_000_000:
                        raise ValueError("Oversize archive")
            for name, data in verified_files(blob).items():
                (Path("data") / name).write_bytes(data)
        except Exception:
            raise SystemExit(
                "Cannot load verified dataset. Check the private source URL and checksums."
            ) from None

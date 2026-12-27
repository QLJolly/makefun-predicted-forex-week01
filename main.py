"""Sandbox entrypoint: copy PREDICTED.json to /output/PREDICTED.json.

Runs offline with the standard library only; byte-identical on repeat runs.
"""
from __future__ import annotations

import shutil
from pathlib import Path


def find_bind_file() -> Path:
    here = Path(__file__).resolve().parent
    for candidate in (here / "PREDICTED.json", Path("/bot/PREDICTED.json")):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("PREDICTED.json not found beside main.py or in /bot")


def main() -> None:
    source = find_bind_file()
    output_dir = Path("/output")
    try:
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        output_dir = Path("output")
        output_dir.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, output_dir / "PREDICTED.json")


if __name__ == "__main__":
    main()

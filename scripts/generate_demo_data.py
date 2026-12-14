from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "server"
if str(SERVER) not in sys.path:
    sys.path.insert(0, str(SERVER))

from app.services.demo_generator import build_demo_evidence_files  # noqa: E402


def write_demo_files_to_dir(output_dir: Path) -> Dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written: Dict[str, Path] = {}
    for fname, _mime, data in build_demo_evidence_files():
        p = output_dir / fname
        p.write_bytes(data)
        written[fname] = p
    return written


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "demo_output"
    files = write_demo_files_to_dir(out)
    for name, path in files.items():
        print(f"Generated DEMO ONLY file: {name} -> {path} ({path.stat().st_size} bytes)")

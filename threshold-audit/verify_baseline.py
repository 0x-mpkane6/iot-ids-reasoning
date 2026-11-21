"""Verify the frozen source-file fingerprints in baseline.lock.json."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
LOCK = Path(__file__).with_name("baseline.lock.json")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    lock = json.loads(LOCK.read_text(encoding="utf-8"))
    failures = []
    for item in lock["source_files"]:
        relative = Path(item["path"])
        path = ROOT / relative
        if not path.is_file():
            failures.append(f"MISSING {relative}")
            continue
        actual = sha256(path)
        if actual != item["sha256"]:
            failures.append(f"CHANGED {relative}: {actual}")
        else:
            print(f"OK {relative}")
    if failures:
        print("\n".join(failures))
        return 1
    print(f"Baseline verified: {len(lock['source_files'])} files match")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

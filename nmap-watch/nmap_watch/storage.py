import json
import os


def save(scan: dict, path: str) -> None:
    with open(path, "w") as f:
        json.dump(scan, f, indent=2)


def load(path: str) -> dict | None:
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)

"""Load site course configuration.

Real course names and score weightings live in courses.json, which is
gitignored. courses.example.json documents the shape.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

CONFIG = Path(__file__).resolve().parent / "courses.json"
EXAMPLE = CONFIG.with_name("courses.example.json")


def load():
    if not CONFIG.exists():
        sys.exit(
            f"missing {CONFIG.name}\n"
            f"  cp {EXAMPLE.name} {CONFIG.name} and edit it for this site"
        )
    return json.loads(CONFIG.read_text(encoding="utf-8"))["courses"]

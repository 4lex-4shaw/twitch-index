#!/usr/bin/env python3
"""Export latest.json to a self-contained Chrome-ready HTML page."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEN = Path(__file__).resolve().parent / "_gen_html_inline.py"


def main() -> int:
    # Reuse the generator by importing build from scrape... simpler: exec the known generator path
    # Keep this as a thin wrapper that shells the same logic via scrape_and_build companion
    latest = ROOT / "output" / "latest.json"
    if not latest.exists():
        print("missing latest.json", file=sys.stderr)
        return 1
    # Import sibling generator function if present; else run embedded
    from pathlib import Path as P
    script = P(__file__).with_name("render_html.py")
    if script.exists():
        return subprocess.call([sys.executable, str(script)])
    print("render_html.py missing", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

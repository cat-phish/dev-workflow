#!/usr/bin/env python3
"""Claude Code Stop hook: gentle, low-noise reminder when context grows large.

Reads the Stop hook JSON payload from stdin. Checks the session transcript file
size and prints a user-facing systemMessage at most once per size tier
(250 KB and 500 KB), resetting automatically if the transcript shrinks after
/compact. Never blocks Claude or triggers an extra model turn.
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

TIERS_KB = (250, 500, 800)


def safe_session_id(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "", raw or "")
    return cleaned[:128]


def main() -> int:
    if sys.stdin.isatty():
        return 0
    try:
        payload = json.load(sys.stdin)
    except Exception:
        return 0

    if payload.get("stop_hook_active"):
        return 0

    transcript = payload.get("transcript_path")
    session_id = safe_session_id(str(payload.get("session_id", "")))
    if not transcript or not session_id:
        return 0

    tpath = Path(transcript)
    try:
        size_kb = tpath.stat().st_size // 1024
    except OSError:
        return 0

    state_file = Path(tempfile.gettempdir()) / f"wf-context-nudge-{session_id}.json"
    last_tier = 0
    if state_file.is_file():
        try:
            data = json.loads(state_file.read_text(encoding="utf-8"))
            last_size = int(data.get("last_size_kb", 0))
            last_tier = int(data.get("last_tier", 0))
            # Transcript shrank (e.g. /compact): reset tier tracking.
            if size_kb + 40 < last_size:
                last_tier = 0
        except Exception:
            last_tier = 0

    reached = 0
    for tier in TIERS_KB:
        if size_kb >= tier:
            reached = tier

    try:
        state_file.write_text(
            json.dumps({"last_size_kb": size_kb, "last_tier": max(last_tier, reached)}),
            encoding="utf-8",
        )
    except OSError:
        pass

    if reached > last_tier:
        msg = (
            f"[wf] Session transcript is ~{size_kb} KB. "
            "At the next natural break, consider running /handoff and opening a fresh chat (or /compact)."
        )
        print(json.dumps({"continue": True, "systemMessage": msg}))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

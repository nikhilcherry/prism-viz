#!/usr/bin/env python3
"""
Streams a scripted fixture session into a live lab/ directory, in real time.

    python replay.py fixtures/demo-session/ --speed 4

Everything the board shows comes out of this: no hardware, no API calls, no network.
Writes are atomic (tmp + os.replace) so the bridge never sees a torn file.

    --speed N     play N times faster (default 1)
    --out DIR     where to write (default lab/)
    --loop        restart when the session ends, forever (soak testing)
    --keep        do not wipe the output directory first
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from pathlib import Path

WRITERS = {
    "claim": lambda root, p: root / "claims" / f"{p['id']}.json",
    "verdict": lambda root, p: root / "verdicts" / f"{p['claim_id']}.{p['verifier']}.json",
    "board": lambda root, p: root / "board.json",
}


class LabLock:
    """
    Exactly one replay may own a lab directory at a time. Two writers interleave
    their sessions into the same feed and the board looks broken in a way that is
    very hard to read as "you started it twice" — so refuse up front.
    """

    def __init__(self, root: Path):
        self.path = root / ".replay.lock"
        self.fd = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            other = self.path.read_text().strip() or "?"
            if other.isdigit() and not _alive(int(other)):
                print(f"[replay] clearing stale lock from pid {other}")
                self.path.unlink(missing_ok=True)
                self.fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            else:
                raise SystemExit(
                    f"another replay (pid {other}) is already writing {self.path.parent}.\n"
                    f"stop it first, or use --out to write somewhere else."
                )
        os.write(self.fd, str(os.getpid()).encode())
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            os.close(self.fd)
        self.path.unlink(missing_ok=True)


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, ValueError):
        return False
    except PermissionError:
        return True
    return True


def write_atomic(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)  # atomic within a filesystem


def prepare(root: Path, keep: bool) -> None:
    if not keep and root.exists():
        for sub in ("claims", "verdicts"):
            shutil.rmtree(root / sub, ignore_errors=True)
        (root / "feed.jsonl").unlink(missing_ok=True)
        (root / "board.json").unlink(missing_ok=True)
    for sub in ("claims", "verdicts", "captures"):
        (root / sub).mkdir(parents=True, exist_ok=True)


def play(script: list[dict], root: Path, speed: float) -> None:
    feed_path = root / "feed.jsonl"
    start = time.monotonic()
    for entry in script:
        due = start + entry["at"] / speed
        delay = due - time.monotonic()
        if delay > 0:
            time.sleep(delay)

        kind, payload = entry["kind"], entry["payload"]
        if kind == "feed":
            with feed_path.open("a") as fh:  # append-only, line-atomic at this size
                fh.write(json.dumps(payload) + "\n")
                fh.flush()
            label = payload.get("text", "")[:72]
        else:
            path = WRITERS[kind](root, payload)
            write_atomic(path, json.dumps(payload, indent=2))
            label = path.name
        print(f"  {entry['at']:7.2f}s  {kind:<8} {label}", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("session", type=Path, help="fixture directory containing script.jsonl")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--out", type=Path, default=Path("lab"))
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()

    script_path = args.session / "script.jsonl" if args.session.is_dir() else args.session
    if not script_path.exists():
        print(f"no script at {script_path}", file=sys.stderr)
        return 1
    if args.speed <= 0:
        print("--speed must be > 0", file=sys.stderr)
        return 1

    script = [json.loads(l) for l in script_path.read_text().splitlines() if l.strip()]
    script.sort(key=lambda e: e["at"])
    root = args.out.resolve()

    root.mkdir(parents=True, exist_ok=True)
    with LabLock(root):
        run = 0
        while True:
            run += 1
            prepare(root, args.keep and run == 1)
            dur = script[-1]["at"] / args.speed
            print(f"[replay] {script_path} -> {root}  ({len(script)} events, "
                  f"{dur:.0f}s at {args.speed}x){' loop ' + str(run) if args.loop else ''}")
            play(script, root, args.speed)
            print(f"[replay] session complete ({len(script)} events)")
            if not args.loop:
                return 0
            time.sleep(2.0)


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n[replay] stopped")

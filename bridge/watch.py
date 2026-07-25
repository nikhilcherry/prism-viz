#!/usr/bin/env python3
"""
prism-viz bridge: watches a lab/ directory and streams it to the board over a websocket.

Read-only. Never writes into lab/. See SCHEMA.md for the file contract.

    python bridge/watch.py [lab/] [--port 8420] [--poll]

Protocol (server -> client, one JSON object per message):

    {"type":"snapshot", "claims":[...], "feed":[...], "board":{...}}   on connect
    {"type":"claims",   "claims":[...]}    one or more claims created/changed status
    {"type":"feed",     "events":[...]}    new activity lines
    {"type":"board",    "board":{...}}     session state changed

Every claim carries a derived "status": filed | verified | killed, plus the verdicts
filed against it. The client never has to reason about the verdict files itself.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

import websockets
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer
from watchdog.observers.polling import PollingObserver

# A claim becomes a fact at this many surviving verdicts, and dies at the first kill.
MIN_VERIFIERS = 2
# Ring buffer for the feed. Bounded so a 30-minute soak cannot grow memory.
FEED_CAP = 400


def read_json(path: Path, tries: int = 5):
    """
    Read a JSON file, tolerating a torn read from a non-atomic writer (a human with
    a text editor). Total worst-case stall is ~100 ms, short enough to sit on the
    event loop; atomic writers never hit the retry path at all.
    """
    if not path.exists():
        return None  # replay wipes the dir between runs; not an error
    for i in range(tries):
        try:
            text = path.read_text()
            if text.strip():
                return json.loads(text)
        except FileNotFoundError:
            return None
        except (json.JSONDecodeError, OSError):
            pass
        time.sleep(0.02)
    print(f"[bridge] giving up on unparseable {path.name}", file=sys.stderr)
    return None


class Lab:
    """In-memory mirror of the lab directory."""

    def __init__(self, root: Path):
        self.root = root
        self.claims: dict[str, dict] = {}
        self.verdicts: dict[str, dict[str, dict]] = {}  # claim_id -> verifier -> verdict
        self.feed: list[dict] = []
        self.board: dict = {}
        self._feed_offset = 0
        self.restarted = False  # set when a new session overwrites the old one

    # -- derivation ------------------------------------------------------
    def status_of(self, claim_id: str) -> str:
        vs = list(self.verdicts.get(claim_id, {}).values())
        if any(v.get("verdict") == "killed" for v in vs):
            return "killed"
        if sum(1 for v in vs if v.get("verdict") == "survived") >= MIN_VERIFIERS:
            return "verified"
        return "filed"

    def view(self, claim_id: str) -> dict | None:
        claim = self.claims.get(claim_id)
        if not claim:
            return None
        vs = sorted(
            self.verdicts.get(claim_id, {}).values(), key=lambda v: v.get("t", "")
        )
        return {**claim, "status": self.status_of(claim_id), "verdicts": vs}

    def snapshot(self) -> dict:
        claims = [self.view(cid) for cid in self.claims]
        return {
            "type": "snapshot",
            "claims": [c for c in claims if c],
            "feed": self.feed[-FEED_CAP:],
            "board": self.board,
            "min_verifiers": MIN_VERIFIERS,
        }

    # -- ingest ----------------------------------------------------------
    def load_claim(self, path: Path) -> list[str]:
        data = read_json(path)
        if not data:
            return []
        cid = data.get("id") or path.stem
        data["id"] = cid
        self.claims[cid] = data
        return [cid]

    def load_verdict(self, path: Path) -> list[str]:
        data = read_json(path)
        if not data:
            return []
        # verdicts/<claim-id>.<verifier>.json — fall back to the filename if fields are absent
        stem = path.stem
        cid = data.get("claim_id") or stem.rsplit(".", 1)[0]
        verifier = data.get("verifier") or stem.rsplit(".", 1)[-1]
        data["claim_id"], data["verifier"] = cid, verifier
        self.verdicts.setdefault(cid, {})[verifier] = data
        return [cid] if cid in self.claims else []

    def load_board(self) -> bool:
        data = read_json(self.root / "board.json")
        if data and data != self.board:
            self.board = data
            return True
        return False

    def forget(self, path: Path) -> list[str]:
        """A claim or verdict file was deleted — drop it from the mirror."""
        if path.parent.name == "claims":
            cid = path.stem
            if self.claims.pop(cid, None) is not None:
                self.verdicts.pop(cid, None)
                return [cid]
        elif path.parent.name == "verdicts":
            cid, _, verifier = path.stem.rpartition(".")
            if self.verdicts.get(cid, {}).pop(verifier, None) is not None:
                return [cid] if cid in self.claims else []
        return []

    def read_feed(self) -> list[dict]:
        """Tail feed.jsonl from the last offset. Handles truncation/rewrite."""
        path = self.root / "feed.jsonl"
        if not path.exists():
            return []
        size = path.stat().st_size
        if size < self._feed_offset:
            # The log shrank: a new session started on top of the old one.
            self._feed_offset, self.feed = 0, []
            self.restarted = True
        if size == self._feed_offset:
            return []
        fresh = []
        with path.open("r") as fh:
            fh.seek(self._feed_offset)
            for line in fh:
                if not line.endswith("\n"):  # partial trailing write; pick it up next tick
                    break
                self._feed_offset += len(line.encode())
                line = line.strip()
                if not line:
                    continue
                try:
                    fresh.append(json.loads(line))
                except json.JSONDecodeError:
                    print(f"[bridge] skipping bad feed line: {line[:80]}", file=sys.stderr)
        self.feed.extend(fresh)
        del self.feed[:-FEED_CAP]  # bounded
        return fresh

    def reset(self) -> None:
        self.claims.clear()
        self.verdicts.clear()
        self.feed.clear()
        self.board = {}
        self._feed_offset = 0

    def scan(self) -> None:
        """Full cold read of the directory."""
        for p in sorted((self.root / "claims").glob("*.json")):
            self.load_claim(p)
        for p in sorted((self.root / "verdicts").glob("*.json")):
            self.load_verdict(p)
        self.load_board()
        self.read_feed()


class Handler(FileSystemEventHandler):
    """Bounces filesystem events onto the asyncio loop."""

    def __init__(self, loop, queue):
        self.loop, self.queue = loop, queue

    def _push(self, event):
        if event.is_directory:
            return
        path = Path(event.src_path)
        if path.suffix in (".json", ".jsonl") and not path.name.endswith(".tmp"):
            self.loop.call_soon_threadsafe(self.queue.put_nowait, path)

    on_created = on_modified = on_deleted = _push

    def on_moved(self, event):
        """Atomic writers (tmp -> os.replace) land here, on the destination path."""
        if not event.is_directory:
            self.loop.call_soon_threadsafe(self.queue.put_nowait, Path(event.dest_path))


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("lab", nargs="?", default="lab", type=Path)
    ap.add_argument("--port", type=int, default=8420)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--poll", action="store_true", help="use polling (network filesystems)")
    args = ap.parse_args()

    root: Path = args.lab.resolve()
    for sub in ("claims", "verdicts", "captures"):
        (root / sub).mkdir(parents=True, exist_ok=True)

    lab = Lab(root)
    lab.scan()
    print(f"[bridge] watching {root}  ({len(lab.claims)} claims, {len(lab.feed)} feed lines)")

    clients: set = set()

    async def broadcast(msg: dict) -> None:
        if not clients:
            return
        payload = json.dumps(msg)
        await asyncio.gather(
            *(c.send(payload) for c in list(clients)), return_exceptions=True
        )

    async def serve(ws):
        clients.add(ws)
        print(f"[bridge] client connected ({len(clients)} total)")
        try:
            await ws.send(json.dumps(lab.snapshot()))
            await ws.wait_closed()
        finally:
            clients.discard(ws)
            print(f"[bridge] client gone ({len(clients)} left)")

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()
    observer = (PollingObserver if args.poll else Observer)()
    observer.schedule(Handler(loop, queue), str(root), recursive=True)
    observer.start()

    async def drain() -> None:
        """Coalesce a burst of filesystem events into one broadcast."""
        while True:
            paths = {await queue.get()}
            await asyncio.sleep(0.05)  # let a burst settle
            while not queue.empty():
                paths.add(queue.get_nowait())

            touched: set[str] = set()
            board_changed = False
            for path in paths:
                try:
                    if path.name == "feed.jsonl":
                        continue  # handled once, below
                    if path.name == "board.json":
                        board_changed |= lab.load_board()
                    elif not path.exists():
                        touched.update(lab.forget(path))
                    elif path.parent.name == "claims":
                        touched.update(lab.load_claim(path))
                    elif path.parent.name == "verdicts":
                        touched.update(lab.load_verdict(path))
                except OSError:
                    continue  # deleted mid-flight

            events = lab.read_feed()

            # A new session overwrote the old one (replay --loop, or a fresh run).
            # Re-read from cold and re-seed every client, so nothing stale survives.
            if lab.restarted:
                lab.reset()          # clears the restart flag's cause
                lab.scan()
                lab.restarted = False
                print("[bridge] session restarted — resnapshotting clients")
                await broadcast(lab.snapshot())
                continue

            if events:
                await broadcast({"type": "feed", "events": events})
            if touched:
                views = [lab.view(c) for c in touched]
                # a touched id with no view left is a claim whose file went away —
                # the client has to be told to drop it, not just left with stale data
                await broadcast({
                    "type": "claims",
                    "claims": [v for v in views if v],
                    "removed": sorted(c for c in touched if lab.view(c) is None),
                })
            if board_changed:
                await broadcast({"type": "board", "board": lab.board})

    try:
        async with websockets.serve(serve, args.host, args.port, ping_interval=20):
            print(f"[bridge] ws://{args.host}:{args.port}  — ctrl-c to stop")
            await drain()
    finally:
        observer.stop()
        observer.join()


if __name__ == "__main__":
    # line-buffered so the log is useful when piped to a file or a run script
    sys.stdout.reconfigure(line_buffering=True)
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[bridge] stopped")

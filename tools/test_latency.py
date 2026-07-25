#!/usr/bin/env python3
"""
Acceptance check: a claim written into lab/claims/ by hand reaches a connected board
in well under a second, and its verdicts flip it to a fact.

    python tools/test_latency.py [lab/]

Writes a throwaway claim (clm-probe), measures the round trip, then removes it and
confirms the board is told to drop it too.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path

import websockets

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "lab").resolve()
URL = "ws://127.0.0.1:8420"
CID = "clm-probe"

CLAIM = {
    "id": CID, "generation": 99, "agent": "hand", "instrument": "echo",
    "t": "2026-07-25T23:59:00.000Z",
    "statement": "Hand-dropped probe claim",
    "plain": "A human dropped this file in by hand",
    "effect": {"value": 1.0, "unit": "m", "ci": [0.9, 1.1], "d": 1.0},
    "null_control": {"label": "none", "passed": True, "p": 0.5},
    "stat": {"name": "probe", "value": 1, "p": 0.01, "n": 10},
    "series": {"x_unit": "m", "y_unit": "dB", "x_max": 2.0,
               "values": [0, 1, 4, 9, 4, 1, 0, 1, 0, 2, 0, 1]},
}


def verdict(v: str) -> dict:
    return {"claim_id": CID, "verifier": v, "t": "2026-07-25T23:59:01.000Z",
            "attack": "probe", "verdict": "survived", "reason": "probe"}


async def await_claim(ws, predicate, timeout=5.0):
    """Wait for a message carrying our probe claim that satisfies predicate."""
    deadline = time.monotonic() + timeout
    while True:
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError
        msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=left))
        for c in msg.get("claims", []):
            if c["id"] == CID and predicate(c):
                return c


async def main() -> int:
    paths = [ROOT / "claims" / f"{CID}.json"] + [
        ROOT / "verdicts" / f"{CID}.probe-{i}.json" for i in (1, 2)
    ]
    for p in paths:
        p.unlink(missing_ok=True)

    async with websockets.connect(URL) as ws:
        await ws.recv()  # snapshot
        await asyncio.sleep(0.3)
        ok = True

        # 1. a claim appears
        t0 = time.monotonic()
        paths[0].write_text(json.dumps(CLAIM, indent=2))
        try:
            c = await await_claim(ws, lambda c: True)
            dt = (time.monotonic() - t0) * 1000
            print(f"  claim appeared in {dt:6.0f} ms  (status={c['status']})  "
                  f"{'PASS' if dt < 1000 else 'FAIL'}")
            ok &= dt < 1000
        except TimeoutError:
            print("  claim never appeared                        FAIL")
            ok = False

        # 2. two verdicts promote it to a fact
        t0 = time.monotonic()
        for i in (1, 2):
            (ROOT / "verdicts" / f"{CID}.probe-{i}.json").write_text(json.dumps(verdict(f"probe-{i}")))
        try:
            await await_claim(ws, lambda c: c["status"] == "verified")
            dt = (time.monotonic() - t0) * 1000
            print(f"  promoted to fact in {dt:6.0f} ms                 "
                  f"{'PASS' if dt < 1000 else 'FAIL'}")
            ok &= dt < 1000
        except TimeoutError:
            print("  never promoted to verified                  FAIL")
            ok = False

        # 3. deleting the files retracts it from the board
        t0 = time.monotonic()
        for p in paths:
            p.unlink(missing_ok=True)
        deadline = time.monotonic() + 3.0
        retracted = False
        while not retracted and time.monotonic() < deadline:
            try:
                msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=deadline - time.monotonic()))
            except asyncio.TimeoutError:
                break
            retracted = CID in msg.get("removed", [])
        if retracted:
            print(f"  retraction propagated in {(time.monotonic()-t0)*1000:6.0f} ms        PASS")
        else:
            print("  claim never retracted from the board        FAIL")
            ok = False

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

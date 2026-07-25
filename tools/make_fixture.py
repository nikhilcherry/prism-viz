#!/usr/bin/env python3
"""
Generates fixtures/demo-session/script.jsonl — a scripted fake lab session.

Deterministic (seeded), so the demo is identical every run. Regenerate with:

    python tools/make_fixture.py

The narrative is deliberate: the board fills with facts, but three claims get killed
along the way — an instrument artefact, a failed null control, and a harmonic mistaken
for a second person. The kills are the credibility moments, so they are spaced through
the session rather than bunched at the start.
"""

from __future__ import annotations

import json
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "fixtures" / "demo-session"
T0 = datetime(2026, 7, 25, 20, 40, 0, tzinfo=timezone.utc)
rng = random.Random(20260725)

script: list[dict] = []


def at(seconds: float) -> str:
    return (T0 + timedelta(seconds=seconds)).isoformat().replace("+00:00", "Z")


def emit(t: float, kind: str, payload: dict) -> None:
    script.append({"at": round(t, 2), "kind": kind, "payload": payload})


def feed(t: float, agent: str, kind: str, text: str, claim_id: str | None = None) -> None:
    ev = {"t": at(t), "agent": agent, "kind": kind, "text": text}
    if claim_id:
        ev["claim_id"] = claim_id
    emit(t, "feed", ev)


def board(t: float, generation: int, agents: list[tuple[str, str, bool]], status="running") -> None:
    emit(t, "board", {
        "session": "sess-01",
        "started": at(0),
        "generation": generation,
        "status": status,
        "agents": [{"id": a, "role": r, "alive": alive} for a, r, alive in agents],
    })


# ---------------------------------------------------------------- signal synthesis

def echo_trace(peak_m: float, snr: float, n: int = 96, span: float = 5.0) -> list[float]:
    """Ultrasonic range envelope: noise floor + a gaussian return at peak_m."""
    out = []
    for i in range(n):
        x = i / (n - 1) * span
        floor = 2.2 * rng.gauss(0, 1) + 6 * math.exp(-x * 1.4)  # ring-down near the transducer
        ret = snr * math.exp(-(((x - peak_m) / 0.16) ** 2))
        out.append(round(floor + ret, 2))
    return out


def rssi_trace(mean: float, n: int = 80) -> list[float]:
    out, v = [], mean
    for _ in range(n):
        v += rng.gauss(0, 1.6)
        v += (mean - v) * 0.25  # mean-reverting
        out.append(round(v, 1))
    return out


def motion_trace(n: int = 96) -> list[float]:
    out = []
    for i in range(n):
        base = abs(rng.gauss(0, 0.6))
        burst = 4.5 if 30 <= i <= 36 or 61 <= i <= 65 else 0
        out.append(round(base + burst * rng.uniform(0.7, 1.0), 2))
    return out


def breath_trace(rate_hz: float, n: int = 120, secs: float = 30.0) -> list[float]:
    out = []
    for i in range(n):
        t = i / (n - 1) * secs
        v = math.sin(2 * math.pi * rate_hz * t)
        v += 0.18 * math.sin(2 * math.pi * rate_hz * 2 * t)  # chest-wall harmonic
        out.append(round(v + rng.gauss(0, 0.09), 3))
    return out


# ---------------------------------------------------------------- the session

AGENTS_G1 = [("agent-1", "echo", True), ("agent-2", "echo", True), ("agent-3", "ble", True)]
AGENTS_G2 = AGENTS_G1 + [("agent-4", "ble", True), ("agent-5", "motion", True)]
AGENTS_G3 = [("agent-1", "echo", True), ("agent-2", "echo", True), ("agent-3", "ble", False),
             ("agent-4", "ble", True), ("agent-5", "motion", True), ("agent-6", "breath", True)]

board(0.0, 1, AGENTS_G1)
feed(0.2, "lab", "system", "generation 1 — 3 agents spawned, instruments cold")
feed(1.0, "lab", "system", "prism-echo online: 40 kHz sweep, 240 sweeps per measurement")


def claim_block(
    t: float, cid: str, agent: str, generation: int, instrument: str,
    hypothesis: str, experiment: str, null_text: str,
    claim: dict, attacks: list[tuple[str, str, str, str, dict | None]],
) -> None:
    """Lays out one full hypothesis -> measurement -> null -> claim -> attacks arc."""
    feed(t, agent, "hypothesis", hypothesis, cid)
    feed(t + 2.4, agent, "experiment", experiment, cid)
    feed(t + 5.0, agent, "null", null_text, cid)
    claim["id"], claim["agent"], claim["generation"] = cid, agent, generation
    claim["instrument"], claim["t"] = instrument, at(t + 7.5)
    emit(t + 7.5, "claim", claim)
    feed(t + 7.6, agent, "claim", f"claim filed: {claim['plain']}", cid)
    for i, (vt, verifier, attack, verdict, extra) in enumerate(attacks):
        feed(t + vt, verifier, "attack", attack, cid)
        v = {
            "claim_id": cid, "verifier": verifier, "t": at(t + vt + 2.6),
            "attack": attack, "verdict": verdict,
            "reason": (extra or {}).get("reason", ""),
        }
        if extra and "recomputed" in extra:
            v["recomputed"] = extra["recomputed"]
        emit(t + vt + 2.6, "verdict", v)
        feed(t + vt + 2.7, verifier, verdict,
             f"{cid} {'survives' if verdict == 'survived' else 'KILLED'}: {v['reason']}", cid)


# --- generation 1 -----------------------------------------------------------
claim_block(
    3.0, "clm-0001", "agent-1", 1, "echo",
    "strong periodic return near 3 m on the 40 kHz axis",
    "sweeping 0–5 m, 240 sweeps, 12 s integration",
    "null control: same sweep with transducer face covered",
    {
        "statement": "Specular reflector at 3.02 m on the 40 kHz axis",
        "plain": "A flat, hard surface sits 3 metres away",
        "effect": {"value": 3.02, "unit": "m", "ci": [2.94, 3.10], "d": 2.4},
        "null_control": {"label": "transducer covered, 240 sweeps", "passed": True, "p": 0.31},
        "stat": {"name": "peak SNR", "value": 18.4, "p": 0.0007, "n": 240},
        "series": {"x_unit": "m", "y_unit": "dB", "x_max": 5.0, "values": echo_trace(3.02, 18.4)},
        "spatial": {"kind": "surface", "range_m": 3.02, "extent_m": 2.1, "label": "far wall"},
    },
    [(12.0, "verifier-1", "recomputing peak SNR on held-out sweeps 121–240", "survived",
      {"reason": "reproduces at d=2.1 on the held-out half", "recomputed": {"d": 2.1, "p": 0.002}}),
     (18.0, "verifier-2", "checking the peak is not a transducer ring-down harmonic", "survived",
      {"reason": "peak survives ring-down subtraction, shifts <2 cm"})],
)

claim_block(
    16.0, "clm-0002", "agent-2", 1, "echo",
    "the far wall bounds the room — total depth recoverable from second-order echo",
    "second-order return search, 0–10 m unwrapped",
    "null control: empty-buffer sweep",
    {
        "statement": "Room depth 4.10 m along the instrument axis",
        "plain": "The room is 4.1 metres deep",
        "effect": {"value": 4.10, "unit": "m", "ci": [3.88, 4.31], "d": 1.7},
        "null_control": {"label": "empty-buffer sweep", "passed": True, "p": 0.44},
        "stat": {"name": "2nd-order SNR", "value": 9.6, "p": 0.004, "n": 240},
        "series": {"x_unit": "m", "y_unit": "dB", "x_max": 6.0, "values": echo_trace(4.10, 9.6, span=6.0)},
        "spatial": {"kind": "room", "depth_m": 4.10, "height_m": 2.6},
    },
    [(13.0, "verifier-1", "second-order return could be the 3 m wall aliased — testing", "survived",
      {"reason": "spacing is 1.08 m, not a multiple of 3.02 m"}),
     (20.0, "verifier-3", "re-deriving depth from time-of-flight independently", "survived",
      {"reason": "independent ToF derivation lands at 4.07 m", "recomputed": {"d": 1.6}})],
)

# first kill — an instrument artefact posing as a finding
claim_block(
    34.0, "clm-0003", "agent-3", 1, "ble",
    "three distinct radios are in range",
    "BLE passive scan, 30 s, dedup by MAC",
    "null control: scan with antenna terminated",
    {
        "statement": "3 distinct BLE devices within range",
        "plain": "Three radios are in the room",
        "effect": {"value": 3, "unit": "devices", "d": 0.0},
        "null_control": {"label": "antenna terminated", "passed": True, "p": 0.27},
        "stat": {"name": "unique MACs", "value": 3, "p": 0.02, "n": 30},
        "series": {"x_unit": "s", "y_unit": "dBm", "x_max": 80, "values": rssi_trace(-58)},
    },
    [(11.0, "verifier-2", "resolving MACs against the host adapter's own address", "killed",
      {"reason": "one MAC is the host adapter's randomised advertisement — 2 real, not 3"})],
)

# --- generation 2 -----------------------------------------------------------
board(50.0, 2, AGENTS_G2)
feed(50.2, "lab", "system", "generation 2 — agent-4 (ble), agent-5 (motion) spawned")
feed(50.6, "lab", "system", "clm-0003 killed; MAC-dedup now filters host adapter by default")

claim_block(
    53.0, "clm-0004", "agent-4", 2, "ble",
    "the strongest surviving radio is close — range from path loss",
    "RSSI over 80 s, path-loss model n=2.4 fitted to the two known ranges",
    "null control: RSSI of a device known to be outside the room",
    {
        "statement": "Unknown BLE device at 2.1 m, mean RSSI −61 dBm",
        "plain": "A radio is sitting about 2 metres away",
        "effect": {"value": 2.1, "unit": "m", "ci": [1.7, 2.6], "d": 1.9},
        "null_control": {"label": "corridor device, known 8 m", "passed": True, "p": 0.38},
        "stat": {"name": "RSSI σ", "value": 2.8, "p": 0.001, "n": 80},
        "series": {"x_unit": "s", "y_unit": "dBm", "x_max": 80, "values": rssi_trace(-61)},
        "spatial": {"kind": "device", "range_m": 2.1, "rssi": -61, "label": "unknown BLE"},
    },
    [(12.0, "verifier-1", "path-loss exponent is fitted, not measured — refitting with n=2.0 and 3.0", "survived",
      {"reason": "range stays inside the CI across n=2.0–3.0", "recomputed": {"d": 1.7}}),
     (19.0, "verifier-3", "checking RSSI drift is not the device moving", "survived",
      {"reason": "no monotonic drift; σ=2.8 dBm is consistent with a static emitter"})],
)

claim_block(
    68.0, "clm-0005", "agent-2", 2, "echo",
    "there is a nearer surface the first sweep folded into ring-down",
    "near-field sweep with ring-down subtraction, 0–2 m",
    "null control: subtraction applied to a covered-face sweep",
    {
        "statement": "Specular reflector at 1.35 m, lateral extent 2.1 m",
        "plain": "A wide, flat surface — a desk edge — is 1.35 metres away",
        "effect": {"value": 1.35, "unit": "m", "ci": [1.29, 1.41], "d": 3.1},
        "null_control": {"label": "covered face + subtraction", "passed": True, "p": 0.52},
        "stat": {"name": "peak SNR", "value": 22.7, "p": 0.0001, "n": 240},
        "series": {"x_unit": "m", "y_unit": "dB", "x_max": 3.0, "values": echo_trace(1.35, 22.7, span=3.0)},
        "spatial": {"kind": "surface", "range_m": 1.35, "extent_m": 2.1, "label": "desk edge"},
    },
    [(11.0, "verifier-2", "ring-down subtraction can manufacture peaks — testing on synthetic silence", "survived",
      {"reason": "no peak manufactured from synthetic silence (100 trials)"}),
     (17.0, "verifier-1", "recomputing on an independent 240-sweep capture", "survived",
      {"reason": "independent capture: 1.34 m, d=2.9", "recomputed": {"d": 2.9, "p": 0.0002}})],
)

# second kill — the null control does the killing
claim_block(
    84.0, "clm-0006", "agent-5", 2, "motion",
    "periodic energy at 1.8 m looks like a person shifting",
    "differencing consecutive envelopes, 90 s window",
    "null control: same pipeline on the empty-room capture",
    {
        "statement": "Motion events at 1.8 m, 0.4 Hz periodicity",
        "plain": "Something is moving 1.8 metres away",
        "effect": {"value": 0.4, "unit": "Hz", "ci": [0.31, 0.49], "d": 1.1},
        "null_control": {"label": "empty-room capture, same pipeline", "passed": False, "p": 0.9},
        "stat": {"name": "envelope Δ power", "value": 4.1, "p": 0.03, "n": 90},
        "series": {"x_unit": "s", "y_unit": "Δ", "x_max": 90, "values": motion_trace()},
    },
    [(10.0, "verifier-3", "running the null control the claim skipped", "killed",
      {"reason": "empty room produces the same 0.4 Hz peak — it is HVAC vibration"})],
)

# --- generation 3 -----------------------------------------------------------
board(100.0, 3, AGENTS_G3)
feed(100.2, "lab", "system", "generation 3 — agent-3 retired, agent-6 (breath) spawned")
feed(100.7, "lab", "system", "HVAC band 0.35–0.45 Hz now notched out of all motion pipelines")

claim_block(
    103.0, "clm-0007", "agent-5", 3, "motion",
    "with HVAC notched, residual motion should be sparse and non-periodic",
    "re-run differencing with 0.35–0.45 Hz notched, 90 s",
    "null control: notched pipeline on the empty-room capture",
    {
        "statement": "12 discrete motion events at 1.80 m over 90 s, non-periodic",
        "plain": "Someone moved 12 times, 1.8 metres away",
        "effect": {"value": 12, "unit": "events", "ci": [9, 15], "d": 2.0},
        "null_control": {"label": "notched pipeline, empty room", "passed": True, "p": 0.61},
        "stat": {"name": "event rate", "value": 8.0, "p": 0.0009, "n": 90},
        "series": {"x_unit": "s", "y_unit": "Δ", "x_max": 90, "values": motion_trace()},
        "spatial": {"kind": "motion", "range_m": 1.80, "strength": 0.7},
    },
    [(11.0, "verifier-3", "re-running my own kill of clm-0006 against this one", "survived",
      {"reason": "empty room gives 0 events under the notched pipeline"}),
     (18.0, "verifier-2", "checking the 12 events are not the BLE device's radio duty cycle", "survived",
      {"reason": "no temporal correlation with advertisement intervals (r=0.04)"})],
)

claim_block(
    120.0, "clm-0008", "agent-6", 3, "breath",
    "a stationary person at 1.8 m should show sub-centimetre periodic chest displacement",
    "phase-coherent integration at 1.2 m, 30 s, 0.1–0.5 Hz band",
    "null control: same integration on the empty-room capture",
    {
        "statement": "Periodic chest-wall displacement, 0.28 Hz at 1.20 m",
        "plain": "A person is breathing, 17 breaths per minute",
        "effect": {"value": 0.28, "unit": "Hz", "ci": [0.26, 0.30], "d": 3.6},
        "null_control": {"label": "empty room, phase-coherent", "passed": True, "p": 0.71},
        "stat": {"name": "band SNR", "value": 14.9, "p": 0.00002, "n": 120},
        "series": {"x_unit": "s", "y_unit": "mm", "x_max": 30, "values": breath_trace(0.28)},
        "spatial": {"kind": "breath", "range_m": 1.20, "rate_hz": 0.28,
                    "waveform": breath_trace(0.28, n=90, secs=22.0)},
    },
    [(12.0, "verifier-1", "0.28 Hz is close to the notched HVAC band edge — testing for leakage", "survived",
      {"reason": "notch is 0.35–0.45 Hz; 0.28 Hz peak persists with the notch removed"}),
     (19.0, "verifier-2", "confirming this is not the 0.4 Hz artefact at a subharmonic", "survived",
      {"reason": "0.28 Hz is not a subharmonic of 0.4 Hz; phase is incoherent with HVAC",
       "recomputed": {"d": 3.4, "p": 0.00004}})],
)

# final kill — right at the climax, a harmonic mistaken for a second person
claim_block(
    140.0, "clm-0009", "agent-6", 3, "breath",
    "second displacement peak at 3.4 m — a second occupant?",
    "phase-coherent integration at 3.4 m, 30 s",
    "null control: empty room at 3.4 m",
    {
        "statement": "Second periodic source, 0.56 Hz at 3.40 m",
        "plain": "A second person may be breathing near the far wall",
        "effect": {"value": 0.56, "unit": "Hz", "ci": [0.51, 0.61], "d": 1.4},
        "null_control": {"label": "empty room at 3.4 m", "passed": True, "p": 0.33},
        "stat": {"name": "band SNR", "value": 7.2, "p": 0.01, "n": 120},
        "series": {"x_unit": "s", "y_unit": "mm", "x_max": 30, "values": breath_trace(0.56)},
    },
    [(11.0, "verifier-1", "0.56 Hz is exactly 2× the 0.28 Hz fact — testing for harmonic leakage", "killed",
      {"reason": "phase-locked to clm-0008 at 2f — it is the chest-wall harmonic off the far wall"})],
)

feed(156.0, "lab", "system", "generation 3 converged — 6 facts standing, 3 claims killed")
board(157.0, 3, AGENTS_G3, status="done")

script.sort(key=lambda e: e["at"])
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "script.jsonl").write_text("".join(json.dumps(e) + "\n" for e in script))

kinds = {}
for e in script:
    kinds[e["kind"]] = kinds.get(e["kind"], 0) + 1
print(f"wrote {OUT/'script.jsonl'}")
print(f"  {len(script)} entries over {script[-1]['at']:.0f}s — {kinds}")

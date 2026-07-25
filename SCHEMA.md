# The lab file contract

`prism-viz` is a **read-only** surface over a directory on disk. Anything that can write
these files — `prism-lab`, `replay.py`, or a human with a text editor — can drive the board.
The viz never writes into `lab/`.

```
lab/
  board.json          session state: generation, agents, counters origin
  feed.jsonl          append-only activity log (one JSON object per line)
  claims/<id>.json    one file per filed claim
  verdicts/<id>.<verifier>.json   one file per attack on a claim
  captures/           raw instrument dumps (referenced by claims, not read by viz)
```

Writers **must write atomically** (write `foo.json.tmp`, then `os.replace`). The bridge
tolerates torn reads anyway (it retries for ~100 ms) so hand-editing is safe, but atomic
writes keep the feed clean.

**One writer per directory.** The board derives everything from file state, so two
processes writing one `lab/` produce an interleaved feed and nonsense counters.
`replay.py` enforces this with a `.replay.lock`; a real lab should do the same.

Deleting a claim or verdict file retracts it: the bridge tells connected boards to drop
it. Truncating or replacing `feed.jsonl` is read as "a new session started here", and
every client is re-seeded from a cold scan.

---

## `claims/<id>.json`

A claim is a hypothesis that has been measured and filed. It is *not* yet a fact.

```jsonc
{
  "id": "clm-0007",                    // required, matches filename stem
  "generation": 3,                     // which research generation produced it
  "agent": "agent-4",                  // who filed it
  "t": "2026-07-25T20:41:03.221Z",     // ISO-8601, when filed
  "instrument": "echo",                // echo | ble | motion | breath  (drives colour + room strip)

  "statement": "Periodic reflector at 3.02 m on the 40 kHz axis",   // technical
  "plain": "Something flat and hard sits 3 metres away",            // shown big on the card

  "effect": {                          // the headline number
    "value": 3.02, "unit": "m",
    "ci": [2.94, 3.10],                // 95% CI, optional
    "d": 2.4                           // Cohen's d, optional
  },

  "null_control": {                    // the credibility badge on every card
    "label": "silent room, 240 sweeps",
    "passed": true,                    // false => card shows a red NULL FAIL badge
    "p": 0.31
  },

  "stat": { "name": "peak SNR", "value": 18.4, "p": 0.0007, "n": 240 },

  "series": {                          // raw data behind the claim -> oscilloscope sparkline
    "x_unit": "m", "y_unit": "dB",
    "values": [0.1, 0.3, ...]          // 40-200 numbers; drawn as a trace, auto-scaled
  },

  "spatial": { ... }                   // optional; see below. Only drawn once VERIFIED.
}
```

### `spatial` — how a fact draws itself into the Room Strip

Only verified claims contribute. Each shape is one surviving fact, so the room map is
literally built out of things that survived attack.

```jsonc
// a wall / reflector at a distance, drawn as a vertical face in the side-view box
{ "kind": "surface", "range_m": 3.02, "extent_m": 2.1, "label": "far wall" }

// overall room extent — sets the box the other shapes live in
{ "kind": "room", "depth_m": 4.1, "height_m": 2.6 }

// a radio device, drawn as a dot at an estimated range with an RSSI ring
{ "kind": "device", "range_m": 2.1, "rssi": -61, "label": "unknown BLE" }

// a motion event, drawn as an expanding ripple at a range
{ "kind": "motion", "range_m": 1.8, "strength": 0.7 }

// a breathing waveform, drawn as an inset trace
{ "kind": "breath", "range_m": 1.2, "rate_hz": 0.28, "waveform": [ ... ] }
```

---

## `verdicts/<claim-id>.<verifier>.json`

One file per attack. A claim needs `MIN_VERIFIERS` (default 2) surviving verdicts and
**zero** kills to become a fact. One kill is fatal — that is the point.

```jsonc
{
  "claim_id": "clm-0007",
  "verifier": "verifier-2",
  "t": "2026-07-25T20:41:31.004Z",
  "attack": "recomputed peak-SNR on held-out second half",
  "verdict": "survived",               // survived | killed
  "reason": "effect reproduces, d=2.1 on held-out half",
  "recomputed": { "d": 2.1, "p": 0.002 }   // optional
}
```

## `feed.jsonl`

Append-only. Every line is one activity event. The viz tails it; lines are never rewritten.

```jsonc
{"t":"2026-07-25T20:41:00.100Z","agent":"agent-4","kind":"hypothesis",
 "text":"periodic reflector near 3 m on the 40 kHz axis","claim_id":"clm-0007"}
```

`kind` is one of — it only affects the glyph and colour of the feed line:

| kind | meaning | shown as |
|---|---|---|
| `hypothesis` | an agent proposes something | `?` amber |
| `experiment` | measurement running | `~` cyan |
| `null` | null control running | `0` dim |
| `claim` | claim filed | `+` white |
| `attack` | verifier is attacking | `!` amber |
| `survived` | verdict: survived | `✓` green |
| `killed` | verdict: killed | `×` red |
| `system` | generation rollover, agent spawn/death | `·` dim |

## `board.json`

Session-level state. Rewritten in place whenever it changes.

```jsonc
{
  "session": "sess-01",
  "started": "2026-07-25T20:40:00.000Z",
  "generation": 3,
  "agents": [ {"id":"agent-1","role":"echo","alive":true}, ... ],
  "status": "running"                  // running | done
}
```

Counters in the header (filed / verified / killed) are **derived** by the bridge from the
claims and verdicts on disk — never written by hand, so they can never disagree with the board.

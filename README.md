# prism-viz — the live lab board

The screen the judges watch. A live dashboard of Prism's research lab: hypotheses
spawning, experiments running, claims getting attacked, facts surviving, the room map
drawing itself out of whatever survived.

It is a **read-only surface over a directory**. Anything that writes the file layout in
[`SCHEMA.md`](SCHEMA.md) drives it — `prism-lab`, the bundled replayer, or a person with
a text editor. The board never writes into `lab/`.

## Run the demo

```bash
./run-demo.sh                # bridge + board + the scripted session at 4x
```

Open <http://127.0.0.1:3900> and press **F11**. That is the whole demo: no hardware, no
API calls, no network.

```bash
./run-demo.sh --speed 1      # real time (2m 37s)
./run-demo.sh --loop         # restart forever — for soak testing or a booth
./run-demo.sh --no-replay    # watch lab/ for a real prism-lab session instead
```

The first run installs web dependencies and builds; after that it starts in a second.

`run-demo.sh` refuses to start if port 3900 or 8420 is already taken, and `replay.py`
takes a lock on the lab directory — two replays writing one `lab/` interleave their
sessions and the board looks broken in a way that is hard to diagnose under demo
pressure, so the second one refuses instead.

### Running the pieces yourself

```bash
python bridge/watch.py lab --port 8420          # file watcher -> websocket
cd web && npm run dev                           # the board (dev server, port 3900)
python replay.py fixtures/demo-session/ --speed 4
```

The board takes two query parameters:

- `?bridge=ws://host:port` — run it on another screen or machine
- `?scale=1.1` — scale all type up at the venue without a rebuild

Measured at 1080p with the full six-fact board: the default (`scale=1`) fills 742 px of
the 892 px available, so nothing scrolls. Up to about **`scale=1.1`** still fits on one
screen; past that (`1.2` needs 1035 px) the board starts scrolling and auto-follows the
newest fact, which is fine but no longer a single static screen.

## What is on screen

| Region | What it shows |
|---|---|
| **Header** | generation, agents alive, filed / verified / killed, elapsed lab time. Numbers flash phosphor as they tick. |
| **Board** (left 60%) | verified facts as cards: the claim in plain language, effect size and CI, null-control badge, an oscilloscope trace of the raw data, verifier count. |
| **Graveyard** (under the board) | the freshest killed claim, struck through, with the reason it died. The killing is the credibility moment, so it gets its own strip. |
| **Lab feed** (right, top) | every agent action, terse and timestamped: hypothesis → experiment → null control → claim filed → attack → verdict. |
| **Room** (right, bottom) | a side view built only out of facts that survived: room depth, reflectors, radios, motion ripples, a breathing waveform. Starts empty and dark, grows as facts land. |

A claim becomes a fact at **2 surviving verdicts with zero kills**. One kill is fatal.
That rule lives in `bridge/watch.py` (`MIN_VERIFIERS`) and nowhere else.

## Design notes

Deliberately built like an instrument rather than a dashboard: deep observatory blue,
one phosphor hue per instrument (green ultrasonic, cyan radio, amber motion, white-hot
breathing), hairline bezels, sharp corners, Martian Mono over IBM Plex Mono, both
self-hosted at build time so the demo needs no network.

The motion budget is spent almost entirely on one thing — the Board cards' raw-data
sparklines draw themselves in as oscilloscope traces when a fact lands, with a beam head
riding the leading edge and a cursor dropping onto the measured feature. Everything else
holds still on purpose.

## The fixture session

`fixtures/demo-session/` is a scripted 2m37s session: 101 events, 9 claims, 6 of which
survive and 3 of which are killed — an instrument artefact, a failed null control, and a
harmonic mistaken for a second person. The kills are spaced through the run rather than
bunched, because each one is a credibility beat.

Regenerate it (deterministic, seeded) with:

```bash
python tools/make_fixture.py
```

## Tests

```bash
python tools/test_latency.py lab     # needs the bridge running
```

Checks that a claim dropped into `claims/` by hand reaches a connected board in under a
second, that verdicts promote it to a fact, and that deleting the files retracts it again.
Measured: **53 ms, 54 ms, 52 ms**.

Other things that were checked by hand against a running board:

- the fixture session plays end to end — board fills to 6 facts, 3 kills tick through the
  graveyard, counters move, the room draws itself
- the full six-fact board fits 1080p without scrolling (742 px of 892 px available)
- killing the bridge mid-session shows **no link** in red and keeps the last known board
  on screen; restarting it reconnects and re-seeds with no page reload
- `replay.py --loop` restarting a session wipes the board rather than leaving stale
  counters — the bridge detects the truncated feed and re-snapshots every client
- **30-minute soak** at 6× (60 samples, ~70 session loops, ~7000 events): JS heap
  11.1–14.6 MB with a trend of −0.001 MB/min, first-half mean 12.27 MB vs last-half
  12.10 MB; DOM bounded at 804 nodes; feed capped at its 140-line ring buffer; socket
  still connected at the end. No growth, no scroll jank.

**Not verified:** legibility from 5 m was not checked physically — no display of the
right size was available. The type scale is sized for a projected 1080p image (the hero
claim is 26 px ≈ 40 mm on a 3 m-wide projection, about 0.47° at 5 m; the feed at 17 px is
near the 0.3° comfort threshold). If the room is bigger than expected, use `?scale=1.1`.

## Layout

```
bridge/watch.py     watches lab/, serves the websocket. Read-only, ~230 lines.
replay.py           streams a fixture session into lab/ in real time, atomically.
tools/              fixture generator + acceptance test
fixtures/           the scripted demo session
web/                Next.js single page — the board itself
lab/                the watched directory (git-ignored; replay owns it)
SCHEMA.md           the file contract every writer must follow
```

## Out of scope

Read-only by design: no controls that mutate the lab, no auth, no mobile layout.

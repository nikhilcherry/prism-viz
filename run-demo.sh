#!/usr/bin/env bash
# Brings up the whole board: bridge + web + the fixture replay.
#
#   ./run-demo.sh                 replay the demo session at 4x
#   ./run-demo.sh --speed 1       real time
#   ./run-demo.sh --loop          run forever (soak test)
#   ./run-demo.sh --no-replay     just bridge + web, watching lab/ for real work
#
# Open http://127.0.0.1:3900 and press F11.
set -euo pipefail
cd "$(dirname "$0")"

SPEED=4
REPLAY=1
LOOP=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --speed)      SPEED="$2"; shift 2 ;;
    --loop)       LOOP="--loop"; shift ;;
    --no-replay)  REPLAY=0; shift ;;
    *) echo "unknown option: $1" >&2; exit 1 ;;
  esac
done

PY=$(command -v python3)
PIDS=()
cleanup() {
  trap - INT TERM EXIT
  for p in "${PIDS[@]:-}"; do kill "$p" 2>/dev/null || true; done
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

if [[ ! -d web/node_modules ]]; then
  echo "[demo] installing web deps..."
  (cd web && npm install --no-audit --no-fund)
fi
if [[ ! -d web/.next ]]; then
  echo "[demo] building web (first run only)..."
  (cd web && npm run build)
fi

for port in 8420 3900; do
  if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
    exec 3>&-
    echo "port $port is already in use — stop the other instance first" >&2
    exit 1
  fi
done

echo "[demo] bridge  -> ws://127.0.0.1:8420"
"$PY" bridge/watch.py lab --port 8420 &
PIDS+=($!)
sleep 1

# next directly, not through npm: npm would stay between us and the server, and
# killing the wrapper leaves the real listener holding port 3900.
echo "[demo] board   -> http://127.0.0.1:3900"
web/node_modules/.bin/next start web -p 3900 >/dev/null 2>&1 &
PIDS+=($!)

# wait for the server to answer before starting the story
for _ in $(seq 1 40); do
  curl -sf -o /dev/null http://127.0.0.1:3900 && break || sleep 0.5
done

if [[ "$REPLAY" == "1" ]]; then
  echo "[demo] replay  -> fixtures/demo-session at ${SPEED}x"
  sleep 1
  "$PY" replay.py fixtures/demo-session/ --speed "$SPEED" $LOOP &
  PIDS+=($!)
fi

echo "[demo] ready — open http://127.0.0.1:3900 and press F11. ctrl-c to stop."
wait

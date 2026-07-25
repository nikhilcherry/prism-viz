"use client";

import { useEffect, useMemo, useRef, useState } from "react";

const FEED_CAP = 140; // rendered feed lines; bounded so a 30-min soak cannot grow the DOM
const GRAVE_CAP = 12;

/**
 * Connects to the bridge and mirrors the lab state.
 *
 * Reconnects with backoff, because a dropped socket mid-demo should heal itself
 * rather than need a page reload.
 */
export function useLab(url = "ws://127.0.0.1:8420") {
  const [claims, setClaims] = useState(() => new Map());
  const [feed, setFeed] = useState([]);
  const [board, setBoard] = useState({});
  const [link, setLink] = useState("connecting");
  const [minVerifiers, setMinVerifiers] = useState(2);

  // Lab clock: the replay compresses time, so the header must run on the lab's
  // own clock, not the wall clock. We estimate the rate from the event stream and
  // then advance smoothly between events.
  const clock = useRef({ labMs: null, wallMs: 0, rate: 1 });

  useEffect(() => {
    let ws, retry, closed = false, backoff = 400;

    const noteTime = (iso) => {
      const labMs = Date.parse(iso);
      if (!Number.isFinite(labMs)) return;
      const wallMs = performance.now();
      const c = clock.current;
      if (c.labMs !== null && wallMs > c.wallMs + 60) {
        const inst = (labMs - c.labMs) / (wallMs - c.wallMs);
        if (inst > 0.1 && inst < 200) c.rate = c.rate * 0.75 + inst * 0.25;
      }
      if (c.labMs === null || labMs > c.labMs) {
        c.labMs = labMs;
        c.wallMs = wallMs;
      }
    };

    const connect = () => {
      if (closed) return;
      ws = new WebSocket(url);

      ws.onopen = () => {
        setLink("up");
        backoff = 400;
      };

      ws.onmessage = (ev) => {
        const msg = JSON.parse(ev.data);

        if (msg.type === "snapshot") {
          clock.current = { labMs: null, wallMs: 0, rate: 1 };
          setClaims(new Map(msg.claims.map((c) => [c.id, c])));
          setFeed(msg.feed.slice(-FEED_CAP));
          setBoard(msg.board || {});
          if (msg.min_verifiers) setMinVerifiers(msg.min_verifiers);
          msg.feed.forEach((e) => noteTime(e.t));
          msg.claims.forEach((c) => noteTime(c.t));
          return;
        }

        if (msg.type === "claims") {
          msg.claims.forEach((c) => noteTime(c.t));
          setClaims((prev) => {
            const next = new Map(prev);
            for (const c of msg.claims) next.set(c.id, c);
            for (const id of msg.removed ?? []) next.delete(id); // retracted upstream
            return next;
          });
          return;
        }

        if (msg.type === "feed") {
          msg.events.forEach((e) => noteTime(e.t));
          setFeed((prev) => [...prev, ...msg.events].slice(-FEED_CAP));
          return;
        }

        if (msg.type === "board") setBoard(msg.board || {});
      };

      ws.onclose = () => {
        setLink("down");
        if (closed) return;
        retry = setTimeout(connect, backoff);
        backoff = Math.min(backoff * 1.7, 5000);
      };

      ws.onerror = () => ws.close();
    };

    connect();
    return () => {
      closed = true;
      clearTimeout(retry);
      ws?.close();
    };
  }, [url]);

  const derived = useMemo(() => {
    const all = [...claims.values()];
    const byTime = (a, b) => String(a.t).localeCompare(String(b.t));

    // Facts stay in the order they landed, so the board tells the session's story
    // left-to-right and cards never reshuffle under the judges' eyes.
    const facts = all.filter((c) => c.status === "verified").sort(byTime);
    const killed = all.filter((c) => c.status === "killed").sort(byTime);

    return {
      facts,
      killed: killed.slice(-GRAVE_CAP),
      counts: {
        filed: all.length,
        verified: facts.length,
        killed: killed.length,
        pending: all.filter((c) => c.status === "filed").length,
      },
    };
  }, [claims]);

  return { ...derived, feed, board, link, clock, minVerifiers };
}

/** Elapsed lab time, advancing smoothly at the observed replay rate. */
export function useLabClock(clock, board) {
  const [, tick] = useState(0);

  useEffect(() => {
    const id = setInterval(() => tick((n) => n + 1), 200);
    return () => clearInterval(id);
  }, []);

  const started = Date.parse(board?.started ?? "");
  const c = clock.current;
  if (!Number.isFinite(started) || c.labMs === null) return "00:00";

  const frozen = board?.status === "done";
  const ahead = frozen ? 0 : (performance.now() - c.wallMs) * c.rate;
  const secs = Math.max(0, (c.labMs + ahead - started) / 1000);

  const m = String(Math.floor(secs / 60)).padStart(2, "0");
  const s = String(Math.floor(secs % 60)).padStart(2, "0");
  return `${m}:${s}`;
}

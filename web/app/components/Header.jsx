"use client";

import { useEffect, useRef, useState } from "react";

/** Flashes phosphor for a moment whenever the number changes. */
function Counter({ label, value, tone }) {
  const prev = useRef(value);
  const [hot, setHot] = useState(false);

  useEffect(() => {
    if (prev.current !== value && prev.current !== undefined) {
      setHot(true);
      const id = setTimeout(() => setHot(false), 640);
      prev.current = value;
      return () => clearTimeout(id);
    }
    prev.current = value;
  }, [value]);

  return (
    <div className="counter">
      <div className="counter-label">{label}</div>
      <div className={`counter-value ${tone ?? ""} ${hot ? "ticked" : ""}`}>{value}</div>
    </div>
  );
}

export default function Header({ counts, board, elapsed, link }) {
  const agents = board?.agents ?? [];
  const alive = agents.filter((a) => a.alive !== false).length;

  return (
    <header className="header">
      <div className="brand">
        <div className="brand-name mono-display">PRISM</div>
        <div className="brand-sub">
          live lab board{board?.session ? ` · ${board.session}` : ""}
          {board?.status === "done" ? " · converged" : ""}
        </div>
      </div>

      <div className="counters">
        <Counter label="gen" value={board?.generation ?? 0} tone="is-live" />
        <Counter label="agents" value={alive} />
        <Counter label="filed" value={counts.filed} />
        <Counter label="verified" value={counts.verified} tone="is-verified" />
        <Counter label="killed" value={counts.killed} tone="is-killed" />
        <Counter label="elapsed" value={elapsed} />
      </div>

      <div className={`link-state ${link === "up" ? "up" : ""}`}>
        <span className="link-dot" />
        {link === "up" ? "lab linked" : link === "connecting" ? "linking" : "no link"}
      </div>
    </header>
  );
}

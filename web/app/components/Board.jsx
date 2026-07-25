"use client";

import { useEffect, useRef } from "react";
import FactCard from "./FactCard";

export default function Board({ facts, minVerifiers }) {
  const scroll = useRef(null);
  const count = useRef(0);

  // Facts append in the order they landed, so the board reads as a story and cards
  // never reshuffle. Once they overflow the screen, follow the newest one.
  useEffect(() => {
    if (facts.length > count.current && scroll.current) {
      scroll.current.scrollTo({ top: scroll.current.scrollHeight, behavior: "smooth" });
    }
    count.current = facts.length;
  }, [facts.length]);

  return (
    <section className="panel">
      <header className="panel-head">
        <span className="panel-label">Board — verified facts</span>
        <span className="panel-sub">
          {facts.length} standing · {minVerifiers} verifiers minimum · null control required
        </span>
      </header>

      <div className="panel-body">
        {facts.length === 0 ? (
          <div className="empty">
            <div className="empty-mark" />
            <div>no facts yet — instruments warming</div>
          </div>
        ) : (
          <div className="board-scroll" ref={scroll}>
            <div className="board-grid">
              {facts.map((f) => (
                <FactCard key={f.id} claim={f} />
              ))}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

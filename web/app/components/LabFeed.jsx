"use client";

import { useEffect, useRef } from "react";
import { GLYPH, clock } from "../lib/instruments";

export default function LabFeed({ feed }) {
  const scroll = useRef(null);
  const pinned = useRef(true);

  // Auto-scroll, but only while the viewer is already at the bottom — so if someone
  // scrolls back mid-demo to read a line, the feed does not yank them forward.
  useEffect(() => {
    const el = scroll.current;
    if (!el) return;
    const onScroll = () => {
      pinned.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
    };
    el.addEventListener("scroll", onScroll, { passive: true });
    return () => el.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    const el = scroll.current;
    if (!el || !pinned.current) return;
    // after paint, so a burst of lines that all land in one frame still ends at the bottom
    const id = requestAnimationFrame(() => {
      el.scrollTop = el.scrollHeight;
    });
    return () => cancelAnimationFrame(id);
  }, [feed.length]);

  return (
    <section className="panel">
      <header className="panel-head">
        <span className="panel-label">Lab feed</span>
        <span className="panel-sub">live</span>
      </header>

      <div className="panel-body">
        {feed.length === 0 ? (
          <div className="empty">
            <div className="empty-mark" />
            <div>awaiting first agent</div>
          </div>
        ) : (
          <div className="feed-scroll" ref={scroll}>
            {feed.map((e, i) => (
              <div className={`feed-line k-${e.kind}`} key={`${e.t}-${i}`}>
                <span className="feed-t">{clock(e.t)}</span>
                <span className="feed-glyph">{GLYPH[e.kind] ?? "·"}</span>
                <span className="feed-text">
                  <span className="feed-agent">{e.agent}</span> {e.text}
                  {e.claim_id && e.kind !== "survived" && e.kind !== "killed" && (
                    <span className="cid"> [{e.claim_id}]</span>
                  )}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}

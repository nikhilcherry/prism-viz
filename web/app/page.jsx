"use client";

import { useEffect, useState } from "react";
import Header from "./components/Header";
import Board from "./components/Board";
import Graveyard from "./components/Graveyard";
import LabFeed from "./components/LabFeed";
import RoomStrip from "./components/RoomStrip";
import { useLab, useLabClock } from "./lib/useLab";

const DEFAULT_BRIDGE = "ws://127.0.0.1:8420";

export default function Page() {
  const [url, setUrl] = useState(DEFAULT_BRIDGE);

  useEffect(() => {
    const q = new URLSearchParams(window.location.search);

    // ?bridge=ws://host:port — run the board on a second screen or another machine
    const bridge = q.get("bridge");
    if (bridge) setUrl(bridge);

    // ?scale=1.2 — scale all type at the venue if the room is bigger than expected
    const scale = parseFloat(q.get("scale"));
    if (Number.isFinite(scale) && scale >= 0.6 && scale <= 2.5) {
      document.documentElement.style.setProperty("--ui", String(scale));
    }
  }, []);

  const { facts, killed, counts, feed, board, link, clock, minVerifiers } = useLab(url);
  const elapsed = useLabClock(clock, board);

  return (
    <div className="shell">
      <Header counts={counts} board={board} elapsed={elapsed} link={link} />

      <div className="body-grid">
        <div className="col-left">
          <Board facts={facts} minVerifiers={minVerifiers} />
          <Graveyard killed={killed} />
        </div>

        <div className="col-right">
          <LabFeed feed={feed} />
          <RoomStrip facts={facts} />
        </div>
      </div>
    </div>
  );
}

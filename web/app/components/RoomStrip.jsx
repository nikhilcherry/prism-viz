"use client";

import { useMemo } from "react";

const W = 600;
const H = 300;
const L = 46;   // left margin — the instrument sits here, at range 0
const R = 26;
const TOP = 28;
const FLOOR = H - 46;
const BAND = FLOOR - TOP;

// Each class of fact gets its own vertical lane, so a radio at 2.1 m and a reflector
// at 1.35 m never draw over each other however the session goes.
const Y_DEVICE = FLOOR - BAND * 0.78;
const Y_BREATH = FLOOR - BAND * 0.60;   // clear of the tallest surface label
const Y_INSTR = FLOOR - BAND * 0.50;
const Y_MOTION = FLOOR - BAND * 0.16;

const IW = 170;  // breathing inset
const IH = 56;

export default function RoomStrip({ facts }) {
  const spatial = useMemo(
    () => facts.filter((f) => f.spatial?.kind).map((f) => ({ ...f.spatial, id: f.id })),
    [facts]
  );

  const room = spatial.find((s) => s.kind === "room");
  const surfaces = spatial.filter((s) => s.kind === "surface");
  const devices = spatial.filter((s) => s.kind === "device");
  const motions = spatial.filter((s) => s.kind === "motion");
  const breath = spatial.find((s) => s.kind === "breath");

  const maxRange =
    Math.max(room?.depth_m ?? 0, ...spatial.map((s) => s.range_m ?? 0), 3.5) * 1.08;
  const x = (m) => L + (m / maxRange) * (W - L - R);

  // The summary lives in the panel header rather than floating over the drawing.
  const summary = [
    room && `${room.depth_m} m deep`,
    surfaces.length && `${surfaces.length} surface${surfaces.length === 1 ? "" : "s"}`,
    devices.length && `${devices.length} radio${devices.length === 1 ? "" : "s"}`,
    motions.length && "motion",
    breath && `${Math.round(breath.rate_hz * 60)} breaths/min`,
  ].filter(Boolean);

  if (spatial.length === 0) {
    return (
      <Panel sub="no spatial facts">
        <div className="empty">
          <div className="empty-mark" />
          <div>the room draws itself as facts survive</div>
        </div>
      </Panel>
    );
  }

  return (
    <Panel sub={summary.join(" · ")}>
      <div className="room-wrap">
        <svg className="room-svg" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMid meet">
          {/* range axis */}
          <line x1={L} x2={W - R} y1={FLOOR} y2={FLOOR} stroke="var(--bezel)" strokeWidth="1" />
          {Array.from({ length: Math.floor(maxRange) + 1 }, (_, m) => (
            <g key={m}>
              <line x1={x(m)} x2={x(m)} y1={FLOOR} y2={FLOOR + 6} stroke="var(--rule)" />
              <text x={x(m)} y={FLOOR + 22} fill="var(--dim)" fontSize="12" textAnchor="middle" fontFamily="var(--font-body)">
                {m}m
              </text>
            </g>
          ))}

          {/* the instrument, at range 0 */}
          <g>
            <rect x={L - 15} y={Y_INSTR - 16} width="13" height="32" fill="var(--bg-raised)" stroke="var(--mid)" />
            {[0, 1, 2].map((i) => (
              <line
                key={i}
                className="room-emit"
                x1={L - 1}
                x2={L + 14}
                y1={Y_INSTR - 8 + i * 8}
                y2={Y_INSTR - 8 + i * 8}
                stroke="var(--echo)"
                strokeWidth="1"
                style={{ animationDelay: `${i * 260}ms` }}
              />
            ))}
          </g>

          {/* room box — opens when the depth fact lands */}
          {room && (
            <g className="room-box">
              <line x1={L} x2={x(room.depth_m)} y1={TOP} y2={TOP} stroke="var(--echo)" strokeWidth="1" opacity="0.3" />
              <line x1={x(room.depth_m)} x2={x(room.depth_m)} y1={TOP} y2={FLOOR} stroke="var(--echo)" strokeWidth="1.5" opacity="0.5" />
              <text x={x(room.depth_m) - 8} y={FLOOR - 8} fill="var(--echo)" fontSize="12" textAnchor="end" fontFamily="var(--font-body)" opacity="0.8">
                depth {room.depth_m} m
              </text>
            </g>
          )}

          {/* reflectors — labels alternate height so neighbours never collide */}
          {surfaces.map((s, i) => {
            const h = Math.min((s.extent_m ?? 1) * 38, BAND - 22);
            const labelY = FLOOR - h - (i % 2 ? 22 : 8);
            return (
              <g className="room-surface" key={s.id}>
                <rect x={x(s.range_m) - 3} y={FLOOR - h} width="6" height={h} fill="var(--echo)" opacity="0.16" />
                <line x1={x(s.range_m)} x2={x(s.range_m)} y1={FLOOR - h} y2={FLOOR} stroke="var(--echo)" strokeWidth="2" />
                <text x={x(s.range_m)} y={labelY} fill="var(--echo)" fontSize="11.5" textAnchor="middle" fontFamily="var(--font-body)">
                  {s.label ?? "surface"}
                </text>
              </g>
            );
          })}

          {/* radios */}
          {devices.map((d) => (
            <g className="room-device" key={d.id}>
              <circle className="room-ring" cx={x(d.range_m)} cy={Y_DEVICE} r="16" fill="none" stroke="var(--ble)" strokeWidth="1" />
              <circle cx={x(d.range_m)} cy={Y_DEVICE} r="4.5" fill="var(--ble)" />
              <text x={x(d.range_m)} y={Y_DEVICE - 22} fill="var(--ble)" fontSize="11.5" textAnchor="middle" fontFamily="var(--font-body)">
                {d.label ?? "device"} {d.rssi} dBm
              </text>
            </g>
          ))}

          {/* motion — ripples in the lowest lane, label under them */}
          {motions.map((m) => (
            <g key={m.id}>
              {[0, 1, 2].map((i) => (
                <circle
                  key={i}
                  className="room-ripple"
                  cx={x(m.range_m)}
                  cy={Y_MOTION}
                  r="8"
                  fill="none"
                  stroke="var(--motion)"
                  strokeWidth="1.5"
                  style={{ animationDelay: `${i * 900}ms` }}
                />
              ))}
              <text x={x(m.range_m)} y={FLOOR - 22} fill="var(--motion)" fontSize="11.5" textAnchor="middle" fontFamily="var(--font-body)">
                motion
              </text>
            </g>
          ))}

          {breath && <Breath breath={breath} cx={x(breath.range_m)} />}
        </svg>
      </div>
    </Panel>
  );
}

function Panel({ sub, children }) {
  return (
    <section className="panel">
      <header className="panel-head">
        <span className="panel-label">Room</span>
        <span className="panel-sub">{sub}</span>
      </header>
      <div className="panel-body">{children}</div>
    </section>
  );
}

/**
 * The breathing fact: a dot at the person's range, tethered to a waveform inset
 * pinned in the top-right corner — where nothing else in the drawing can reach it.
 */
function Breath({ breath, cx }) {
  const wave = breath.waveform ?? [];
  const ix = W - R - IW;
  const iy = TOP + 2;

  const d = useMemo(() => {
    if (wave.length < 2) return "";
    let lo = Infinity;
    let hi = -Infinity;
    for (const v of wave) {
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    }
    const span = hi - lo || 1;
    // two copies end to end, so translating by one width scrolls seamlessly
    const pt = (v, i, off) =>
      `${(off + (i / (wave.length - 1)) * IW).toFixed(1)},${(IH - 8 - ((v - lo) / span) * (IH - 20)).toFixed(1)}`;
    return (
      wave.map((v, i) => `${i ? "L" : "M"}${pt(v, i, 0)}`).join("") +
      wave.map((v, i) => `L${pt(v, i, IW)}`).join("")
    );
  }, [wave]);

  return (
    <g className="room-breath">
      <line
        x1={cx}
        y1={Y_BREATH}
        x2={ix}
        y2={iy + IH}
        stroke="var(--breath)"
        strokeWidth="1"
        opacity="0.22"
        strokeDasharray="2 4"
      />
      <circle
        cx={cx}
        cy={Y_BREATH}
        r="5"
        fill="var(--breath)"
        className="room-breath-dot"
        style={{ animationDuration: `${(1 / (breath.rate_hz || 0.28)).toFixed(2)}s` }}
      />

      <rect x={ix} y={iy} width={IW} height={IH} fill="var(--bg)" stroke="var(--bezel)" />
      <clipPath id="breath-clip">
        <rect x={ix} y={iy} width={IW} height={IH} />
      </clipPath>
      <g clipPath="url(#breath-clip)">
        <g className="room-breath-scroll" style={{ "--scroll": `${IW}px` }}>
          <path
            d={d}
            transform={`translate(${ix} ${iy})`}
            fill="none"
            stroke="var(--breath)"
            strokeWidth="1.4"
            vectorEffect="non-scaling-stroke"
            style={{ filter: "drop-shadow(0 0 4px var(--breath))" }}
          />
        </g>
      </g>
      <text x={ix + 7} y={iy + 13} fill="var(--breath)" fontSize="10.5" fontFamily="var(--font-body)" opacity="0.7">
        respiration {breath.rate_hz} Hz · {breath.range_m} m
      </text>
    </g>
  );
}

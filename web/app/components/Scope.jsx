"use client";

import { useId, useMemo } from "react";

const W = 420;
const H = 118;
const PAD_Y = 12;

/**
 * The signature element: a fact's raw data, drawn as an oscilloscope trace that
 * sweeps itself in when the fact lands. This is where the motion budget is spent.
 *
 * A graticule sits behind it; a beam head rides the leading edge of the sweep and
 * fades; when the series x-axis is in the same unit as the measured effect, a
 * cursor drops onto the feature the claim is actually about.
 */
export default function Scope({ series, effect, accent, delay = 0 }) {
  const uid = useId().replace(/[^a-zA-Z0-9]/g, "");
  const values = series?.values;

  const geom = useMemo(() => {
    if (!Array.isArray(values) || values.length < 2) return null;

    let lo = Infinity;
    let hi = -Infinity;
    for (const v of values) {
      if (v < lo) lo = v;
      if (v > hi) hi = v;
    }
    const span = hi - lo || 1;
    const x = (i) => (i / (values.length - 1)) * W;
    const y = (v) => H - PAD_Y - ((v - lo) / span) * (H - PAD_Y * 2);

    const d = values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");

    // Cursor: only when the x-axis and the effect share a unit — otherwise the
    // marker would be a decoration rather than a measurement.
    let cursor = null;
    const xMax = series.x_max;
    if (effect && series.x_unit === effect.unit && xMax > 0) {
      const cx = (effect.value / xMax) * W;
      if (cx >= 0 && cx <= W) {
        cursor = { cx, label: `${effect.value}${effect.unit}` };
      }
    }

    return { d, cursor, zero: y(Math.max(lo, Math.min(hi, 0))), showZero: lo < 0 && hi > 0 };
  }, [values, series, effect]);

  if (!geom) return null;

  return (
    <svg
      className="scope"
      viewBox={`0 0 ${W} ${H}`}
      preserveAspectRatio="none"
      role="img"
      aria-label={`raw ${series.y_unit} against ${series.x_unit}`}
    >
      {/* graticule */}
      <g stroke="var(--rule-soft)" strokeWidth="1" vectorEffect="non-scaling-stroke">
        {[0, 1, 2, 3, 4].map((i) => (
          <line key={`h${i}`} x1="0" x2={W} y1={(H / 4) * i} y2={(H / 4) * i} />
        ))}
        {Array.from({ length: 9 }, (_, i) => (
          <line key={`v${i}`} y1="0" y2={H} x1={(W / 8) * i} x2={(W / 8) * i} />
        ))}
      </g>

      {geom.showZero && (
        <line
          x1="0"
          x2={W}
          y1={geom.zero}
          y2={geom.zero}
          stroke="var(--rule)"
          strokeDasharray="3 4"
          vectorEffect="non-scaling-stroke"
        />
      )}

      {geom.cursor && (
        <g className="scope-cursor" style={{ animationDelay: `${delay + 900}ms` }}>
          <line
            x1={geom.cursor.cx}
            x2={geom.cursor.cx}
            y1="0"
            y2={H}
            stroke={accent}
            strokeWidth="1"
            strokeDasharray="2 3"
            opacity="0.55"
            vectorEffect="non-scaling-stroke"
          />
          <text
            x={geom.cursor.cx + 6}
            y="13"
            fill={accent}
            fontSize="11"
            fontFamily="var(--font-body)"
            opacity="0.9"
          >
            {geom.cursor.label}
          </text>
        </g>
      )}

      <path
        id={`trace-${uid}`}
        className="scope-trace"
        d={geom.d}
        pathLength="1"
        fill="none"
        stroke={accent}
        strokeWidth="1.5"
        strokeLinejoin="round"
        strokeLinecap="round"
        vectorEffect="non-scaling-stroke"
        style={{ animationDelay: `${delay}ms`, filter: `drop-shadow(0 0 4px ${accent})` }}
      />

      {/* beam head — rides the leading edge of the sweep, then fades out */}
      <circle className="scope-beam" r="2.6" fill="var(--white)" style={{ animationDelay: `${delay}ms` }}>
        <animateMotion
          dur="900ms"
          begin={`${delay}ms`}
          fill="freeze"
          keyPoints="0;1"
          keyTimes="0;1"
          calcMode="linear"
        >
          <mpath href={`#trace-${uid}`} />
        </animateMotion>
      </circle>
    </svg>
  );
}

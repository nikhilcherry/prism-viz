"use client";

import Scope from "./Scope";
import { ACCENT } from "../lib/instruments";

const fmtP = (p) =>
  p == null ? null : p < 0.001 ? "p<.001" : `p=${String(p.toFixed(3)).replace(/^0/, "")}`;

export default function FactCard({ claim }) {
  const accent = ACCENT[claim.instrument] ?? "var(--echo)";
  const { effect, null_control: nul, stat, verdicts = [] } = claim;
  const survived = verdicts.filter((v) => v.verdict === "survived").length;

  return (
    <article className="card" style={{ "--accent": accent }}>
      <div className="card-top">
        <span className="card-id">{claim.id}</span>
        <span className="card-instrument">{claim.instrument}</span>
        <span className="card-agent">
          gen {claim.generation} · {claim.agent}
        </span>
      </div>

      <h2 className="card-claim">{claim.plain ?? claim.statement}</h2>

      <div className="card-figures">
        {effect && (
          <div>
            <div className="effect mono-display">
              {effect.value}
              <span className="effect-unit">{effect.unit}</span>
            </div>
            {Array.isArray(effect.ci) && (
              <div className="effect-ci">
                95% CI {effect.ci[0]}–{effect.ci[1]}
                {effect.d ? ` · d=${effect.d}` : ""}
              </div>
            )}
          </div>
        )}
        {nul && (
          <span
            className={`badge ${nul.passed ? "pass" : "fail"}`}
            title={nul.label}
          >
            {nul.passed ? "null ✓" : "null fail"}
            {nul.p != null && ` ${fmtP(nul.p)}`}
          </span>
        )}
      </div>

      <div className="card-scope">
        <Scope series={claim.series} effect={effect} accent={accent} />
      </div>

      <div className="card-foot">
        <span className="pips" title={`${survived} verifiers attacked and failed to kill it`}>
          {Array.from({ length: Math.max(survived, 2) }, (_, i) => (
            <i key={i} className={`pip${i < survived ? "" : " empty"}`} style={{ borderColor: accent, background: i < survived ? accent : "transparent" }} />
          ))}
        </span>
        <span className="card-verifiers">{survived} verifiers</span>
        {stat && (
          <span className="card-stat" title={`${stat.name} ${stat.value}, ${fmtP(stat.p)}, n=${stat.n}`}>
            {stat.name} {stat.value} · {fmtP(stat.p)}
          </span>
        )}
      </div>
    </article>
  );
}

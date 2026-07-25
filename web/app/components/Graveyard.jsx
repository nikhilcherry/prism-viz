"use client";

/**
 * Killed claims. The killing is the credibility moment, so it gets its own strip
 * rather than being hidden: each one shows the claim struck through, and why it died.
 */
export default function Graveyard({ killed }) {
  // The freshest kill gets the whole strip — it is the thing that just happened, and
  // three of them side by side truncate each other into noise. Older kills collapse
  // to a count; the full history is in the feed above.
  const newest = killed[killed.length - 1];
  const earlier = killed.length - 1;

  return (
    <div className="graveyard">
      <div className="graveyard-label">
        <span>×</span> killed
        <span style={{ color: "var(--dim)" }}>{killed.length}</span>
      </div>

      {!newest ? (
        <div className="graveyard-track" style={{ color: "var(--dim)", fontSize: "var(--t-micro)", letterSpacing: "0.24em", textTransform: "uppercase" }}>
          nothing killed yet
        </div>
      ) : (
        <div className="graveyard-track">
          <div className="grave" key={newest.id}>
            <span className="grave-id">{newest.id}</span>
            <span className="grave-claim">{newest.plain ?? newest.statement}</span>
            <span className="grave-why">
              — {(newest.verdicts ?? []).find((v) => v.verdict === "killed")?.reason ?? "killed on review"}
            </span>
          </div>
          {earlier > 0 && <span className="grave-earlier">+{earlier} earlier</span>}
        </div>
      )}
    </div>
  );
}

/** One phosphor hue per instrument, shared by the board, the feed and the room strip. */
export const ACCENT = {
  echo: "var(--echo)",
  ble: "var(--ble)",
  motion: "var(--motion)",
  breath: "var(--breath)",
};

/** Feed glyphs — a scope's channel marks, not icons. */
export const GLYPH = {
  hypothesis: "?",
  experiment: "~",
  null: "0",
  claim: "+",
  attack: "!",
  survived: "✓",
  killed: "×",
  system: "·",
};

/**
 * Feed timestamps render in UTC deliberately: every writer stamps ISO-8601, and a
 * fixed zone keeps the log reproducible and monotonic no matter what timezone the
 * demo laptop is set to. These are lab times, not the viewer's wall clock.
 */
export const clock = (iso) => {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "--:--:--" : d.toISOString().slice(11, 19);
};

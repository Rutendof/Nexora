/**
 * A miniature of the real dashboard, built from the same tokens.
 *
 * Static markup rather than a screenshot: it stays sharp at any size, weighs
 * nothing, and cannot drift out of date with the product's colour system.
 */

const ROWS = [
  { title: "Customer charged twice for order 1042", status: "open", priority: "urgent" },
  { title: "VPN access request for contractor", status: "in_progress", priority: "medium" },
  { title: "Checkout returns a 500 error", status: "open", priority: "high" },
  { title: "Printer on floor 2 is jammed", status: "resolved", priority: "low" },
];

const PRIORITY_FILL: Record<string, string> = {
  urgent: "#86b6ef",
  high: "#5598e7",
  medium: "#2a78d6",
  low: "#1c5cab",
};

const STATUS_DOT: Record<string, string> = {
  open: "#5598e7",
  in_progress: "#fab219",
  resolved: "#0ca30c",
};

const VOLUME = [12, 15, 11, 18, 22, 9, 6, 17, 24, 21, 28, 26, 34, 31];

function Spark() {
  const width = 260;
  const height = 56;
  const max = Math.max(...VOLUME);
  const min = Math.min(...VOLUME);
  const span = max - min || 1;

  const points = VOLUME.map((value, index) => {
    const x = (index / (VOLUME.length - 1)) * width;
    const y = height - ((value - min) / span) * (height - 8) - 4;

    return `${index === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`;
  }).join(" ");

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      className="h-14 w-full"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id="preview-spark" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#3987e5" stopOpacity="0.35" />
          <stop offset="100%" stopColor="#3987e5" stopOpacity="0" />
        </linearGradient>
      </defs>

      <path
        d={`${points} L${width} ${height} L0 ${height} Z`}
        fill="url(#preview-spark)"
      />

      <path
        d={points}
        fill="none"
        stroke="#5598e7"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}

export default function ProductPreview() {
  return (
    <div className="device overflow-hidden p-1.5" aria-hidden="true">
      <div
        className="flex items-center gap-1.5 px-3 py-2.5"
        style={{ color: "var(--ink-muted)" }}
      >
        <span className="h-2.5 w-2.5 rounded-full bg-white/10" />
        <span className="h-2.5 w-2.5 rounded-full bg-white/10" />
        <span className="h-2.5 w-2.5 rounded-full bg-white/10" />

        <span
          className="ml-3 rounded-md px-2 py-0.5 text-[0.65rem]"
          style={{ background: "var(--surface-overlay)" }}
        >
          nexora.app/dashboard
        </span>
      </div>

      <div
        className="rounded-xl p-4 sm:p-5"
        style={{ background: "var(--surface-base)" }}
      >
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            { label: "Total", value: "1,284" },
            { label: "Open", value: "142" },
            { label: "In progress", value: "68" },
            { label: "Median resolve", value: "4h" },
          ].map((tile) => (
            <div
              key={tile.label}
              className="rounded-lg p-3"
              style={{
                background: "var(--surface-raised)",
                boxShadow: "inset 0 0 0 1px var(--line-subtle)",
              }}
            >
              <p
                className="text-[0.65rem]"
                style={{ color: "var(--ink-muted)" }}
              >
                {tile.label}
              </p>

              <p className="mt-1 text-lg font-semibold tabular-nums">
                {tile.value}
              </p>
            </div>
          ))}
        </div>

        <div className="mt-3 grid gap-3 lg:grid-cols-[1.5fr_1fr]">
          <div
            className="rounded-lg p-3"
            style={{
              background: "var(--surface-raised)",
              boxShadow: "inset 0 0 0 1px var(--line-subtle)",
            }}
          >
            <div className="space-y-2.5">
              {ROWS.map((row) => (
                <div key={row.title} className="flex items-center gap-2.5">
                  <span
                    className="h-1.5 w-1.5 shrink-0 rounded-full"
                    style={{ background: STATUS_DOT[row.status] }}
                  />

                  <span className="min-w-0 flex-1 truncate text-[0.7rem]">
                    {row.title}
                  </span>

                  <span
                    className="h-1.5 w-6 shrink-0 rounded-full"
                    style={{ background: PRIORITY_FILL[row.priority] }}
                  />
                </div>
              ))}
            </div>
          </div>

          <div
            className="rounded-lg p-3"
            style={{
              background: "var(--surface-raised)",
              boxShadow: "inset 0 0 0 1px var(--line-subtle)",
            }}
          >
            <p
              className="text-[0.65rem]"
              style={{ color: "var(--ink-muted)" }}
            >
              Ticket volume
            </p>

            <Spark />

            <p
              className="mt-1 text-[0.65rem]"
              style={{ color: "var(--status-warning)" }}
            >
              Payments up 38% this week
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}

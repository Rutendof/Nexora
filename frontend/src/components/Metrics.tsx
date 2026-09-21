"use client";

import { ArrowDownIcon, ArrowUpIcon } from "@/components/Icons";

/**
 * Priority is an ordered scale, so its marks use one hue stepped
 * light-to-dark rather than four unrelated colours. These steps were
 * validated as an ordinal ramp against this surface: monotone lightness,
 * every adjacent gap >= 0.06, darkest step clearing 2:1 contrast.
 */
export const PRIORITY_FILL: Record<string, string> = {
  urgent: "#86b6ef",
  high: "#5598e7",
  medium: "#2a78d6",
  low: "#1c5cab",
};

export const PRIORITY_ORDER = ["urgent", "high", "medium", "low"] as const;

export const STATUS_TONE: Record<string, { dot: string; text: string }> = {
  open: { dot: "#5598e7", text: "#9cc3f2" },
  in_progress: { dot: "#fab219", text: "#f3ca70" },
  resolved: { dot: "#0ca30c", text: "#69c569" },
  closed: { dot: "#64708a", text: "#9aa5b8" },
  cancelled: { dot: "#3a4358", text: "#64708a" },
};

export function label(value: string): string {
  return value.replace(/_/g, " ");
}

export function StatusPill({ status }: { status: string }) {
  const tone = STATUS_TONE[status] ?? STATUS_TONE.closed;

  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium capitalize"
      style={{
        background: "var(--surface-overlay)",
        color: tone.text,
        boxShadow: "inset 0 0 0 1px var(--line-subtle)",
      }}
    >
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{ background: tone.dot }}
      />
      {label(status)}
    </span>
  );
}

export function PriorityTag({ priority }: { priority: string }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm capitalize">
      <span
        className="h-2 w-2 rounded-sm"
        style={{ background: PRIORITY_FILL[priority] ?? "#64708a" }}
      />
      {priority}
    </span>
  );
}

/** Tiny inline trend line. No axes: it conveys shape, the tile carries value. */
export function Sparkline({
  values,
  className,
}: {
  values: number[];
  className?: string;
}) {
  if (values.length < 2) {
    return null;
  }

  const width = 120;
  const height = 32;
  const max = Math.max(...values);
  const min = Math.min(...values);
  const span = max - min || 1;

  const points = values.map((value, index) => {
    const x = (index / (values.length - 1)) * width;
    const y = height - ((value - min) / span) * (height - 4) - 2;

    return [x, y] as const;
  });

  const line = points
    .map(([x, y], index) => `${index === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`)
    .join(" ");

  const area = `${line} L${width} ${height} L0 ${height} Z`;

  const gradientId = `spark-${values.length}-${Math.round(max)}`;

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      preserveAspectRatio="none"
      className={className ?? "h-8 w-full"}
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.28" />
          <stop offset="100%" stopColor="var(--accent)" stopOpacity="0" />
        </linearGradient>
      </defs>

      <path d={area} fill={`url(#${gradientId})`} />

      <path
        d={line}
        fill="none"
        stroke="var(--accent-strong)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}

export function StatCard({
  label: title,
  value,
  hint,
  trend,
  spark,
  accent,
}: {
  label: string;
  value: string | number;
  hint?: string;
  trend?: number | null;
  spark?: number[];
  accent?: string;
}) {
  const rising = typeof trend === "number" && trend > 0;
  const falling = typeof trend === "number" && trend < 0;

  return (
    <div className="panel panel-interactive p-5">
      <div className="flex items-start justify-between gap-3">
        <p
          className="text-[0.8rem] font-medium"
          style={{ color: "var(--ink-secondary)" }}
        >
          {title}
        </p>

        {typeof trend === "number" && trend !== 0 && (
          <span
            className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs font-medium tabular-nums"
            style={{
              background: "var(--surface-overlay)",
              color: rising ? "#69c569" : "#e58f8f",
            }}
          >
            {rising ? (
              <ArrowUpIcon className="h-3 w-3" />
            ) : falling ? (
              <ArrowDownIcon className="h-3 w-3" />
            ) : null}
            {Math.abs(trend)}%
          </span>
        )}
      </div>

      <p
        className="mt-2 text-3xl font-semibold tracking-tight tabular-nums"
        style={accent ? { color: accent } : undefined}
      >
        {value}
      </p>

      {hint && (
        <p className="mt-1 text-xs" style={{ color: "var(--ink-muted)" }}>
          {hint}
        </p>
      )}

      {spark && spark.length > 1 && (
        <div className="mt-3">
          <Sparkline values={spark} />
        </div>
      )}
    </div>
  );
}

export function PriorityDistribution({
  counts,
  total,
}: {
  counts: Record<string, number>;
  total: number;
}) {
  const segments = PRIORITY_ORDER.map((priority) => ({
    priority,
    count: counts[priority] ?? 0,
    share: total > 0 ? (counts[priority] ?? 0) / total : 0,
  }));

  const present = segments.filter((segment) => segment.count > 0);

  // The figure an operations lead actually acts on.
  const pressing = segments
    .filter((segment) => segment.priority === "urgent" || segment.priority === "high")
    .reduce((sum, segment) => sum + segment.count, 0);

  const pressingShare = total > 0 ? Math.round((pressing / total) * 100) : 0;

  return (
    <section className="panel p-6">
      <header className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-sm font-semibold">Priority mix</h2>

          <p className="mt-1 text-xs" style={{ color: "var(--ink-muted)" }}>
            {total} request{total === 1 ? "" : "s"} in view
          </p>
        </div>

        {total > 0 && (
          <div className="text-right">
            <p
              className="text-2xl font-semibold tabular-nums"
              style={{
                color:
                  pressingShare >= 50
                    ? "var(--status-warning)"
                    : "var(--ink-primary)",
              }}
            >
              {pressingShare}%
            </p>

            <p className="text-xs" style={{ color: "var(--ink-muted)" }}>
              urgent or high
            </p>
          </div>
        )}
      </header>

      {total === 0 ? (
        <p className="mt-6 text-sm" style={{ color: "var(--ink-muted)" }}>
          No requests yet.
        </p>
      ) : (
        <>
          {/* One stacked bar: composition first, exact numbers below. A 2px
              gap between segments keeps adjacent steps of the same hue
              readable without adding a second colour. */}
          <div className="mt-5 flex h-3 gap-0.5 overflow-hidden rounded-full">
            {present.map((segment) => (
              <span
                key={segment.priority}
                title={`${segment.priority}: ${segment.count}`}
                className="h-full first:rounded-l-full last:rounded-r-full"
                style={{
                  width: `${segment.share * 100}%`,
                  background: PRIORITY_FILL[segment.priority],
                }}
              />
            ))}
          </div>

          <dl className="mt-5 grid grid-cols-2 gap-x-4 gap-y-3">
            {segments.map((segment) => (
              <div
                key={segment.priority}
                className="flex items-baseline gap-2"
              >
                <span
                  className="h-2 w-2 shrink-0 translate-y-[-1px] rounded-sm"
                  style={{
                    background: PRIORITY_FILL[segment.priority],
                    opacity: segment.count === 0 ? 0.3 : 1,
                  }}
                />

                <dt
                  className="text-sm capitalize"
                  style={{
                    color:
                      segment.count === 0
                        ? "var(--ink-muted)"
                        : "var(--ink-secondary)",
                  }}
                >
                  {segment.priority}
                </dt>

                <dd className="ml-auto text-sm font-medium tabular-nums">
                  {segment.count}
                  <span
                    className="ml-1.5 text-xs font-normal"
                    style={{ color: "var(--ink-muted)" }}
                  >
                    {Math.round(segment.share * 100)}%
                  </span>
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </section>
  );
}

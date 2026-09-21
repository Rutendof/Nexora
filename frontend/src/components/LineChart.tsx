"use client";

import { useMemo, useRef, useState } from "react";

/**
 * Time-series line chart.
 *
 * Deliberate choices:
 * - One hue. Actual is a solid 2px line; the forecast continues it dashed and
 *   dimmed, so it reads as the same measure rather than a second series
 *   competing for attention.
 * - Recessive chrome: hairline gridlines, muted ticks, no chart border.
 * - Hover is a crosshair plus a tooltip, because a chart in a browser that
 *   cannot be interrogated is a picture of data rather than data.
 * - An offscreen table mirrors every value, so the series is reachable
 *   without seeing colour or shape.
 */

export type Point = {
  date: string;
  value: number;
  /** Marked when the detector flagged this day. */
  anomaly?: boolean;
};

const PADDING = { top: 12, right: 10, bottom: 26, left: 34 };
const VIEW_W = 720;
const VIEW_H = 260;

function niceCeiling(value: number): number {
  if (value <= 5) return 5;

  const magnitude = 10 ** Math.floor(Math.log10(value));
  const scaled = value / magnitude;
  const step = scaled <= 2 ? 2 : scaled <= 5 ? 5 : 10;

  return step * magnitude;
}

function shortDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
  });
}

export default function LineChart({
  actual,
  forecast = [],
  label = "Tickets",
  height = 260,
  chrome = true,
}: {
  actual: Point[];
  forecast?: Point[];
  label?: string;
  height?: number;
  /** Gridlines and axis ticks. Off gives the bare shape. */
  chrome?: boolean;
}) {
  const wrapper = useRef<HTMLDivElement>(null);
  const [hover, setHover] = useState<number | null>(null);

  const all = useMemo(() => [...actual, ...forecast], [actual, forecast]);

  const geometry = useMemo(() => {
    if (all.length === 0) {
      return null;
    }

    const max = niceCeiling(Math.max(1, ...all.map((point) => point.value)));

    const innerW = VIEW_W - PADDING.left - PADDING.right;
    const innerH = VIEW_H - PADDING.top - PADDING.bottom;

    const x = (index: number) =>
      PADDING.left +
      (all.length === 1 ? innerW / 2 : (index / (all.length - 1)) * innerW);

    const y = (value: number) =>
      PADDING.top + innerH - (value / max) * innerH;

    const line = (points: Point[], offset: number) =>
      points
        .map(
          (point, index) =>
            `${index === 0 ? "M" : "L"}${x(index + offset).toFixed(1)} ${y(
              point.value
            ).toFixed(1)}`
        )
        .join(" ");

    const actualPath = line(actual, 0);

    // The forecast starts at the last real point so the eye follows one line.
    const forecastPath =
      forecast.length > 0 && actual.length > 0
        ? line([actual[actual.length - 1], ...forecast], actual.length - 1)
        : "";

    const area =
      actual.length > 0
        ? `${actualPath} L${x(actual.length - 1).toFixed(1)} ${
            PADDING.top + innerH
          } L${x(0).toFixed(1)} ${PADDING.top + innerH} Z`
        : "";

    return { max, innerH, x, y, actualPath, forecastPath, area };
  }, [actual, forecast, all]);

  if (!geometry) {
    return (
      <p className="py-12 text-center text-sm" style={{ color: "var(--ink-muted)" }}>
        Not enough data yet.
      </p>
    );
  }

  const { max, innerH, x, y, actualPath, forecastPath, area } = geometry;

  const ticks = [0, 0.25, 0.5, 0.75, 1].map((fraction) => ({
    value: Math.round(max * fraction),
    y: PADDING.top + innerH - fraction * innerH,
  }));

  const hovered = hover === null ? null : all[hover];

  function onMove(event: React.MouseEvent<HTMLDivElement>) {
    const box = wrapper.current?.getBoundingClientRect();

    if (!box) return;

    const ratio = (event.clientX - box.left) / box.width;
    const viewX = ratio * VIEW_W;
    const innerW = VIEW_W - PADDING.left - PADDING.right;

    const index = Math.round(
      ((viewX - PADDING.left) / innerW) * (all.length - 1)
    );

    setHover(Math.max(0, Math.min(all.length - 1, index)));
  }

  return (
    <div
      ref={wrapper}
      className="relative"
      onMouseMove={onMove}
      onMouseLeave={() => setHover(null)}
    >
      <svg
        viewBox={`0 0 ${VIEW_W} ${VIEW_H}`}
        preserveAspectRatio="none"
        style={{ height, width: "100%" }}
        role="img"
        aria-label={`${label} over time`}
      >
        <defs>
          <linearGradient id="line-area" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.22" />
            <stop offset="100%" stopColor="var(--accent)" stopOpacity="0" />
          </linearGradient>
        </defs>

        {chrome && ticks.map((tick) => (
          <g key={tick.value}>
            <line
              x1={PADDING.left}
              x2={VIEW_W - PADDING.right}
              y1={tick.y}
              y2={tick.y}
              stroke="var(--line-subtle)"
              strokeWidth="1"
              vectorEffect="non-scaling-stroke"
            />

            <text
              x={PADDING.left - 8}
              y={tick.y + 3}
              textAnchor="end"
              fontSize="9"
              fill="var(--ink-muted)"
            >
              {tick.value}
            </text>
          </g>
        ))}

        <path d={area} fill="url(#line-area)" />

        <path
          d={actualPath}
          fill="none"
          stroke="var(--accent-strong)"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          vectorEffect="non-scaling-stroke"
        />

        {forecastPath && (
          <path
            d={forecastPath}
            fill="none"
            stroke="var(--accent-strong)"
            strokeWidth="2"
            strokeDasharray="5 4"
            strokeOpacity="0.45"
            strokeLinecap="round"
            vectorEffect="non-scaling-stroke"
          />
        )}

        {all.map((point, index) =>
          point.anomaly ? (
            <circle
              key={`anomaly-${point.date}`}
              cx={x(index)}
              cy={y(point.value)}
              r="4.5"
              fill="var(--status-warning)"
              stroke="var(--surface-raised)"
              strokeWidth="2"
            />
          ) : null
        )}

        {hover !== null && hovered && (
          <g>
            <line
              x1={x(hover)}
              x2={x(hover)}
              y1={PADDING.top}
              y2={PADDING.top + innerH}
              stroke="var(--line-strong)"
              strokeWidth="1"
              vectorEffect="non-scaling-stroke"
            />

            <circle
              cx={x(hover)}
              cy={y(hovered.value)}
              r="4"
              fill="var(--accent-strong)"
              stroke="var(--surface-raised)"
              strokeWidth="2"
            />
          </g>
        )}

        {chrome && [0, Math.floor(all.length / 2), all.length - 1]
          .filter((index, position, list) => list.indexOf(index) === position)
          .map((index) => (
            <text
              key={`tick-${index}`}
              x={x(index)}
              y={VIEW_H - 8}
              textAnchor={
                index === 0 ? "start" : index === all.length - 1 ? "end" : "middle"
              }
              fontSize="9"
              fill="var(--ink-muted)"
            >
              {shortDate(all[index].date)}
            </text>
          ))}
      </svg>

      {hover !== null && hovered && (
        <div
          className="pointer-events-none absolute top-2 rounded-lg px-2.5 py-1.5 text-xs"
          style={{
            left: `${(x(hover) / VIEW_W) * 100}%`,
            transform: "translateX(-50%)",
            background: "var(--surface-overlay)",
            boxShadow: "inset 0 0 0 1px var(--line)",
            whiteSpace: "nowrap",
          }}
        >
          <span className="font-medium tabular-nums">{hovered.value}</span>
          <span className="ml-1.5" style={{ color: "var(--ink-muted)" }}>
            {shortDate(hovered.date)}
          </span>
          {hover >= actual.length && (
            <span className="ml-1.5" style={{ color: "var(--ink-muted)" }}>
              forecast
            </span>
          )}
        </div>
      )}

      {/* Same numbers, reachable without colour or shape. */}
      <table className="sr-only">
        <caption>{label} by day</caption>
        <tbody>
          {all.map((point, index) => (
            <tr key={point.date}>
              <th scope="row">{point.date}</th>
              <td>{point.value}</td>
              <td>{index >= actual.length ? "forecast" : "actual"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

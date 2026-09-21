"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import {
  ApiError,
  getAnomalies,
  getForecast,
  getResolution,
  getVolume,
  getWeekly,
  getWorkload,
  type AnomalyReport,
  type Forecast,
  type ResolutionReport,
  type VolumeTrend,
  type WeeklyReport,
  type WorkloadReport,
} from "@/lib/api";
import AppShell from "@/components/AppShell";
import LineChart, { type Point } from "@/components/LineChart";
import { AlertIcon, ArrowDownIcon, ArrowUpIcon } from "@/components/Icons";

const RANGES = [
  { days: 7, label: "7d" },
  { days: 30, label: "30d" },
  { days: 90, label: "90d" },
];

function duration(minutes: number | null): string {
  if (minutes === null) return "No data";

  if (minutes < 60) return `${Math.round(minutes)}m`;
  if (minutes < 60 * 48) return `${Math.round(minutes / 60)}h`;

  return `${Math.round(minutes / 1440)}d`;
}

function Panel({
  title,
  meta,
  children,
}: {
  title: string;
  meta?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="panel p-6">
      <header className="flex items-start justify-between gap-4">
        <h2 className="text-sm font-semibold">{title}</h2>
        {meta}
      </header>

      <div className="mt-5">{children}</div>
    </section>
  );
}

export default function AnalyticsPage() {
  const router = useRouter();

  const [days, setDays] = useState(30);
  const [volume, setVolume] = useState<VolumeTrend | null>(null);
  const [forecast, setForecast] = useState<Forecast | null>(null);
  const [anomalies, setAnomalies] = useState<AnomalyReport | null>(null);
  const [weekly, setWeekly] = useState<WeeklyReport | null>(null);
  const [resolution, setResolution] = useState<ResolutionReport | null>(null);
  const [workload, setWorkload] = useState<WorkloadReport | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const timer = setTimeout(() => {
      Promise.all([
        getVolume(days),
        getForecast(7),
        getAnomalies(),
        getWeekly(),
        getResolution(),
        getWorkload(),
      ])
        .then(([v, f, a, w, r, l]) => {
          setVolume(v);
          setForecast(f);
          setAnomalies(a);
          setWeekly(w);
          setResolution(r);
          setWorkload(l);
          setError("");
        })
        .catch((err) => {
          if (err instanceof ApiError && err.status === 401) {
            router.replace("/login");
            return;
          }

          if (err instanceof ApiError && err.status === 403) {
            setError("Analytics is available to managers and administrators.");
            return;
          }

          setError("Unable to reach the Nexora API.");
        });
    }, 0);

    return () => clearTimeout(timer);
  }, [days, router]);

  // Days the detector flagged get a marker on the line.
  const flagged = new Set(
    anomalies?.anomalies
      .filter((item) => item.label === "Overall ticket volume")
      .map(() => anomalies.date) ?? []
  );

  const actual: Point[] =
    volume?.points.map((point) => ({
      date: point.date,
      value: point.count,
      anomaly: flagged.has(point.date),
    })) ?? [];

  const projected: Point[] =
    forecast?.points.map((point) => ({
      date: point.date,
      value: point.expected,
    })) ?? [];

  const headline = anomalies?.anomalies[0] ?? null;
  const trend = volume?.trend_percent ?? null;

  return (
    <AppShell
      title="Analytics"
      subtitle="Trends, performance and anomaly detection"
    >
      {error && (
        <div
          className="mb-6 flex items-center gap-3 rounded-xl px-4 py-3 text-sm"
          style={{
            background: "rgba(208, 59, 59, 0.10)",
            color: "#e58f8f",
            boxShadow: "inset 0 0 0 1px rgba(208, 59, 59, 0.25)",
          }}
        >
          <AlertIcon className="h-4 w-4 shrink-0" />
          {error}
        </div>
      )}

      {!error && (
        <div className="space-y-6">

          <section className="panel p-6">
            <header className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h2 className="text-sm font-semibold">Ticket volume</h2>

                {volume && (
                  <p className="mt-1 flex items-center gap-2 text-xs">
                    <span
                      className="text-2xl font-semibold tabular-nums"
                      style={{ color: "var(--ink-primary)" }}
                    >
                      {volume.total}
                    </span>

                    <span style={{ color: "var(--ink-muted)" }}>
                      over {volume.days} days
                    </span>

                    {trend !== null && trend !== 0 && (
                      <span
                        className="inline-flex items-center gap-0.5 rounded-md px-1.5 py-0.5 tabular-nums"
                        style={{
                          background: "var(--surface-overlay)",
                          color: trend > 0 ? "#69c569" : "#e58f8f",
                        }}
                      >
                        {trend > 0 ? (
                          <ArrowUpIcon className="h-3 w-3" />
                        ) : (
                          <ArrowDownIcon className="h-3 w-3" />
                        )}
                        {Math.abs(trend)}%
                      </span>
                    )}
                  </p>
                )}
              </div>

              <div className="flex gap-1">
                {RANGES.map((range) => (
                  <button
                    key={range.days}
                    onClick={() => setDays(range.days)}
                    aria-pressed={days === range.days}
                    className="min-h-8 rounded-lg px-2.5 text-xs font-medium transition-colors hover:bg-white/5"
                    style={{
                      background:
                        days === range.days ? "var(--accent-soft)" : "transparent",
                      color:
                        days === range.days
                          ? "var(--accent-strong)"
                          : "var(--ink-muted)",
                    }}
                  >
                    {range.label}
                  </button>
                ))}
              </div>
            </header>

            <div className="mt-4">
              <LineChart
                actual={actual}
                forecast={projected}
                label="Tickets created"
                height={280}
              />
            </div>

            <footer className="mt-3 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs">
              <span className="inline-flex items-center gap-1.5">
                <span
                  className="h-0.5 w-4 rounded-full"
                  style={{ background: "var(--accent-strong)" }}
                />
                <span style={{ color: "var(--ink-secondary)" }}>Actual</span>
              </span>

              {projected.length > 0 && (
                <span className="inline-flex items-center gap-1.5">
                  <span
                    className="h-0.5 w-4 rounded-full"
                    style={{
                      background:
                        "repeating-linear-gradient(90deg, var(--accent-strong) 0 4px, transparent 4px 7px)",
                      opacity: 0.6,
                    }}
                  />
                  <span style={{ color: "var(--ink-secondary)" }}>
                    Forecast ({forecast?.confidence} confidence)
                  </span>
                </span>
              )}

              {headline && (
                <span
                  className="ml-auto font-medium"
                  style={{ color: "var(--status-warning)" }}
                >
                  {headline.summary}
                </span>
              )}
            </footer>
          </section>

          <div className="grid gap-6 lg:grid-cols-2">

            <Panel
              title="This week"
              meta={
                weekly && (
                  <span
                    className="text-xs"
                    style={{ color: "var(--ink-muted)" }}
                  >
                    vs {weekly.comparison_weeks} prior weeks
                  </span>
                )
              }
            >
              {weekly && weekly.movements.length > 0 ? (
                <ul className="space-y-3">
                  {weekly.movements.slice(0, 6).map((movement) => (
                    <li
                      key={movement.label}
                      className="flex items-center justify-between gap-3 text-sm"
                    >
                      <span
                        className="min-w-0 truncate"
                        style={{ color: "var(--ink-secondary)" }}
                      >
                        {movement.label}
                      </span>

                      <span className="flex shrink-0 items-center gap-2">
                        <span className="tabular-nums">{movement.current}</span>

                        {movement.change_percent !== null && (
                          <span
                            className="inline-flex min-w-14 items-center justify-end gap-0.5 tabular-nums"
                            style={{
                              color: movement.significant
                                ? movement.change_percent > 0
                                  ? "var(--status-warning)"
                                  : "#69c569"
                                : "var(--ink-muted)",
                            }}
                          >
                            {movement.change_percent > 0 ? "+" : ""}
                            {movement.change_percent}%
                          </span>
                        )}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm" style={{ color: "var(--ink-muted)" }}>
                  Not enough history yet.
                </p>
              )}
            </Panel>

            <Panel
              title="Anomalies"
              meta={
                anomalies?.seasonality.detected && (
                  <span
                    className="text-xs"
                    style={{ color: "var(--ink-muted)" }}
                  >
                    seasonally adjusted
                  </span>
                )
              }
            >
              {anomalies && anomalies.anomalies.length > 0 ? (
                <ul className="space-y-3">
                  {anomalies.anomalies.map((item) => (
                    <li key={item.label} className="flex gap-3">
                      <span
                        className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full"
                        style={{ background: "var(--status-warning)" }}
                      />

                      <span className="min-w-0 text-sm">
                        <span className="block leading-snug">
                          {item.summary}
                        </span>

                        <span
                          className="mt-0.5 block text-xs tabular-nums"
                          style={{ color: "var(--ink-muted)" }}
                        >
                          z = {item.z_score} · p &lt; {Math.max(item.p_value, 0.000001)}
                        </span>
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm" style={{ color: "var(--ink-muted)" }}>
                  Nothing unusual today.
                  {anomalies?.seasonality.detected && (
                    <span className="mt-1 block text-xs">
                      {anomalies.seasonality.summary}
                    </span>
                  )}
                </p>
              )}
            </Panel>

            <Panel title="Resolution time">
              {resolution && resolution.overall.count > 0 ? (
                <>
                  <div className="grid grid-cols-3 gap-3">
                    {[
                      { term: "Median", value: resolution.overall.median_minutes },
                      { term: "Mean", value: resolution.overall.mean_minutes },
                      { term: "90th pct", value: resolution.overall.p90_minutes },
                    ].map((row) => (
                      <div key={row.term}>
                        <p
                          className="text-xs"
                          style={{ color: "var(--ink-muted)" }}
                        >
                          {row.term}
                        </p>
                        <p className="mt-1 text-xl font-semibold tabular-nums">
                          {duration(row.value)}
                        </p>
                      </div>
                    ))}
                  </div>

                  <p
                    className="mt-4 text-xs"
                    style={{ color: "var(--ink-muted)" }}
                  >
                    Across {resolution.overall.count} resolved request
                    {resolution.overall.count === 1 ? "" : "s"}. Median leads
                    because resolution times are right-skewed.
                  </p>
                </>
              ) : (
                <p className="text-sm" style={{ color: "var(--ink-muted)" }}>
                  Nothing resolved yet.
                </p>
              )}
            </Panel>

            <Panel
              title="Workload"
              meta={
                workload?.balance?.imbalanced && (
                  <span
                    className="text-xs"
                    style={{ color: "var(--status-warning)" }}
                  >
                    uneven
                  </span>
                )
              }
            >
              {workload && workload.agents.length > 0 ? (
                <ul className="space-y-2.5">
                  {workload.agents.slice(0, 6).map((agent) => {
                    const max = Math.max(
                      1,
                      ...workload.agents.map((row) => row.active_tickets)
                    );

                    return (
                      <li
                        key={`${agent.user_id}-${agent.name}`}
                        className="flex items-center gap-3 text-sm"
                      >
                        <span
                          className="w-28 shrink-0 truncate"
                          style={{ color: "var(--ink-secondary)" }}
                        >
                          {agent.name}
                        </span>

                        <span
                          className="h-1.5 flex-1 overflow-hidden rounded-full"
                          style={{ background: "var(--surface-overlay)" }}
                        >
                          <span
                            className="block h-full rounded-full"
                            style={{
                              width: `${(agent.active_tickets / max) * 100}%`,
                              background: "var(--accent-strong)",
                            }}
                          />
                        </span>

                        <span className="w-5 text-right tabular-nums">
                          {agent.active_tickets}
                        </span>
                      </li>
                    );
                  })}
                </ul>
              ) : (
                <p className="text-sm" style={{ color: "var(--ink-muted)" }}>
                  No agents yet.
                </p>
              )}
            </Panel>
          </div>
        </div>
      )}
    </AppShell>
  );
}

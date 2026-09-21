/**
 * Capabilities section.
 *
 * A bento grid rather than a uniform card grid: the two capabilities that
 * are hardest to explain in a sentence get room for a small diagram, and
 * the rest stay compact. Every visual is built from the same tokens and the
 * validated priority ramp, so nothing here invents a colour.
 */

import {
  AnalyticsIcon,
  BoltIcon,
  ClockIcon,
  RouteIcon,
  ShieldIcon,
  SparkIcon,
} from "@/components/Icons";

const PRIORITY_FILL: Record<string, string> = {
  urgent: "#86b6ef",
  high: "#5598e7",
  medium: "#2a78d6",
  low: "#1c5cab",
};

function CardHeading({
  icon: Icon,
  title,
}: {
  icon: typeof RouteIcon;
  title: string;
}) {
  return (
    <div className="flex items-center gap-2.5">
      <span
        className="grid h-8 w-8 shrink-0 place-items-center rounded-lg"
        style={{
          background: "var(--accent-soft)",
          color: "var(--accent-strong)",
        }}
      >
        <Icon className="h-4 w-4" />
      </span>

      <h3 className="text-sm font-semibold">{title}</h3>
    </div>
  );
}

function Body({ children }: { children: React.ReactNode }) {
  return (
    <p
      className="mt-3 text-sm leading-relaxed"
      style={{ color: "var(--ink-secondary)" }}
    >
      {children}
    </p>
  );
}

function Chip({
  label,
  value,
  tone,
}: {
  label: string;
  value: string;
  tone?: string;
}) {
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs"
      style={{
        background: "var(--surface-overlay)",
        boxShadow: "inset 0 0 0 1px var(--line-subtle)",
      }}
    >
      <span style={{ color: "var(--ink-muted)" }}>{label}</span>
      <span
        className="font-medium"
        style={{ color: tone ?? "var(--ink-primary)" }}
      >
        {value}
      </span>
    </span>
  );
}

/** The worked example from the routing engine, shown rather than described. */
function TriageDiagram() {
  return (
    <div className="mt-6">
      <div
        className="rounded-xl p-4"
        style={{
          background: "var(--surface-base)",
          boxShadow: "inset 0 0 0 1px var(--line-subtle)",
        }}
      >
        <p className="text-sm">
          <span style={{ color: "var(--ink-muted)" }}>“</span>
          Customer has been charged twice
          <span style={{ color: "var(--ink-muted)" }}>”</span>
        </p>

        <div
          className="my-3 flex items-center gap-2 text-[0.7rem]"
          style={{ color: "var(--ink-muted)" }}
        >
          <span className="h-px flex-1" style={{ background: "var(--line)" }} />
          matched rule · Duplicate charges
          <span className="h-px flex-1" style={{ background: "var(--line)" }} />
        </div>

        <div className="flex flex-wrap gap-2">
          <Chip label="Category" value="Payments" />
          <Chip label="Priority" value="High" tone={PRIORITY_FILL.high} />
          <Chip label="Department" value="Finance" />
        </div>
      </div>
    </div>
  );
}

function WorkloadDiagram() {
  const agents = [
    { name: "Agent A", load: 2, width: "28%" },
    { name: "Agent B", load: 7, width: "100%" },
    { name: "Agent C", load: 4, width: "57%" },
  ];

  return (
    <div className="mt-5 space-y-2.5">
      {agents.map((agent, index) => (
        <div key={agent.name} className="flex items-center gap-3">
          <span
            className="w-16 shrink-0 text-xs"
            style={{ color: "var(--ink-muted)" }}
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
                width: agent.width,
                background:
                  index === 0 ? "var(--accent-strong)" : "var(--surface-hover)",
              }}
            />
          </span>

          <span
            className="w-4 text-right text-xs tabular-nums"
            style={{
              color: index === 0 ? "var(--accent-strong)" : "var(--ink-muted)",
            }}
          >
            {agent.load}
          </span>
        </div>
      ))}

      <p className="pt-1 text-xs" style={{ color: "var(--ink-muted)" }}>
        Next ticket goes to Agent A.
      </p>
    </div>
  );
}

function VisibilityDiagram() {
  const roles = [
    { role: "User", sees: "Own requests" },
    { role: "Agent", sees: "Assigned + unassigned" },
    { role: "Manager", sees: "Everything" },
    { role: "Admin", sees: "Everything + users" },
  ];

  return (
    <dl className="mt-5 space-y-2 text-xs">
      {roles.map((row) => (
        <div
          key={row.role}
          className="flex items-center justify-between gap-3 rounded-lg px-2.5 py-2"
          style={{ background: "var(--surface-overlay)" }}
        >
          <dt className="font-medium">{row.role}</dt>
          <dd style={{ color: "var(--ink-muted)" }}>{row.sees}</dd>
        </div>
      ))}
    </dl>
  );
}

function StateDiagram() {
  const states = ["Open", "In progress", "Resolved", "Closed"];

  return (
    <div className="mt-5 flex flex-wrap items-center gap-1.5">
      {states.map((state, index) => (
        <span key={state} className="flex items-center gap-1.5">
          <span
            className="rounded-md px-2 py-1 text-[0.7rem]"
            style={{
              background: "var(--surface-overlay)",
              boxShadow: "inset 0 0 0 1px var(--line-subtle)",
            }}
          >
            {state}
          </span>

          {index < states.length - 1 && (
            <span
              className="text-[0.7rem]"
              style={{ color: "var(--ink-muted)" }}
            >
              →
            </span>
          )}
        </span>
      ))}
    </div>
  );
}

/** A baseline with one genuine spike, marked. */
function AnomalyDiagram() {
  const series = [11, 13, 10, 12, 9, 11, 14, 10, 12, 11, 13, 10, 12, 38];
  const width = 220;
  const height = 60;
  const max = Math.max(...series);

  const points = series.map((value, index) => {
    const x = (index / (series.length - 1)) * width;
    const y = height - (value / max) * (height - 10) - 5;

    return [x, y] as const;
  });

  const path = points
    .map(([x, y], index) => `${index === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`)
    .join(" ");

  const [lastX, lastY] = points[points.length - 1];

  return (
    <div className="mt-5">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        preserveAspectRatio="none"
        className="h-16 w-full"
        aria-hidden="true"
      >
        <path
          d={path}
          fill="none"
          stroke="var(--accent-strong)"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          vectorEffect="non-scaling-stroke"
        />

        <circle
          cx={lastX}
          cy={lastY}
          r="4"
          fill="var(--status-warning)"
          stroke="var(--surface-raised)"
          strokeWidth="2"
        />
      </svg>

      <p
        className="mt-1 text-xs"
        style={{ color: "var(--status-warning)" }}
      >
        Payments up 246% · z = 4.1 · p &lt; 0.01
      </p>
    </div>
  );
}

function AiDiagram() {
  const jobs = ["Classification", "Urgency", "Sentiment", "Summary", "Reply draft"];

  return (
    <div className="mt-5 flex flex-wrap gap-2">
      {jobs.map((job) => (
        <span
          key={job}
          className="rounded-lg px-2.5 py-1.5 text-xs"
          style={{
            background: "var(--surface-overlay)",
            boxShadow: "inset 0 0 0 1px var(--line-subtle)",
          }}
        >
          {job}
        </span>
      ))}
    </div>
  );
}

export default function Capabilities() {
  return (
    <section
      className="border-t px-5 py-16 sm:px-6 sm:py-24"
      style={{ borderColor: "var(--line-subtle)" }}
    >
      <div className="mx-auto max-w-6xl">

        <div className="max-w-2xl">
          <p
            className="text-xs font-semibold uppercase tracking-[0.2em]"
            style={{ color: "var(--accent-strong)" }}
          >
            Capabilities
          </p>

          <h2 className="mt-3 text-2xl font-semibold leading-tight tracking-tight sm:text-4xl">
            Everything an operations team argues about, settled in software.
          </h2>

          <p
            className="mt-4 text-base leading-relaxed"
            style={{ color: "var(--ink-secondary)" }}
          >
            Who owns this, how urgent is it, who has capacity, and is
            something unusual happening. Answered by the system, the same
            way every time.
          </p>
        </div>

        <div className="mt-12 grid gap-4 lg:grid-cols-6">

          <article className="panel panel-interactive spotlight lift p-6 lg:col-span-4">
            <CardHeading icon={RouteIcon} title="Rules-based triage" />

            <Body>
              Ordered keyword rules classify each request and route it before
              a human reads it. First match wins, every decision is written to
              the activity trail, and a dry-run endpoint shows what would
              happen before you save a rule.
            </Body>

            <TriageDiagram />
          </article>

          <article className="panel panel-interactive spotlight lift p-6 lg:col-span-2">
            <CardHeading icon={BoltIcon} title="Balanced assignment" />

            <Body>
              Work lands with whoever has the fewest active tickets in the
              target department.
            </Body>

            <WorkloadDiagram />
          </article>

          <article className="panel panel-interactive spotlight lift p-6 lg:col-span-2">
            <CardHeading icon={ShieldIcon} title="Role-based access" />

            <Body>
              Four roles with row-level visibility, enforced in the query
              rather than the interface.
            </Body>

            <VisibilityDiagram />
          </article>

          <article className="panel panel-interactive spotlight lift p-6 lg:col-span-2">
            <CardHeading icon={ClockIcon} title="A workflow that holds" />

            <Body>
              Legal transitions only. Illegal jumps are rejected, and
              lifecycle timestamps are derived, never client-supplied.
            </Body>

            <StateDiagram />
          </article>

          <article className="panel panel-interactive spotlight lift p-6 lg:col-span-2">
            <CardHeading icon={AnalyticsIcon} title="Anomaly detection" />

            <Body>
              Seasonally adjusted baselines with a robust z-score and a
              Poisson test, so a quiet Sunday is not an outage.
            </Body>

            <AnomalyDiagram />
          </article>

          <article className="panel panel-interactive spotlight lift p-6 lg:col-span-6">
            <div className="flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
              <div className="max-w-xl">
                <CardHeading icon={SparkIcon} title="AI where it actually helps" />

                <Body>
                  Classification, urgency, sentiment, summaries and reply
                  drafts. Everything is stored as a suggestion for a person to
                  accept. Summaries quote the ticket verbatim, and a
                  suggestion can never invent a category that does not exist.
                </Body>
              </div>

              <AiDiagram />
            </div>
          </article>
        </div>
      </div>
    </section>
  );
}

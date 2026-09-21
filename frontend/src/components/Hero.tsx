import Link from "next/link";

import {
  AnalyticsIcon,
  ArrowRightIcon,
  ShieldIcon,
  SparkIcon,
} from "@/components/Icons";
import { CountUp, Reveal, Spotlight } from "@/components/Motion";

/**
 * Hero.
 *
 * Quality here comes from typography, hierarchy and restraint rather than
 * motion: one entrance, then stillness. The right column carries a single
 * artefact — a real triaged request — built to look like a piece of the
 * product rather than an illustration of it.
 */

const PRIORITY_HIGH = "#5598e7";

const FIELDS = [
  { term: "Category", value: "Payments" },
  { term: "Priority", value: "High", tone: PRIORITY_HIGH },
  { term: "Department", value: "Finance" },
  { term: "Assignee", value: "Alex Agent" },
];

const ROLES = ["Admin", "Manager", "Agent", "User"];

const HISTORY = [8, 11, 9, 14, 12, 17, 15, 21, 19, 24, 22, 28];

function TicketArtefact() {
  return (
    <div className="relative">
      {/* A hairline that brightens toward the top-left, so the card reads as
          lit rather than outlined. */}
      <Spotlight
        className="lift rounded-[1.15rem] p-px"
        style={{
          background:
            "linear-gradient(150deg, rgba(57,135,229,0.45), var(--line-subtle) 40%, transparent 75%)",
        }}
      >
        <figure
          className="rounded-[1.1rem] p-6 sm:p-7"
          style={{
            background:
              "linear-gradient(180deg, var(--surface-raised), var(--surface-sunken))",
            boxShadow: "0 40px 70px -35px rgba(0,0,0,0.9)",
          }}
        >
          <figcaption className="flex items-center justify-between gap-3">
            <span
              className="font-mono text-[0.7rem]"
              style={{ color: "var(--ink-muted)" }}
            >
              REQ-1042
            </span>

            <span
              className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[0.68rem] font-medium"
              style={{
                background: "var(--surface-overlay)",
                color: "#9cc3f2",
                boxShadow: "inset 0 0 0 1px var(--line-subtle)",
              }}
            >
              <span
                className="h-1.5 w-1.5 rounded-full"
                style={{ background: "#5598e7" }}
              />
              Open
            </span>
          </figcaption>

          <blockquote className="mt-4 text-lg leading-snug sm:text-xl">
            Customer has been charged twice
          </blockquote>

          <p
            className="mt-2 text-sm leading-relaxed"
            style={{ color: "var(--ink-muted)" }}
          >
            The card was debited two times for one order.
          </p>

          <div
            className="my-6 h-px"
            style={{
              background:
                "linear-gradient(90deg, var(--line), transparent 85%)",
            }}
          />

          <dl className="grid grid-cols-2 gap-x-6 gap-y-4">
            {FIELDS.map((field) => (
              <div key={field.term}>
                <dt
                  className="text-[0.68rem] uppercase tracking-[0.14em]"
                  style={{ color: "var(--ink-muted)" }}
                >
                  {field.term}
                </dt>

                <dd
                  className="mt-1 text-sm font-medium"
                  style={{ color: field.tone ?? "var(--ink-primary)" }}
                >
                  {field.value}
                </dd>
              </div>
            ))}
          </dl>

          <p
            className="mt-7 border-t pt-4 text-xs leading-relaxed"
            style={{
              borderColor: "var(--line-subtle)",
              color: "var(--ink-muted)",
            }}
          >
            Set by rule{" "}
            <span style={{ color: "var(--ink-secondary)" }}>
              Duplicate charges
            </span>
            , then assigned to the lightest queue in Finance. No one opened it
            first.
          </p>
        </figure>
      </Spotlight>
    </div>
  );
}

function ProofCard({
  icon: Icon,
  value,
  suffix = "",
  label,
  note,
  children,
}: {
  icon: typeof ShieldIcon;
  value: number;
  suffix?: string;
  label: string;
  note: string;
  children: React.ReactNode;
}) {
  return (
    <Spotlight
      className="lift rounded-2xl p-6"
      style={{
        background:
          "linear-gradient(180deg, var(--surface-raised), var(--surface-sunken))",
        boxShadow: "inset 0 0 0 1px var(--line-subtle)",
      }}
    >
      <span
        className="grid h-9 w-9 place-items-center rounded-xl"
        style={{
          background: "var(--accent-soft)",
          color: "var(--accent-strong)",
        }}
      >
        <Icon className="h-[18px] w-[18px]" />
      </span>

      <p className="mt-5 flex items-baseline gap-2">
        <span className="text-3xl font-semibold tracking-tight">
          <CountUp value={value} suffix={suffix} />
        </span>

        <span className="text-sm" style={{ color: "var(--ink-secondary)" }}>
          {label}
        </span>
      </p>

      <p className="mt-1 text-xs" style={{ color: "var(--ink-muted)" }}>
        {note}
      </p>

      <div
        className="mt-5 border-t pt-4"
        style={{ borderColor: "var(--line-subtle)" }}
      >
        {children}
      </div>
    </Spotlight>
  );
}


export default function Hero() {
  return (
    <section className="relative px-5 pb-20 pt-16 sm:px-6 sm:pb-28 sm:pt-24">
      <div className="aurora" aria-hidden="true">
        <span />
        <span />
      </div>

      <div className="mx-auto grid max-w-6xl items-center gap-14 lg:grid-cols-[1.05fr_0.95fr] lg:gap-20">

        <div className="stagger">
          <p
            className="text-xs font-semibold uppercase tracking-[0.22em]"
            style={{ color: "var(--accent-strong)" }}
          >
            Operations automation
          </p>

          <h1 className="text-gradient mt-5 text-[2.6rem] font-semibold leading-[1.03] tracking-[-0.02em] sm:text-[3.5rem] lg:text-[4.25rem]">
            Intelligent workflows.
            <br />
            Smarter operations.
          </h1>

          <p
            className="mt-6 max-w-lg text-[1.05rem] leading-relaxed"
            style={{ color: "var(--ink-secondary)" }}
          >
            Every request is{" "}
            <span className="highlight">classified, routed and assigned</span>{" "}
            the moment it arrives, so your team resolves problems instead of
            sorting them.
          </p>

          <div className="mt-9 flex flex-col gap-3 sm:flex-row sm:items-center">
            <Link
              href="/register"
              className="group inline-flex min-h-12 items-center justify-center gap-2 rounded-xl px-7 text-sm font-semibold transition-transform hover:-translate-y-0.5"
              style={{
                background: "var(--accent)",
                color: "#04070d",
                boxShadow: "0 12px 30px -14px rgba(57,135,229,0.85)",
              }}
            >
              Get started
              <ArrowRightIcon className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
            </Link>

            <Link
              href="/dashboard"
              className="group inline-flex min-h-12 items-center justify-center gap-1.5 rounded-xl px-5 text-sm font-medium transition-colors hover:bg-white/5"
              style={{ color: "var(--ink-secondary)" }}
            >
              View the dashboard
              <ArrowRightIcon className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
            </Link>
          </div>
        </div>

        <div className="rise">
          <TicketArtefact />
        </div>
      </div>

      <Reveal className="mx-auto mt-24 grid max-w-6xl gap-4 sm:grid-cols-3">

        <ProofCard
          icon={ShieldIcon}
          value={4}
          label="roles, enforced in the query"
          note="Not hidden in the interface."
        >
          <span className="flex flex-wrap gap-1.5">
            {ROLES.map((role, index) => (
              <span
                key={role}
                className="rounded-md px-2 py-1 text-[0.68rem]"
                style={{
                  background:
                    index === 0
                      ? "rgba(57,135,229,0.14)"
                      : "var(--surface-overlay)",
                  color:
                    index === 0
                      ? "var(--accent-strong)"
                      : "var(--ink-secondary)",
                }}
              >
                {role}
              </span>
            ))}
          </span>
        </ProofCard>

        <ProofCard
          icon={SparkIcon}
          value={259}
          label="backend tests passing"
          note="RBAC, workflow, anomaly detection."
        >
          <span className="flex h-6 items-end gap-[3px]">
            {Array.from({ length: 26 }).map((_, index) => (
              <span
                key={index}
                className="w-full rounded-sm"
                style={{
                  height: "100%",
                  background: "var(--status-good)",
                  opacity: 0.25 + (index % 5) * 0.14,
                }}
              />
            ))}
          </span>
        </ProofCard>

        <ProofCard
          icon={AnalyticsIcon}
          value={90}
          suffix="d"
          label="of trend and anomaly history"
          note="Seasonally adjusted before flagging."
        >
          <svg
            viewBox="0 0 120 24"
            preserveAspectRatio="none"
            className="h-6 w-full"
            aria-hidden="true"
          >
            <path
              d={HISTORY.map((point, index) => {
                const x = (index / (HISTORY.length - 1)) * 120;
                const y = 24 - (point / 30) * 22;

                return `${index === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`;
              }).join(" ")}
              fill="none"
              stroke="var(--accent-strong)"
              strokeWidth="1.5"
              strokeLinecap="round"
              strokeLinejoin="round"
              vectorEffect="non-scaling-stroke"
            />
          </svg>
        </ProofCard>
      </Reveal>

    </section>
  );
}

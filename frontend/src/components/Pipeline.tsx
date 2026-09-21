import {
  BellIcon,
  BoltIcon,
  InboxIcon,
  RouteIcon,
  SparkIcon,
} from "@/components/Icons";
import { Reveal } from "@/components/Motion";

/**
 * The triage pipeline.
 *
 * Five separate cards described a sequence without showing one. This is a
 * rail: nodes sit on a connecting line that fades from accent to muted in
 * the direction of travel, and each step carries the artefact it actually
 * produces rather than a generic sentence. Horizontal on wide screens,
 * vertical on narrow ones, same rail either way.
 */

const PRIORITY_HIGH = "#5598e7";

const STEPS = [
  {
    icon: InboxIcon,
    label: "Request arrives",
    detail: "From anyone on the team, by form or API.",
    artefact: { kind: "quote" as const, value: "Charged twice" },
  },
  {
    icon: SparkIcon,
    label: "Classified",
    detail: "Keyword rules read the text and set category and priority.",
    artefact: { kind: "chips" as const, value: ["Payments", "High"] },
  },
  {
    icon: RouteIcon,
    label: "Routed",
    detail: "Sent to the department that owns this kind of work.",
    artefact: { kind: "chips" as const, value: ["Finance"] },
  },
  {
    icon: BoltIcon,
    label: "Assigned",
    detail: "Given to whoever has the fewest active tickets there.",
    artefact: { kind: "person" as const, value: "Alex Agent" },
  },
  {
    icon: BellIcon,
    label: "Notified",
    detail: "That agent is told immediately and starts work.",
    artefact: { kind: "badge" as const, value: "1 unread" },
  },
];

function Artefact({
  artefact,
}: {
  artefact: (typeof STEPS)[number]["artefact"];
}) {
  if (artefact.kind === "quote") {
    return (
      <span
        className="inline-block rounded-md px-2 py-1 text-[0.7rem] italic"
        style={{
          background: "var(--surface-overlay)",
          color: "var(--ink-secondary)",
        }}
      >
        “{artefact.value}”
      </span>
    );
  }

  if (artefact.kind === "chips") {
    return (
      <span className="flex flex-wrap gap-1.5">
        {artefact.value.map((chip) => (
          <span
            key={chip}
            className="rounded-md px-2 py-1 text-[0.7rem] font-medium"
            style={{
              background: "var(--surface-overlay)",
              color: chip === "High" ? PRIORITY_HIGH : "var(--ink-primary)",
            }}
          >
            {chip}
          </span>
        ))}
      </span>
    );
  }

  if (artefact.kind === "person") {
    return (
      <span className="inline-flex items-center gap-2">
        <span
          className="grid h-5 w-5 place-items-center rounded-full text-[0.6rem] font-semibold"
          style={{
            background: "var(--accent-soft)",
            color: "var(--accent-strong)",
          }}
        >
          AA
        </span>

        <span className="text-[0.7rem]" style={{ color: "var(--ink-primary)" }}>
          {artefact.value}
        </span>
      </span>
    );
  }

  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-md px-2 py-1 text-[0.7rem] font-medium"
      style={{
        background: "rgba(57, 135, 229, 0.12)",
        color: "var(--accent-strong)",
      }}
    >
      <span
        className="h-1.5 w-1.5 rounded-full"
        style={{ background: "var(--accent)" }}
      />
      {artefact.value}
    </span>
  );
}

export default function Pipeline() {
  return (
    <section
      className="border-t px-5 py-16 sm:px-6 sm:py-24"
      style={{ borderColor: "var(--line-subtle)" }}
    >
      <div className="mx-auto max-w-6xl">

        <Reveal className="max-w-2xl">
          <p
            className="text-xs font-semibold uppercase tracking-[0.2em]"
            style={{ color: "var(--accent-strong)" }}
          >
            How it works
          </p>

          <h2 className="mt-3 text-2xl font-semibold leading-tight tracking-tight sm:text-4xl">
            From inbox to owner, without a triage meeting.
          </h2>

          <p
            className="mt-4 text-base leading-relaxed"
            style={{ color: "var(--ink-secondary)" }}
          >
            One request, five steps, no one in the middle. Each step below
            shows what it actually produces.
          </p>
        </Reveal>

        <div className="relative mt-14">
          {/* The rail. Horizontal across the nodes on wide screens, vertical
              down their left edge on narrow ones. */}
          <span
            aria-hidden="true"
            className="absolute left-[1.25rem] top-0 h-full w-px lg:left-0 lg:top-[1.25rem] lg:h-px lg:w-full"
            style={{
              background:
                "linear-gradient(var(--rail-direction, 180deg), var(--accent) 0%, rgba(57,135,229,0.35) 45%, var(--line-subtle) 100%)",
            }}
          />

          <ol className="grid gap-8 lg:grid-cols-5 lg:gap-5">
            {STEPS.map((step, index) => {
              const Icon = step.icon;

              return (
                <Reveal key={step.label} delay={index * 90}>
                  <li className="group relative flex gap-4 lg:block">
                    <span
                      className="relative z-10 grid h-10 w-10 shrink-0 place-items-center rounded-full transition-colors"
                      style={{
                        background: "var(--surface-raised)",
                        boxShadow: "inset 0 0 0 1px var(--line)",
                        color: "var(--accent-strong)",
                      }}
                    >
                      <Icon className="h-[18px] w-[18px]" />
                    </span>

                    <div className="lg:mt-5">
                      <p
                        className="font-mono text-[0.68rem]"
                        style={{ color: "var(--ink-muted)" }}
                      >
                        {String(index + 1).padStart(2, "0")}
                      </p>

                      <h3 className="mt-1 text-sm font-semibold">
                        {step.label}
                      </h3>

                      <p
                        className="mt-1.5 text-xs leading-relaxed"
                        style={{ color: "var(--ink-secondary)" }}
                      >
                        {step.detail}
                      </p>

                      <div className="mt-3.5">
                        <Artefact artefact={step.artefact} />
                      </div>
                    </div>
                  </li>
                </Reveal>
              );
            })}
          </ol>
        </div>
      </div>
    </section>
  );
}

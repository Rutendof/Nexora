import Link from "next/link";

/**
 * Two-panel authentication layout.
 *
 * The left panel shows the product doing its job rather than listing
 * adjectives about it: one request arriving and coming out triaged. It is
 * decoration, so it disappears below lg rather than pushing the form down.
 */

const PRIORITY_HIGH = "#5598e7";

function TriageCard() {
  return (
    <div
      className="w-full max-w-sm rounded-2xl p-5"
      style={{
        background: "var(--surface-raised)",
        boxShadow: "inset 0 0 0 1px var(--line-subtle)",
      }}
    >
      <p className="text-sm leading-relaxed">
        <span style={{ color: "var(--ink-muted)" }}>“</span>
        Customer has been charged twice
        <span style={{ color: "var(--ink-muted)" }}>”</span>
      </p>

      <div
        className="my-4 flex items-center gap-2 text-[0.7rem]"
        style={{ color: "var(--ink-muted)" }}
      >
        <span className="h-px flex-1" style={{ background: "var(--line)" }} />
        triaged automatically
        <span className="h-px flex-1" style={{ background: "var(--line)" }} />
      </div>

      <div className="flex flex-wrap gap-2 text-xs">
        {[
          { label: "Payments", tone: undefined },
          { label: "High", tone: PRIORITY_HIGH },
          { label: "Finance", tone: undefined },
        ].map((chip) => (
          <span
            key={chip.label}
            className="rounded-lg px-2.5 py-1.5"
            style={{
              background: "var(--surface-overlay)",
              color: chip.tone ?? "var(--ink-primary)",
            }}
          >
            {chip.label}
          </span>
        ))}
      </div>
    </div>
  );
}

export default function AuthLayout({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer: React.ReactNode;
}) {
  return (
    <main className="app-backdrop grid min-h-screen lg:grid-cols-[1.1fr_1fr]">

      <section
        className="relative hidden flex-col justify-between overflow-hidden p-12 lg:flex"
        style={{ borderRight: "1px solid var(--line-subtle)" }}
      >
        <span
          className="glow left-[-6rem] top-[-8rem] h-96 w-96"
          style={{ background: "rgba(57, 135, 229, 0.16)" }}
        />

        <Link href="/" className="relative flex items-center gap-2.5">
          <span
            className="grid h-9 w-9 place-items-center rounded-xl text-base font-bold"
            style={{ background: "var(--accent)", color: "#04070d" }}
          >
            N
          </span>

          <span className="text-lg font-semibold tracking-tight">Nexora</span>
        </Link>

        <div className="relative max-w-md">
          <h2 className="text-gradient text-[2.25rem] font-semibold leading-[1.1] tracking-tight">
            Operations that
            <br />
            run themselves.
          </h2>

          <p
            className="mt-5 text-sm leading-relaxed"
            style={{ color: "var(--ink-secondary)" }}
          >
            Every request is read, classified and sent to the right team
            before anyone opens it.
          </p>

          <div className="mt-9">
            <TriageCard />
          </div>
        </div>

        <dl className="relative flex gap-10">
          {[
            { value: "4", term: "roles enforced" },
            { value: "0", term: "triage meetings" },
            { value: "24/7", term: "anomaly watch" },
          ].map((stat) => (
            <div key={stat.term}>
              <dt className="text-lg font-semibold tabular-nums">
                {stat.value}
              </dt>
              <dd className="text-xs" style={{ color: "var(--ink-muted)" }}>
                {stat.term}
              </dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="flex items-center justify-center px-5 py-12 sm:px-8">
        <div className="w-full max-w-sm">

          <Link
            href="/"
            className="mb-10 flex items-center gap-2.5 lg:hidden"
          >
            <span
              className="grid h-9 w-9 place-items-center rounded-xl text-base font-bold"
              style={{ background: "var(--accent)", color: "#04070d" }}
            >
              N
            </span>

            <span className="text-lg font-semibold tracking-tight">
              Nexora
            </span>
          </Link>

          <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>

          <p
            className="mt-2 text-sm"
            style={{ color: "var(--ink-secondary)" }}
          >
            {subtitle}
          </p>

          <div className="mt-8">{children}</div>

          <div
            className="mt-8 border-t pt-6 text-center text-sm"
            style={{
              borderColor: "var(--line-subtle)",
              color: "var(--ink-secondary)",
            }}
          >
            {footer}
          </div>
        </div>
      </section>
    </main>
  );
}

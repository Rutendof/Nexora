import Link from "next/link";

import Capabilities from "@/components/Capabilities";
import Hero from "@/components/Hero";
import Pipeline from "@/components/Pipeline";
import { Reveal } from "@/components/Motion";
import ProductPreview from "@/components/ProductPreview";
import { ArrowRightIcon } from "@/components/Icons";

export default function Home() {
  return (
    <main className="app-backdrop relative min-h-screen overflow-hidden">

      <header className="sticky top-0 z-30 border-b backdrop-blur-xl"
        style={{
          borderColor: "var(--line-subtle)",
          background: "rgba(5, 7, 13, 0.7)",
        }}
      >
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between px-5 py-3.5 sm:px-6">
          <span className="flex items-center gap-2.5">
            <span
              className="grid h-8 w-8 place-items-center rounded-lg text-sm font-bold"
              style={{ background: "var(--accent)", color: "#04070d" }}
            >
              N
            </span>

            <span className="font-semibold tracking-tight">Nexora</span>
          </span>

          <nav className="flex items-center gap-1 sm:gap-2">
            <Link
              href="/login"
              className="rounded-lg px-3 py-2 text-sm font-medium transition-colors hover:bg-white/5"
              style={{ color: "var(--ink-secondary)" }}
            >
              Sign in
            </Link>

            <Link
              href="/register"
              className="rounded-lg px-3.5 py-2 text-sm font-semibold transition-opacity hover:opacity-90"
              style={{ background: "var(--accent)", color: "#04070d" }}
            >
              Get started
            </Link>
          </nav>
        </div>
      </header>

      <Hero />

      <section className="px-5 pb-4 sm:px-6">
        <Reveal className="mx-auto max-w-5xl">
          <ProductPreview />
        </Reveal>
      </section>

      <Pipeline />

      <Reveal>
        <Capabilities />
      </Reveal>

      <section
        className="border-t px-5 py-16 sm:px-6 sm:py-24"
        style={{ borderColor: "var(--line-subtle)" }}
      >
        <div
          className="relative mx-auto max-w-5xl overflow-hidden rounded-3xl px-6 py-12 sm:px-12 sm:py-14"
          style={{
            background: "var(--surface-raised)",
            boxShadow: "inset 0 0 0 1px var(--line)",
          }}
        >
          {/* A single hairline of accent along the top edge, instead of a
              blurred blob competing with the text sitting on it. */}
          <span
            className="absolute inset-x-0 top-0 h-px"
            style={{
              background:
                "linear-gradient(90deg, transparent, var(--accent), transparent)",
            }}
          />

          <div className="flex flex-col gap-8 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-lg">
              <h2 className="text-3xl font-semibold leading-tight tracking-tight sm:text-4xl">
                Put your queue on autopilot.
              </h2>

              <p
                className="mt-4 text-base leading-relaxed"
                style={{ color: "var(--ink-secondary)" }}
              >
                Create an account, submit one request, and watch routing,
                assignment and notification happen without you.
              </p>
            </div>

            <div className="flex shrink-0 flex-col gap-3 sm:flex-row lg:items-center">
              <Link
                href="/register"
                className="group inline-flex min-h-12 items-center justify-center gap-2 rounded-xl px-7 text-sm font-semibold transition-opacity hover:opacity-90"
                style={{ background: "var(--accent)", color: "#04070d" }}
              >
                Get started
                <ArrowRightIcon className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
              </Link>

              <Link
                href="/login"
                className="inline-flex min-h-12 items-center justify-center rounded-xl px-6 text-sm font-medium transition-colors hover:bg-white/5"
                style={{
                  color: "var(--ink-secondary)",
                  boxShadow: "inset 0 0 0 1px var(--line)",
                }}
              >
                Sign in
              </Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t px-5 py-8 sm:px-6"
        style={{ borderColor: "var(--line-subtle)" }}
      >
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 text-xs sm:flex-row"
          style={{ color: "var(--ink-muted)" }}
        >
          <span>Nexora. AI-powered operations and workflow automation.</span>

          <span className="flex gap-4">
            <Link href="/login" className="hover:text-white">
              Sign in
            </Link>
            <Link href="/register" className="hover:text-white">
              Create account
            </Link>
          </span>
        </div>
      </footer>
    </main>
  );
}

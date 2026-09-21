"use client";

import { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";

import {
  ApiError,
  getCurrentUser,
  getStats,
  getTickets,
  type Page,
  type Ticket,
  type TicketStats,
} from "@/lib/api";
import AppShell from "@/components/AppShell";
import TicketDrawer from "@/components/TicketDrawer";
import {
  AlertIcon,
  InboxIcon,
  PlusIcon,
  SearchIcon,
} from "@/components/Icons";
import {
  PriorityDistribution,
  PriorityTag,
  StatCard,
  StatusPill,
  label,
} from "@/components/Metrics";

const STATUSES = ["open", "in_progress", "resolved", "closed", "cancelled"];
const PRIORITIES = ["low", "medium", "high", "urgent"];
const PAGE_SIZE = 8;

function formatDuration(seconds: number | null): string {
  if (seconds === null) {
    return "—";
  }

  const hours = Math.floor(seconds / 3600);

  if (hours < 1) {
    return `${Math.max(1, Math.round(seconds / 60))}m`;
  }

  if (hours < 48) {
    return `${hours}h`;
  }

  return `${Math.floor(hours / 24)}d`;
}

function relativeDate(value: string): string {
  const then = new Date(value).getTime();
  const days = Math.floor((Date.now() - then) / 86_400_000);

  if (days <= 0) return "Today";
  if (days === 1) return "Yesterday";
  if (days < 7) return `${days}d ago`;

  return new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
  });
}

function TableSkeleton() {
  return (
    <div className="space-y-px">
      {Array.from({ length: 5 }).map((_, index) => (
        <div key={index} className="flex items-center gap-4 px-5 py-4">
          <div className="skeleton h-4 flex-1" />
          <div className="skeleton h-6 w-24 rounded-full" />
          <div className="skeleton h-4 w-16" />
          <div className="skeleton h-4 w-14" />
        </div>
      ))}
    </div>
  );
}

export default function DashboardPage() {
  const router = useRouter();

  const [page, setPage] = useState<Page<Ticket> | null>(null);
  const [stats, setStats] = useState<TicketStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [role, setRole] = useState("");
  const [userId, setUserId] = useState<number | null>(null);
  const [view, setView] = useState<"all" | "mine" | "unassigned" | "overdue">(
    "all"
  );
  const [sort, setSort] = useState("created_at:desc");
  const [openTicket, setOpenTicket] = useState<number | null>(null);

  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [priority, setPriority] = useState("");
  const [pageNumber, setPageNumber] = useState(1);

  const load = useCallback(async () => {
    setLoading(true);

    const [sortBy, order] = sort.split(":") as [string, "asc" | "desc"];

    const scope: Record<string, string | number | undefined> = {};

    if (view === "mine" && userId !== null) {
      // Agents work from their queue; everyone else from what they raised.
      if (role === "agent" || role === "manager") {
        scope.assigned_to = userId;
      } else {
        scope.created_by = userId;
      }
    }

    if (view === "unassigned") {
      scope.unassigned = "true";
    }

    if (view === "overdue") {
      scope.due_before = new Date().toISOString();
    }

    try {
      setPage(
        await getTickets({
          search,
          status,
          priority,
          sort_by: sortBy,
          order,
          ...scope,
          page: pageNumber,
          page_size: PAGE_SIZE,
        })
      );
      setError("");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        router.replace("/login");
        return;
      }

      setError("Unable to reach the Nexora API.");
    } finally {
      setLoading(false);
    }
  }, [search, status, priority, sort, view, userId, role, pageNumber, router]);

  // Debounced so typing in the search box does not fire a request per keystroke.
  useEffect(() => {
    const timer = setTimeout(load, 250);

    return () => clearTimeout(timer);
  }, [load]);

  // Metrics cover the whole visible queue, so they ignore the filters.
  useEffect(() => {
    const timer = setTimeout(() => {
      getStats()
        .then(setStats)
        .catch(() => {
          // The ticket request surfaces connection and auth errors.
        });
    }, 0);

    return () => clearTimeout(timer);
  }, []);

  // The role decides which controls the drawer offers.
  useEffect(() => {
    const timer = setTimeout(() => {
      getCurrentUser()
        .then((user) => {
          setRole(user.role);
          setUserId(user.id);
        })
        .catch(() => {
          // Handled by the ticket request.
        });
    }, 0);

    return () => clearTimeout(timer);
  }, []);

  const refresh = useCallback(() => {
    load();
    getStats().then(setStats).catch(() => {});
  }, [load]);

  function onFilterChange(setter: (value: string) => void) {
    return (value: string) => {
      setter(value);
      setPageNumber(1);
    };
  }

  const tickets = page?.items ?? [];
  const filtered = Boolean(search || status || priority);
  const attention = (stats?.overdue ?? 0) + (stats?.unassigned ?? 0);

  return (
    <AppShell
      title="Operations dashboard"
      subtitle="Live view of the request queue"
      actions={
        <Link
          href="/tickets"
          className="hidden items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-opacity hover:opacity-90 sm:inline-flex"
          style={{ background: "var(--accent)", color: "#04070d" }}
        >
          <PlusIcon className="h-4 w-4" />
          New request
        </Link>
      }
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

      {stats && attention > 0 && (
        <div
          className="mb-6 flex flex-wrap items-center gap-x-6 gap-y-2 rounded-xl px-4 py-3 text-sm"
          style={{
            background: "rgba(250, 178, 25, 0.08)",
            boxShadow: "inset 0 0 0 1px rgba(250, 178, 25, 0.22)",
          }}
        >
          <span
            className="inline-flex items-center gap-2 font-medium"
            style={{ color: "var(--status-warning)" }}
          >
            <AlertIcon className="h-4 w-4" />
            Needs attention
          </span>

          {stats.overdue > 0 && (
            <span style={{ color: "var(--ink-secondary)" }}>
              <span className="font-semibold tabular-nums text-white">
                {stats.overdue}
              </span>{" "}
              overdue
            </span>
          )}

          {stats.unassigned > 0 && (
            <span style={{ color: "var(--ink-secondary)" }}>
              <span className="font-semibold tabular-nums text-white">
                {stats.unassigned}
              </span>{" "}
              unassigned
            </span>
          )}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats ? (
          <>
            <StatCard label="Total requests" value={stats.total} />
            <StatCard
              label="Open"
              value={stats.by_status.open ?? 0}
              hint="Awaiting first action"
            />
            <StatCard
              label="In progress"
              value={stats.by_status.in_progress ?? 0}
              hint="Being worked on"
            />
            <StatCard
              label="Median time to resolve"
              value={formatDuration(stats.median_resolution_seconds)}
              hint={`${stats.resolved_count} resolved`}
            />
          </>
        ) : (
          Array.from({ length: 4 }).map((_, index) => (
            <div key={index} className="panel p-5">
              <div className="skeleton h-3.5 w-24" />
              <div className="skeleton mt-3 h-8 w-16" />
            </div>
          ))
        )}
      </div>

      <div className="mt-6 grid gap-6 xl:grid-cols-[1.4fr_1fr]">

        <section className="panel overflow-hidden">
          <header
            className="grid gap-3 border-b px-4 py-4 sm:px-5 md:flex md:flex-wrap md:items-center"
            style={{ borderColor: "var(--line-subtle)" }}
          >
            <div className="flex flex-wrap items-center gap-1 md:mr-auto">
              {(
                [
                  { key: "all", label: "All" },
                  { key: "mine", label: "Mine" },
                  { key: "unassigned", label: "Unassigned" },
                  { key: "overdue", label: "Overdue" },
                ] as const
              ).map((option) => {
                const active = view === option.key;

                return (
                  <button
                    key={option.key}
                    onClick={() => {
                      setView(option.key);
                      setPageNumber(1);
                    }}
                    aria-pressed={active}
                    className="min-h-9 rounded-lg px-3 text-xs font-medium transition-colors hover:bg-white/5"
                    style={{
                      background: active
                        ? "var(--accent-soft)"
                        : "transparent",
                      color: active
                        ? "var(--accent-strong)"
                        : "var(--ink-secondary)",
                    }}
                  >
                    {option.label}
                  </button>
                );
              })}
            </div>

            <div className="relative">
              <SearchIcon
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2"
              />
              <input
                type="search"
                value={search}
                onChange={(event) =>
                  onFilterChange(setSearch)(event.target.value)
                }
                placeholder="Search requests"
                className="field min-h-11 w-full py-2 pl-9 pr-3 text-sm md:w-56"
                style={{ color: "var(--ink-primary)" }}
              />
            </div>

            <div className="grid grid-cols-2 gap-3 md:contents">
            <select
              value={status}
              onChange={(event) =>
                onFilterChange(setStatus)(event.target.value)
              }
              className="field min-h-11 px-3 py-2 text-sm capitalize"
            >
              <option value="">All statuses</option>
              {STATUSES.map((value) => (
                <option key={value} value={value}>
                  {label(value)}
                </option>
              ))}
            </select>

            <select
              value={priority}
              onChange={(event) =>
                onFilterChange(setPriority)(event.target.value)
              }
              className="field min-h-11 px-3 py-2 text-sm capitalize"
            >
              <option value="">All priorities</option>
              {PRIORITIES.map((value) => (
                <option key={value} value={value}>
                  {value}
                </option>
              ))}
            </select>

            <select
              value={sort}
              onChange={(event) => {
                setSort(event.target.value);
                setPageNumber(1);
              }}
              aria-label="Sort requests"
              className="field min-h-11 px-3 py-2 text-sm"
            >
              <option value="created_at:desc">Newest first</option>
              <option value="created_at:asc">Oldest first</option>
              <option value="updated_at:desc">Recently updated</option>
              <option value="priority:asc">Priority</option>
              <option value="due_date:asc">Due soonest</option>
            </select>
            </div>
          </header>

          {loading && !page ? (
            <TableSkeleton />
          ) : tickets.length === 0 ? (
            <div className="flex flex-col items-center gap-3 px-6 py-16 text-center">
              <span style={{ color: "var(--ink-muted)" }}>
                <InboxIcon className="h-8 w-8" />
              </span>

              <p className="text-sm font-medium">
                {filtered ? "No matching requests" : "No requests yet"}
              </p>

              <p className="text-sm" style={{ color: "var(--ink-muted)" }}>
                {filtered
                  ? "Try widening your filters."
                  : "New requests will appear here as they arrive."}
              </p>
            </div>
          ) : (
            <>
            <ul className="divide-y md:hidden" style={{ borderColor: "var(--line-subtle)" }}>
              {tickets.map((ticket) => (
                <li
                  key={ticket.id}
                  style={{ borderColor: "var(--line-subtle)" }}
                >
                  <button
                    onClick={() => setOpenTicket(ticket.id)}
                    className="w-full px-4 py-4 text-left transition-colors hover:bg-white/[0.025]"
                  >
                  <div className="flex items-start justify-between gap-3">
                    <p className="min-w-0 flex-1 text-sm font-medium">
                      {ticket.title}
                    </p>

                    <StatusPill status={ticket.status} />
                  </div>

                  <p
                    className="mt-1 line-clamp-2 text-xs"
                    style={{ color: "var(--ink-muted)" }}
                  >
                    {ticket.description}
                  </p>

                  <div
                    className="mt-3 flex items-center gap-3 text-xs"
                    style={{ color: "var(--ink-muted)" }}
                  >
                    <PriorityTag priority={ticket.priority} />
                    <span aria-hidden>·</span>
                    <span className="tabular-nums">
                      {relativeDate(ticket.created_at)}
                    </span>
                    <span aria-hidden>·</span>
                    <span className="tabular-nums">#{ticket.id}</span>
                  </div>
                  </button>
                </li>
              ))}
            </ul>

            <div className="hidden overflow-x-auto md:block">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr
                    className="border-b text-xs uppercase tracking-wider"
                    style={{
                      borderColor: "var(--line-subtle)",
                      color: "var(--ink-muted)",
                    }}
                  >
                    <th className="px-5 py-3 font-medium">Request</th>
                    <th className="px-5 py-3 font-medium">Status</th>
                    <th className="px-5 py-3 font-medium">Priority</th>
                    <th className="px-5 py-3 text-right font-medium">Created</th>
                  </tr>
                </thead>

                <tbody>
                  {tickets.map((ticket) => (
                    <tr
                      key={ticket.id}
                      onClick={() => setOpenTicket(ticket.id)}
                      className="cursor-pointer border-b transition-colors last:border-0 hover:bg-white/[0.025]"
                      style={{ borderColor: "var(--line-subtle)" }}
                    >
                      <td className="max-w-md px-5 py-4">
                        <p className="truncate font-medium">{ticket.title}</p>
                        <p
                          className="mt-0.5 truncate text-xs"
                          style={{ color: "var(--ink-muted)" }}
                        >
                          #{ticket.id} · {ticket.description}
                        </p>
                      </td>

                      <td className="px-5 py-4">
                        <StatusPill status={ticket.status} />
                      </td>

                      <td className="px-5 py-4">
                        <PriorityTag priority={ticket.priority} />
                      </td>

                      <td
                        className="whitespace-nowrap px-5 py-4 text-right text-xs tabular-nums"
                        style={{ color: "var(--ink-muted)" }}
                      >
                        {relativeDate(ticket.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            </>
          )}

          {page && page.total > 0 && (
            <footer
              className="flex flex-col gap-2 border-t px-4 py-3 text-xs sm:flex-row sm:items-center sm:justify-between sm:px-5"
              style={{
                borderColor: "var(--line-subtle)",
                color: "var(--ink-muted)",
              }}
            >
              <span className="tabular-nums">
                Page {page.page} of {page.pages} · {page.total} request
                {page.total === 1 ? "" : "s"}
              </span>

              <span className="flex gap-2">
                <button
                  onClick={() => setPageNumber((n) => n - 1)}
                  disabled={page.page <= 1}
                  className="min-h-9 flex-1 rounded-md px-3 py-1.5 transition-colors hover:bg-white/5 disabled:cursor-not-allowed disabled:opacity-40 sm:flex-none"
                  style={{ boxShadow: "inset 0 0 0 1px var(--line-subtle)" }}
                >
                  Previous
                </button>

                <button
                  onClick={() => setPageNumber((n) => n + 1)}
                  disabled={page.page >= page.pages}
                  className="min-h-9 flex-1 rounded-md px-3 py-1.5 transition-colors hover:bg-white/5 disabled:cursor-not-allowed disabled:opacity-40 sm:flex-none"
                  style={{ boxShadow: "inset 0 0 0 1px var(--line-subtle)" }}
                >
                  Next
                </button>
              </span>
            </footer>
          )}
        </section>

        <div className="space-y-6">
          {stats && (
            <PriorityDistribution
              counts={stats.by_priority}
              total={stats.total}
            />
          )}

          {stats && (
            <section className="panel p-6">
              <h2 className="mb-5 text-sm font-semibold">Queue health</h2>

              <dl className="space-y-4 text-sm">
                {[
                  {
                    term: "Overdue",
                    value: stats.overdue,
                    tone:
                      stats.overdue > 0 ? "var(--status-warning)" : undefined,
                  },
                  { term: "Unassigned", value: stats.unassigned },
                  { term: "Resolved", value: stats.by_status.resolved ?? 0 },
                  { term: "Closed", value: stats.by_status.closed ?? 0 },
                ].map((row) => (
                  <div
                    key={row.term}
                    className="flex items-center justify-between"
                  >
                    <dt style={{ color: "var(--ink-secondary)" }}>
                      {row.term}
                    </dt>
                    <dd
                      className="font-semibold tabular-nums"
                      style={row.tone ? { color: row.tone } : undefined}
                    >
                      {row.value}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          )}
        </div>
      </div>
      {openTicket !== null && (
        <TicketDrawer
          ticketId={openTicket}
          role={role}
          onClose={() => setOpenTicket(null)}
          onChanged={refresh}
        />
      )}
    </AppShell>
  );
}

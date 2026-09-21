"use client";

import { useCallback, useEffect, useState } from "react";

import {
  ApiError,
  addComment,
  assignTicket,
  getActivity,
  getAssignableUsers,
  getComments,
  getTicket,
  getTransitions,
  setTicketPriority,
  setTicketStatus,
  type Activity,
  type Comment,
  type Ticket,
  type User,
} from "@/lib/api";
import { AlertIcon, SparkIcon } from "@/components/Icons";
import { PRIORITY_FILL, StatusPill, label } from "@/components/Metrics";

const PRIORITIES = ["low", "medium", "high", "urgent"] as const;

function canManage(role: string): boolean {
  return role === "manager" || role === "admin";
}

function timestamp(value: string): string {
  return new Date(value).toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** Turns a raw activity row into a sentence a person can read. */
function describeActivity(entry: Activity, names: Map<number, string>): string {
  const actor =
    entry.actor_id === null
      ? "Nexora"
      : names.get(entry.actor_id) ?? `User ${entry.actor_id}`;

  const value = (raw: string | null) => {
    if (raw === null) return "nothing";

    const asNumber = Number(raw);

    if (!Number.isNaN(asNumber) && names.has(asNumber)) {
      return names.get(asNumber) as string;
    }

    return label(raw);
  };

  if (entry.field === "routed_by") {
    return `${actor} routed this using “${entry.new_value}”`;
  }

  if (entry.old_value === null) {
    return `${actor} set ${label(entry.field)} to ${value(entry.new_value)}`;
  }

  return `${actor} changed ${label(entry.field)} from ${value(
    entry.old_value
  )} to ${value(entry.new_value)}`;
}

function Section({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <section>
      <h3
        className="text-xs font-semibold uppercase tracking-[0.12em]"
        style={{ color: "var(--ink-muted)" }}
      >
        {title}
      </h3>

      <div className="mt-3">{children}</div>
    </section>
  );
}

export default function TicketDrawer({
  ticketId,
  role,
  onClose,
  onChanged,
}: {
  ticketId: number;
  role: string;
  onClose: () => void;
  onChanged: () => void;
}) {
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [comments, setComments] = useState<Comment[]>([]);
  const [activity, setActivity] = useState<Activity[]>([]);
  const [assignees, setAssignees] = useState<User[]>([]);
  const [transitions, setTransitions] = useState<string[]>([]);

  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const manage = canManage(role);

  const load = useCallback(async () => {
    try {
      const [fetched, fetchedComments, fetchedActivity, next] =
        await Promise.all([
          getTicket(ticketId),
          getComments(ticketId),
          getActivity(ticketId),
          getTransitions(ticketId),
        ]);

      setTicket(fetched);
      setComments(fetchedComments);
      setActivity(fetchedActivity);
      setTransitions(next);
      setError("");
    } catch (err) {
      setError(
        err instanceof ApiError && err.status !== 0
          ? err.message
          : "Unable to reach the Nexora API."
      );
    }
  }, [ticketId]);

  useEffect(() => {
    const timer = setTimeout(load, 0);

    return () => clearTimeout(timer);
  }, [load]);

  // Only managers and admins may assign, so only they fetch the list.
  useEffect(() => {
    if (!manage) {
      return;
    }

    const timer = setTimeout(() => {
      getAssignableUsers()
        .then(setAssignees)
        .catch(() => {
          // Assignment stays unavailable; everything else still works.
        });
    }, 0);

    return () => clearTimeout(timer);
  }, [manage]);

  // Escape closes, matching what a dialog is expected to do.
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        onClose();
      }
    }

    document.addEventListener("keydown", onKey);

    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  const names = new Map<number, string>(
    assignees.map((user) => [user.id, user.name])
  );

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");

    try {
      await action();
      await load();
      onChanged();
    } catch (err) {
      setError(
        err instanceof ApiError && err.status !== 0
          ? err.message
          : "Unable to reach the Nexora API."
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-40 flex justify-end">
      <button
        aria-label="Close"
        onClick={onClose}
        className="absolute inset-0 bg-black/60 backdrop-blur-[2px]"
      />

      <aside
        role="dialog"
        aria-modal="true"
        aria-label={ticket ? ticket.title : "Request"}
        className="relative flex h-full w-full max-w-xl flex-col overflow-y-auto"
        style={{
          background: "var(--surface-raised)",
          boxShadow: "inset 1px 0 0 0 var(--line)",
        }}
      >
        <header
          className="sticky top-0 z-10 flex items-start gap-3 border-b px-5 py-4 backdrop-blur-xl"
          style={{
            borderColor: "var(--line-subtle)",
            background: "rgba(14, 19, 29, 0.85)",
          }}
        >
          <div className="min-w-0 flex-1">
            <p className="text-xs" style={{ color: "var(--ink-muted)" }}>
              Request #{ticketId}
            </p>

            <h2 className="mt-0.5 text-base font-semibold leading-snug">
              {ticket?.title ?? "Loading…"}
            </h2>
          </div>

          <button
            onClick={onClose}
            className="rounded-lg px-2 py-1 text-lg leading-none transition-colors hover:bg-white/5"
            style={{ color: "var(--ink-muted)" }}
            aria-label="Close"
          >
            ×
          </button>
        </header>

        <div className="space-y-7 px-5 py-6">

          {error && (
            <p
              role="alert"
              className="flex items-start gap-2 rounded-lg px-3 py-2.5 text-sm"
              style={{
                background: "rgba(208, 59, 59, 0.10)",
                color: "#e58f8f",
                boxShadow: "inset 0 0 0 1px rgba(208, 59, 59, 0.25)",
              }}
            >
              <AlertIcon className="mt-0.5 h-4 w-4 shrink-0" />
              {error}
            </p>
          )}

          {ticket && (
            <>
              <p
                className="whitespace-pre-wrap text-sm leading-relaxed"
                style={{ color: "var(--ink-secondary)" }}
              >
                {ticket.description}
              </p>

              <Section title="Status">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusPill status={ticket.status} />

                  {transitions.length === 0 ? (
                    <span
                      className="text-xs"
                      style={{ color: "var(--ink-muted)" }}
                    >
                      {ticket.status === "closed" ||
                      ticket.status === "cancelled"
                        ? "This request is closed."
                        : "You cannot change this status."}
                    </span>
                  ) : (
                    transitions.map((next) => (
                      <button
                        key={next}
                        disabled={busy}
                        onClick={() =>
                          run(() => setTicketStatus(ticket.id, next))
                        }
                        className="min-h-9 rounded-lg px-3 text-xs font-medium capitalize transition-colors hover:bg-white/5 disabled:opacity-50"
                        style={{
                          boxShadow: "inset 0 0 0 1px var(--line)",
                        }}
                      >
                        Move to {label(next)}
                      </button>
                    ))
                  )}
                </div>
              </Section>

              <Section title="Priority">
                {manage ? (
                  <div className="flex flex-wrap gap-2">
                    {PRIORITIES.map((value) => {
                      const active = ticket.priority === value;

                      return (
                        <button
                          key={value}
                          disabled={busy}
                          onClick={() =>
                            run(() => setTicketPriority(ticket.id, value))
                          }
                          aria-pressed={active}
                          className="inline-flex min-h-9 items-center gap-2 rounded-lg px-3 text-xs font-medium capitalize transition-colors hover:bg-white/5 disabled:opacity-50"
                          style={{
                            background: active
                              ? "var(--surface-overlay)"
                              : undefined,
                            boxShadow: active
                              ? "inset 0 0 0 1px var(--accent)"
                              : "inset 0 0 0 1px var(--line)",
                          }}
                        >
                          <span
                            className="h-2 w-2 rounded-sm"
                            style={{ background: PRIORITY_FILL[value] }}
                          />
                          {value}
                        </button>
                      );
                    })}
                  </div>
                ) : (
                  <p className="text-sm capitalize">{ticket.priority}</p>
                )}
              </Section>

              <Section title="Assigned to">
                {manage ? (
                  <select
                    value={ticket.assigned_to ?? ""}
                    disabled={busy}
                    onChange={(event) =>
                      run(() =>
                        assignTicket(
                          ticket.id,
                          event.target.value
                            ? Number(event.target.value)
                            : null
                        )
                      )
                    }
                    className="field min-h-11 w-full px-3 py-2 text-sm"
                  >
                    <option value="">Unassigned</option>

                    {assignees.map((user) => (
                      <option key={user.id} value={user.id}>
                        {user.name} ({user.role})
                      </option>
                    ))}
                  </select>
                ) : (
                  <p className="text-sm">
                    {ticket.assigned_to === null
                      ? "Unassigned"
                      : names.get(ticket.assigned_to) ??
                        `User ${ticket.assigned_to}`}
                  </p>
                )}

                {manage && assignees.length === 0 && (
                  <p
                    className="mt-2 text-xs"
                    style={{ color: "var(--ink-muted)" }}
                  >
                    No agents or managers exist yet to assign to.
                  </p>
                )}
              </Section>

              <Section title="Details">
                <dl className="grid grid-cols-2 gap-3 text-sm">
                  {[
                    {
                      term: "Created",
                      value: timestamp(ticket.created_at),
                    },
                    {
                      term: "Updated",
                      value: timestamp(ticket.updated_at),
                    },
                    {
                      term: "Due",
                      value: ticket.due_date
                        ? timestamp(ticket.due_date)
                        : "Not set",
                    },
                    {
                      term: "Resolved",
                      value: ticket.resolved_at
                        ? timestamp(ticket.resolved_at)
                        : "Not yet",
                    },
                  ].map((row) => (
                    <div key={row.term}>
                      <dt
                        className="text-xs"
                        style={{ color: "var(--ink-muted)" }}
                      >
                        {row.term}
                      </dt>
                      <dd className="mt-0.5 tabular-nums">{row.value}</dd>
                    </div>
                  ))}
                </dl>
              </Section>

              <Section title={`Comments (${comments.length})`}>
                <div className="space-y-3">
                  {comments.length === 0 && (
                    <p
                      className="text-sm"
                      style={{ color: "var(--ink-muted)" }}
                    >
                      No comments yet.
                    </p>
                  )}

                  {comments.map((comment) => (
                    <div
                      key={comment.id}
                      className="rounded-lg px-3 py-2.5"
                      style={{ background: "var(--surface-overlay)" }}
                    >
                      <p className="text-sm leading-relaxed">{comment.body}</p>

                      <p
                        className="mt-1.5 text-xs"
                        style={{ color: "var(--ink-muted)" }}
                      >
                        {comment.author_id !== null &&
                          `${
                            names.get(comment.author_id) ??
                            `User ${comment.author_id}`
                          } · `}
                        {timestamp(comment.created_at)}
                      </p>
                    </div>
                  ))}

                  <form
                    onSubmit={(event) => {
                      event.preventDefault();

                      if (!draft.trim()) {
                        return;
                      }

                      run(async () => {
                        await addComment(ticket.id, draft.trim());
                        setDraft("");
                      });
                    }}
                    className="space-y-2"
                  >
                    <textarea
                      value={draft}
                      onChange={(event) => setDraft(event.target.value)}
                      rows={3}
                      placeholder="Add a comment"
                      className="field w-full resize-none px-3 py-2.5 text-sm"
                    />

                    <button
                      type="submit"
                      disabled={busy || !draft.trim()}
                      className="min-h-10 rounded-lg px-4 text-sm font-semibold transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-40"
                      style={{ background: "var(--accent)", color: "#04070d" }}
                    >
                      Comment
                    </button>
                  </form>
                </div>
              </Section>

              <Section title="History">
                <ol className="space-y-3">
                  {activity.length === 0 && (
                    <p
                      className="text-sm"
                      style={{ color: "var(--ink-muted)" }}
                    >
                      Nothing recorded yet.
                    </p>
                  )}

                  {activity
                    .slice()
                    .reverse()
                    .map((entry) => (
                      <li key={entry.id} className="flex gap-3 text-sm">
                        <span
                          className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full"
                          style={{
                            background:
                              entry.actor_id === null
                                ? "var(--accent)"
                                : "var(--surface-hover)",
                          }}
                        />

                        <span className="min-w-0">
                          <span className="block leading-snug">
                            {describeActivity(entry, names)}
                          </span>

                          <span
                            className="mt-0.5 block text-xs"
                            style={{ color: "var(--ink-muted)" }}
                          >
                            {timestamp(entry.created_at)}
                            {entry.actor_id === null && (
                              <span className="ml-1.5 inline-flex items-center gap-1">
                                <SparkIcon className="h-3 w-3" />
                                automated
                              </span>
                            )}
                          </span>
                        </span>
                      </li>
                    ))}
                </ol>
              </Section>
            </>
          )}
        </div>
      </aside>
    </div>
  );
}

"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import {
  ApiError,
  createTicket,
  getDepartments,
  type Department,
} from "@/lib/api";
import AppShell from "@/components/AppShell";
import { AlertIcon } from "@/components/Icons";

export default function TicketsPage() {
  const router = useRouter();

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [departmentId, setDepartmentId] = useState("");
  const [departments, setDepartments] = useState<Department[]>([]);

  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      getDepartments()
        .then(setDepartments)
        .catch(() => {
          // Departments are optional; the form works without them.
        });
    }, 0);

    return () => clearTimeout(timer);
  }, []);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();

    setLoading(true);
    setMessage("");
    setFailed(false);

    try {
      const ticket = await createTicket(
        title,
        description,
        departmentId ? Number(departmentId) : undefined
      );

      setTitle("");
      setDescription("");
      setDepartmentId("");
      setMessage(`Request #${ticket.id} created and routed.`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        router.replace("/login");
        return;
      }

      setFailed(true);
      setMessage(
        err instanceof ApiError ? err.message : "Unable to create request."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <AppShell
      title="New request"
      subtitle="Submit an operational request for triage"
    >
      <div className="grid gap-6 lg:grid-cols-[minmax(0,32rem)_1fr]">

        <form onSubmit={handleSubmit} className="panel p-6">
          <div className="space-y-5">

            <div>
              <label
                htmlFor="title"
                className="mb-2 block text-sm font-medium"
              >
                Title
              </label>

              <input
                id="title"
                type="text"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                placeholder="e.g. Customer charged twice for order 1042"
                required
                maxLength={255}
                className="field min-h-11 w-full px-3.5 py-2.5 text-sm"
              />
            </div>

            <div>
              <label
                htmlFor="description"
                className="mb-2 block text-sm font-medium"
              >
                Description
              </label>

              <textarea
                id="description"
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                placeholder="What happened, and what have you already tried?"
                required
                rows={7}
                className="field w-full resize-none px-3.5 py-2.5 text-sm"
              />
            </div>

            {departments.length > 0 && (
              <div>
                <label
                  htmlFor="department"
                  className="mb-2 block text-sm font-medium"
                >
                  Department{" "}
                  <span
                    className="font-normal"
                    style={{ color: "var(--ink-muted)" }}
                  >
                    (optional)
                  </span>
                </label>

                <select
                  id="department"
                  value={departmentId}
                  onChange={(event) => setDepartmentId(event.target.value)}
                  className="field min-h-11 w-full px-3.5 py-2.5 text-sm"
                >
                  <option value="">Route automatically</option>

                  {departments.map((department) => (
                    <option key={department.id} value={department.id}>
                      {department.name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {message && (
              <p
                className="flex items-center gap-2 rounded-lg px-3 py-2.5 text-sm"
                style={
                  failed
                    ? {
                        background: "rgba(208, 59, 59, 0.10)",
                        color: "#e58f8f",
                        boxShadow: "inset 0 0 0 1px rgba(208,59,59,0.25)",
                      }
                    : {
                        background: "rgba(12, 163, 12, 0.10)",
                        color: "#69c569",
                        boxShadow: "inset 0 0 0 1px rgba(12,163,12,0.25)",
                      }
                }
              >
                {failed && <AlertIcon className="h-4 w-4 shrink-0" />}
                {message}
              </p>
            )}

            <button
              type="submit"
              disabled={loading}
              className="min-h-11 w-full rounded-lg px-4 py-2.5 text-sm font-semibold transition-opacity hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
              style={{ background: "var(--accent)", color: "#04070d" }}
            >
              {loading ? "Submitting…" : "Submit request"}
            </button>
          </div>
        </form>

        <aside className="panel h-fit p-6">
          <h2 className="text-sm font-semibold">What happens next</h2>

          <ol className="mt-4 space-y-4 text-sm">
            {[
              {
                title: "Classification",
                body: "Routing rules read the text and set category, priority and department.",
              },
              {
                title: "Assignment",
                body: "The least-loaded agent in that department picks it up automatically.",
              },
              {
                title: "Notification",
                body: "That agent is notified straight away, and you can track progress on the dashboard.",
              },
            ].map((step, index) => (
              <li key={step.title} className="flex gap-3">
                <span
                  className="grid h-6 w-6 shrink-0 place-items-center rounded-full text-xs font-semibold tabular-nums"
                  style={{
                    background: "var(--accent-soft)",
                    color: "var(--accent-strong)",
                  }}
                >
                  {index + 1}
                </span>

                <span>
                  <span className="block font-medium">{step.title}</span>
                  <span
                    className="mt-0.5 block"
                    style={{ color: "var(--ink-secondary)" }}
                  >
                    {step.body}
                  </span>
                </span>
              </li>
            ))}
          </ol>
        </aside>
      </div>
    </AppShell>
  );
}

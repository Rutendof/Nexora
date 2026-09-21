"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { BellIcon } from "@/components/Icons";
import {
  getNotifications,
  markAllNotificationsRead,
  markNotificationRead,
  type Notification,
} from "@/lib/api";

const POLL_INTERVAL_MS = 30_000;

export default function NotificationBell() {
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [open, setOpen] = useState(false);

  const containerRef = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    try {
      setNotifications(await getNotifications());
    } catch {
      // A signed-out or offline state is handled by the page itself.
    }
  }, []);

  // The first fetch is deferred to a timer callback rather than run in the
  // effect body, so state is only ever set from outside the render pass.
  useEffect(() => {
    const initial = setTimeout(load, 0);
    const timer = setInterval(load, POLL_INTERVAL_MS);

    return () => {
      clearTimeout(initial);
      clearInterval(timer);
    };
  }, [load]);

  // Close when clicking outside the panel.
  useEffect(() => {
    if (!open) {
      return;
    }

    function handleClick(event: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    }

    document.addEventListener("mousedown", handleClick);

    return () => document.removeEventListener("mousedown", handleClick);
  }, [open]);

  const unread = notifications.filter(
    (notification) => notification.read_at === null
  ).length;

  async function handleRead(id: number) {
    await markNotificationRead(id);
    load();
  }

  async function handleReadAll() {
    await markAllNotificationsRead();
    load();
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        onClick={() => setOpen((value) => !value)}
        aria-label={`Notifications${unread > 0 ? `, ${unread} unread` : ""}`}
        className="relative rounded-lg p-2 transition-colors hover:bg-white/5"
        style={{ color: "var(--ink-secondary)" }}
      >
        <BellIcon />

        {unread > 0 && (
          <span
            className="absolute -right-0.5 -top-0.5 grid h-4 min-w-4 place-items-center rounded-full px-1 text-[10px] font-semibold tabular-nums"
            style={{ background: "var(--accent)", color: "#04070d" }}
          >
            {unread}
          </span>
        )}
      </button>

      {open && (
        <div
          className="absolute right-0 z-30 mt-2 w-[min(20rem,calc(100vw-2rem))] overflow-hidden rounded-xl shadow-2xl"
          style={{
            background: "var(--surface-overlay)",
            boxShadow:
              "0 20px 45px rgba(0,0,0,0.55), inset 0 0 0 1px var(--line)",
          }}
        >

          <div
            className="flex items-center justify-between border-b px-4 py-3"
            style={{ borderColor: "var(--line-subtle)" }}
          >
            <p className="text-sm font-medium">Notifications</p>

            {unread > 0 && (
              <button
                onClick={handleReadAll}
                className="text-xs underline-offset-2 hover:underline"
                style={{ color: "var(--accent-strong)" }}
              >
                Mark all read
              </button>
            )}
          </div>

          {notifications.length === 0 ? (
            <p
              className="px-4 py-8 text-center text-sm"
              style={{ color: "var(--ink-muted)" }}
            >
              Nothing yet.
            </p>
          ) : (
            <ul className="max-h-80 overflow-y-auto">
              {notifications.slice(0, 20).map((notification) => (
                <li
                  key={notification.id}
                  className="border-b last:border-0"
                  style={{ borderColor: "var(--line-subtle)" }}
                >
                  <button
                    onClick={() => handleRead(notification.id)}
                    className="flex min-h-12 w-full gap-2.5 px-4 py-3 text-left transition-colors hover:bg-white/5"
                  >
                    <span
                      className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full"
                      style={{
                        background:
                          notification.read_at === null
                            ? "var(--accent)"
                            : "transparent",
                      }}
                    />

                    <span className="min-w-0">
                    <p
                      className="text-sm"
                      style={{
                        color:
                          notification.read_at === null
                            ? "var(--ink-primary)"
                            : "var(--ink-muted)",
                      }}
                    >
                      {notification.message}
                    </p>

                    <p className="mt-1 text-xs" style={{ color: "var(--ink-muted)" }}>
                      {new Date(
                        notification.created_at
                      ).toLocaleString()}
                    </p>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}

        </div>
      )}
    </div>
  );
}

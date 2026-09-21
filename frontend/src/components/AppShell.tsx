"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import Link from "next/link";

import { getCurrentUser, logout, type User } from "@/lib/api";
import NotificationBell from "@/components/NotificationBell";
import {
  AnalyticsIcon,
  DashboardIcon,
  SignOutIcon,
  TicketIcon,
} from "@/components/Icons";

type NavItem = {
  href: string;
  label: string;
  icon: typeof DashboardIcon;
  /** Roles allowed to see the link; omitted means everyone. */
  roles?: string[];
};

const NAV: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", icon: DashboardIcon },
  { href: "/tickets", label: "New request", icon: TicketIcon },
  {
    href: "/analytics",
    label: "Analytics",
    icon: AnalyticsIcon,
    roles: ["manager", "admin"],
  },
];

function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? "")
    .join("");
}

export default function AppShell({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const pathname = usePathname();

  const [user, setUser] = useState<User | null>(null);

  useEffect(() => {
    const timer = setTimeout(() => {
      getCurrentUser()
        .then(setUser)
        .catch(() => router.replace("/login"));
    }, 0);

    return () => clearTimeout(timer);
  }, [router]);

  async function handleSignOut() {
    try {
      await logout();
    } finally {
      router.replace("/login");
      router.refresh();
    }
  }

  const visibleNav = NAV.filter(
    (item) => !item.roles || (user && item.roles.includes(user.role))
  );

  return (
    <div className="app-backdrop flex min-h-screen">

      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r px-4 py-6 lg:flex"
        style={{ borderColor: "var(--line-subtle)" }}
      >
        <Link href="/dashboard" className="mb-8 flex items-center gap-2.5 px-2">
          <span
            className="grid h-8 w-8 place-items-center rounded-lg text-sm font-bold"
            style={{
              background: "var(--accent)",
              color: "#04070d",
            }}
          >
            N
          </span>

          <span className="text-[0.95rem] font-semibold tracking-tight">
            Nexora
          </span>
        </Link>

        <nav className="flex flex-1 flex-col gap-1">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            const active =
              pathname === item.href || pathname.startsWith(`${item.href}/`);

            return (
              <Link
                key={item.href}
                href={item.href}
                data-active={active}
                className="nav-link flex items-center gap-3 px-3 py-2 text-sm font-medium"
              >
                <Icon className="h-[18px] w-[18px]" />
                {item.label}
              </Link>
            );
          })}
        </nav>

        {user && (
          <div
            className="mt-4 flex items-center gap-3 rounded-xl px-3 py-3"
            style={{ background: "var(--surface-raised)" }}
          >
            <span
              className="grid h-9 w-9 shrink-0 place-items-center rounded-full text-xs font-semibold"
              style={{
                background: "var(--accent-soft)",
                color: "var(--accent-strong)",
              }}
            >
              {initials(user.name)}
            </span>

            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-medium">
                {user.name}
              </span>

              <span
                className="block text-xs capitalize"
                style={{ color: "var(--ink-muted)" }}
              >
                {user.role}
              </span>
            </span>

            <button
              onClick={handleSignOut}
              aria-label="Sign out"
              className="rounded-lg p-1.5 transition-colors hover:bg-white/5"
              style={{ color: "var(--ink-muted)" }}
            >
              <SignOutIcon className="h-4 w-4" />
            </button>
          </div>
        )}
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">

        <header
          className="sticky top-0 z-20 flex items-center gap-2 border-b px-4 py-3 backdrop-blur-xl sm:gap-4 sm:px-8 sm:py-4"
          style={{
            borderColor: "var(--line-subtle)",
            background: "rgba(5, 7, 13, 0.72)",
          }}
        >
          {/* The brand only appears here once the sidebar is hidden. */}
          <span
            className="grid h-8 w-8 shrink-0 place-items-center rounded-lg text-sm font-bold lg:hidden"
            style={{ background: "var(--accent)", color: "#04070d" }}
          >
            N
          </span>

          <div className="min-w-0 flex-1">
            <h1 className="truncate text-base font-semibold tracking-tight sm:text-xl">
              {title}
            </h1>

            {subtitle && (
              <p
                className="mt-0.5 hidden truncate text-sm sm:block"
                style={{ color: "var(--ink-secondary)" }}
              >
                {subtitle}
              </p>
            )}
          </div>

          {actions}

          <NotificationBell />

        </header>

        <main className="flex-1 px-4 pb-24 pt-5 sm:px-8 sm:py-8 lg:pb-8">
          <div className="mx-auto w-full max-w-7xl">{children}</div>
        </main>
      </div>

      {/* Mobile navigation. The sidebar is hidden below lg, so without this
          there is no way to move between pages on a phone. */}
      <nav
        className="fixed inset-x-0 bottom-0 z-30 flex border-t backdrop-blur-xl lg:hidden"
        style={{
          borderColor: "var(--line)",
          background: "rgba(5, 7, 13, 0.9)",
          paddingBottom: "env(safe-area-inset-bottom)",
        }}
      >
        {visibleNav.map((item) => {
          const Icon = item.icon;
          const active =
            pathname === item.href || pathname.startsWith(`${item.href}/`);

          return (
            <Link
              key={item.href}
              href={item.href}
              aria-current={active ? "page" : undefined}
              className="flex min-h-14 flex-1 flex-col items-center justify-center gap-1 text-[0.7rem] font-medium transition-colors"
              style={{
                color: active ? "var(--accent-strong)" : "var(--ink-muted)",
              }}
            >
              <Icon className="h-5 w-5" />
              {item.label}
            </Link>
          );
        })}

        <button
          onClick={handleSignOut}
          className="flex min-h-14 flex-1 flex-col items-center justify-center gap-1 text-[0.7rem] font-medium"
          style={{ color: "var(--ink-muted)" }}
        >
          <SignOutIcon className="h-5 w-5" />
          Sign out
        </button>
      </nav>
    </div>
  );
}

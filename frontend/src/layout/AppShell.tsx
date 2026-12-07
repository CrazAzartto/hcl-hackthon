// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// App frame: left sidebar navigation + top bar (user, role, LLM status, logout).
import { useQuery } from "@tanstack/react-query";
import clsx from "clsx";
import {
  BarChart3,
  ClipboardList,
  FileSearch,
  GitCompare,
  History,
  Library,
  LogOut,
  MessageSquareText,
  Upload,
  type LucideIcon,
} from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { get } from "../api/client";
import type { Health, Role } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Badge, type BadgeTone } from "../components/ui";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  roles?: Role[]; // undefined = everyone
}

const NAV: NavItem[] = [
  { to: "/ask", label: "Ask", icon: MessageSquareText },
  { to: "/compare", label: "Compare", icon: GitCompare },
  { to: "/library", label: "Library", icon: Library },
  { to: "/versions", label: "Versions", icon: History },
  { to: "/upload", label: "Upload", icon: Upload, roles: ["admin"] },
  { to: "/audit", label: "Audit", icon: ClipboardList, roles: ["auditor", "admin"] },
  { to: "/metrics", label: "Metrics", icon: BarChart3, roles: ["auditor", "admin"] },
];

const roleTone: Record<Role, BadgeTone> = { employee: "neutral", auditor: "info", admin: "primary" };

export function AppShell() {
  const { user, hasRole, signOut } = useAuth();
  const items = NAV.filter((item) => !item.roles || hasRole(item.roles));

  function handleLogout() {
    signOut("user"); // RequireAuth then redirects to /login
  }

  return (
    <div className="flex min-h-screen">
      {/* Sidebar */}
      <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-border bg-surface md:flex">
        <div className="flex h-14 items-center gap-2 border-b border-border px-5">
          <FileSearch className="h-5 w-5 text-primary" aria-hidden />
          <span className="text-base font-semibold tracking-tight text-ink">PolicyLens</span>
        </div>
        <nav aria-label="Main" className="flex-1 space-y-0.5 overflow-y-auto p-3">
          {items.map((item) => (
            <SideLink key={item.to} item={item} />
          ))}
        </nav>
        <p className="px-5 py-4 text-xs text-ink-muted">Document-grounded answers, not legal advice.</p>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top bar */}
        <header className="flex h-14 items-center justify-between gap-4 border-b border-border bg-surface px-4 md:px-6">
          <span className="text-base font-semibold text-ink md:hidden">PolicyLens</span>
          <div className="hidden md:block" />
          <div className="flex items-center gap-4">
            <LlmStatus />
            {user && (
              <div className="flex items-center gap-2">
                <span className="text-sm font-medium text-ink">{user.username}</span>
                <Badge tone={roleTone[user.role]}>{user.role}</Badge>
              </div>
            )}
            <button
              onClick={handleLogout}
              className="inline-flex items-center gap-1.5 rounded px-2 py-1 text-sm text-ink-muted transition-colors hover:bg-slate-100 hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
            >
              <LogOut className="h-4 w-4" aria-hidden />
              Log out
            </button>
          </div>
        </header>

        {/* Mobile nav */}
        <nav aria-label="Main" className="flex gap-1 overflow-x-auto border-b border-border bg-surface px-2 py-2 md:hidden">
          {items.map((item) => (
            <SideLink key={item.to} item={item} compact />
          ))}
        </nav>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 md:px-8 md:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

function SideLink({ item, compact = false }: { item: NavItem; compact?: boolean }) {
  const Icon = item.icon;
  return (
    <NavLink
      to={item.to}
      className={({ isActive }) =>
        clsx(
          "flex items-center gap-3 whitespace-nowrap rounded px-3 py-2 text-sm font-medium transition-colors",
          "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary",
          isActive ? "bg-primary-soft text-primary-text" : "text-ink-muted hover:bg-slate-100 hover:text-ink",
          compact && "py-1.5",
        )
      }
    >
      <Icon className="h-4 w-4" aria-hidden />
      {item.label}
    </NavLink>
  );
}

/** Green dot when the LLM is configured; grey when disabled (extractive answers only) or unknown. */
function LlmStatus() {
  const { data, isError } = useQuery({
    queryKey: ["health"],
    queryFn: () => get<Health>("/health"),
    refetchInterval: 60_000,
  });

  const configured = data?.llm === "configured";
  const label = isError
    ? "Backend unreachable"
    : !data
      ? "Checking LLM status..."
      : configured
        ? "LLM configured: answers are generated and citation-checked"
        : "LLM disabled: extractive answers only";

  return (
    <span className="inline-flex items-center gap-2 text-xs text-ink-muted" title={label}>
      <span
        aria-hidden
        className={clsx(
          "h-2 w-2 rounded-full",
          isError ? "bg-danger" : configured ? "bg-success" : "bg-slate-300",
        )}
      />
      <span className="hidden sm:inline">
        {isError ? "Offline" : !data ? "Checking" : configured ? "LLM on" : "LLM off"}
      </span>
      <span className="sr-only">{label}</span>
    </span>
  );
}

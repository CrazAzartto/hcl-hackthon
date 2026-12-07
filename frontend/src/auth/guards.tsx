// Route guards. Owner: Satya (Member 5 – Frontend, Evaluation & Documentation).
// They only control navigation; the backend still checks the token and role on every request.
import { Loader2, ShieldX } from "lucide-react";
import type { ReactNode } from "react";
import { Link, Navigate, Outlet, useLocation } from "react-router-dom";
import type { Role } from "../api/types";
import { Card, CardBody, EmptyState } from "../components/ui";
import { useAuth } from "./AuthContext";

/** Sends signed-out users to /login and brings them back afterwards. */
export function RequireAuth({ children }: { children?: ReactNode }) {
  const { status, isAuthenticated, signOutReason } = useAuth();
  const location = useLocation();

  if (status === "checking") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-bg" role="status">
        <Loader2 className="h-5 w-5 animate-spin text-primary" aria-hidden />
        <span className="ml-2 text-sm text-ink-muted">Checking your session…</span>
      </div>
    );
  }
  if (!isAuthenticated) {
    // An explicit "Log out" is a clean exit: don't carry this page over to the next user.
    if (signOutReason === "user") return <Navigate to="/login" replace />;
    const from = encodeURIComponent(location.pathname + location.search);
    const reason = signOutReason === "expired" ? "reason=expired&" : "";
    return <Navigate to={`/login?${reason}from=${from}`} replace />;
  }
  return children ? <>{children}</> : <Outlet />;
}

/** Shows a "no access" page when the signed-in user lacks the role. */
export function RequireRole({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const { hasRole, user } = useAuth();
  if (hasRole(roles)) return <>{children}</>;
  return (
    <Card className="mx-auto mt-10 max-w-lg">
      <CardBody>
        <EmptyState
          icon={ShieldX}
          title="You don't have access to this page"
          description={
            <>
              This page needs the {roles.join(" or ")} role. You are signed in as{" "}
              <span className="font-medium text-ink">{user?.username}</span> ({user?.role}).{" "}
              <Link to="/ask" className="font-medium text-primary hover:underline">
                Go to Ask
              </Link>
            </>
          }
        />
      </CardBody>
    </Card>
  );
}

/** Where to go after sign-in: the page the user wanted, if it is a safe in-app path. */
export function safeRedirect(from: string | null): string {
  if (!from) return "/ask";
  const path = decodeURIComponent(from);
  return path.startsWith("/") && !path.startsWith("//") && !path.startsWith("/login") ? path : "/ask";
}

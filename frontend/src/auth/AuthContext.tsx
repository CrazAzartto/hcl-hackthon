// Who is logged in. Owner: Satya (Member 5 – Frontend, Evaluation & Documentation).
//
// Flow:
//   Login page → POST /auth/login → signIn() stores token + user in sessionStorage
//   App load   → token found → GET /auth/me confirms it is still valid (status "checking" → "ready")
//   Log out    → signOut("user")    → guard sends the user to /login (no return page)
//   Token exp  → signOut("expired") → guard sends the user to /login?reason=expired&from=<page>
//   Any 401    → api/client.ts clears the session and redirects to /login?reason=expired
//
// Role checks here only decide what the UI shows. The backend enforces access on every request.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { clearSession, get, TOKEN_KEY, USER_KEY } from "../api/client";
import type { LoginResponse, Role, User } from "../api/types";

export type AuthStatus = "checking" | "ready";
/** Why the last session ended: the user clicked "Log out", or the token expired. */
export type SignOutReason = "user" | "expired" | null;

interface AuthState {
  user: User | null;
  status: AuthStatus;
  isAuthenticated: boolean;
  signOutReason: SignOutReason;
  /** Save token + user after a successful POST /auth/login. */
  signIn: (res: LoginResponse) => void;
  /** Clear the session. The route guard then sends the user to /login. */
  signOut: (reason?: Exclude<SignOutReason, null>) => void;
  /** True only when a user is signed in and has one of the roles. */
  hasRole: (roles: Role[]) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

function readUser(): User | null {
  try {
    const raw = sessionStorage.getItem(USER_KEY);
    return raw && sessionStorage.getItem(TOKEN_KEY) ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

/** Expiry time (ms) from a JWT, or null if the token is not a JWT (e.g. mock token). */
function tokenExpiry(token: string | null): number | null {
  if (!token) return null;
  try {
    const payload = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    return typeof payload.exp === "number" ? payload.exp * 1000 : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [signOutReason, setSignOutReason] = useState<SignOutReason>(null);
  const [user, setUser] = useState<User | null>(readUser);
  const [status, setStatus] = useState<AuthStatus>(() => (readUser() ? "checking" : "ready"));

  const signIn = useCallback((res: LoginResponse) => {
    sessionStorage.setItem(TOKEN_KEY, res.access_token);
    sessionStorage.setItem(USER_KEY, JSON.stringify(res.user));
    setUser(res.user);
    setSignOutReason(null);
    setStatus("ready");
  }, []);

  const signOut = useCallback((reason: Exclude<SignOutReason, null> = "user") => {
    clearSession();
    setSignOutReason(reason);
    setUser(null);
    setStatus("ready");
  }, []);

  // On app load, confirm the stored token with the backend (it may be expired or the user removed).
  useEffect(() => {
    if (status !== "checking") return;
    let cancelled = false;
    get<User>("/auth/me")
      .then((me) => {
        if (cancelled) return;
        sessionStorage.setItem(USER_KEY, JSON.stringify(me));
        setUser(me);
      })
      .catch(() => {
        // 401 is handled by api/client.ts (clears session + redirects). Network errors keep the cached user.
        if (!cancelled && !sessionStorage.getItem(TOKEN_KEY)) setUser(null);
      })
      .finally(() => !cancelled && setStatus("ready"));
    return () => {
      cancelled = true;
    };
  }, [status]);

  // Sign out automatically when the JWT expires.
  useEffect(() => {
    if (!user) return;
    const exp = tokenExpiry(sessionStorage.getItem(TOKEN_KEY));
    if (exp === null) return;
    const expire = () => signOut("expired");
    const ms = exp - Date.now();
    if (ms <= 0) {
      expire();
      return;
    }
    const timer = window.setTimeout(expire, Math.min(ms, 2_147_000_000));
    return () => window.clearTimeout(timer);
  }, [user, signOut]);

  const hasRole = useCallback((roles: Role[]) => !!user && roles.includes(user.role), [user]);

  const value = useMemo(
    () => ({ user, status, isAuthenticated: !!user, signOutReason, signIn, signOut, hasRole }),
    [user, status, signOutReason, signIn, signOut, hasRole],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

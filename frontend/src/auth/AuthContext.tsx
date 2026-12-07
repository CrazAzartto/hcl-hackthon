// Who is logged in. Reads/writes sessionStorage "token" and "user" (JSON).
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import { clearSession, TOKEN_KEY, USER_KEY } from "../api/client";
import type { LoginResponse, Role, User } from "../api/types";

interface AuthState {
  user: User | null;
  /** Save token + user after a successful POST /auth/login. */
  signIn: (res: LoginResponse) => void;
  signOut: () => void;
  /** True if no user is known (S0: show everything) or the user has one of the roles. */
  hasRole: (roles: Role[]) => boolean;
}

const AuthContext = createContext<AuthState | null>(null);

function readUser(): User | null {
  try {
    const raw = sessionStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(readUser);

  const signIn = useCallback((res: LoginResponse) => {
    sessionStorage.setItem(TOKEN_KEY, res.access_token);
    sessionStorage.setItem(USER_KEY, JSON.stringify(res.user));
    setUser(res.user);
  }, []);

  const signOut = useCallback(() => {
    clearSession();
    setUser(null);
  }, []);

  const hasRole = useCallback((roles: Role[]) => !user || roles.includes(user.role), [user]);

  const value = useMemo(() => ({ user, signIn, signOut, hasRole }), [user, signIn, signOut, hasRole]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}

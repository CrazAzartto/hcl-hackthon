// Sign-in page. Owner: Satya (Member 5 – Frontend, Evaluation & Documentation).
import { AlertCircle, Eye, EyeOff, FileSearch, Info, LogIn, ShieldCheck } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { ApiError, errorMessage, post, USE_MOCKS } from "../api/client";
import type { LoginResponse, Role } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { safeRedirect } from "../auth/guards";
import { Badge, Button, Card, CardBody, Input, type BadgeTone } from "../components/ui";

// Demo accounts created by backend/app/seed.py (synthetic data only).
const DEMO_ACCOUNTS: { username: string; password: string; role: Role; can: string }[] = [
  { username: "emp1", password: "emp123", role: "employee", can: "Ask questions, browse documents" },
  { username: "aud1", password: "aud123", role: "auditor", can: "+ restricted documents, audit log, metrics" },
  { username: "admin", password: "admin123", role: "admin", can: "+ upload and manage documents" },
];

const roleTone: Record<Role, BadgeTone> = { employee: "neutral", auditor: "info", admin: "primary" };

export default function LoginPage() {
  const { isAuthenticated, signIn } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const redirectTo = safeRedirect(params.get("from"));
  const expired = params.get("reason") === "expired";

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<{ username?: string; password?: string }>({});
  const usernameRef = useRef<HTMLInputElement>(null);

  useEffect(() => usernameRef.current?.focus(), []);

  if (isAuthenticated) return <Navigate to={redirectTo} replace />;

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const errs: typeof fieldErrors = {};
    if (!username.trim()) errs.username = "Enter your username";
    if (!password) errs.password = "Enter your password";
    setFieldErrors(errs);
    if (Object.keys(errs).length) return;

    setSubmitting(true);
    setError(null);
    try {
      const res = await post<LoginResponse>("/auth/login", { username: username.trim(), password });
      signIn(res);
      navigate(redirectTo, { replace: true });
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) setError("Incorrect username or password.");
      else if (err instanceof ApiError && err.code === "RATE_LIMITED") setError(err.message.charAt(0).toUpperCase() + err.message.slice(1) + ".");
      else setError(errorMessage(err));
      setPassword("");
    } finally {
      setSubmitting(false);
    }
  }

  function fillDemo(account: (typeof DEMO_ACCOUNTS)[number]) {
    setUsername(account.username);
    setPassword(account.password);
    setFieldErrors({});
    setError(null);
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-bg px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 text-center">
          <div className="inline-flex items-center gap-2">
            <FileSearch className="h-7 w-7 text-primary" aria-hidden />
            <span className="text-xl font-semibold tracking-tight text-ink">PolicyLens</span>
          </div>
          <p className="mt-1 text-sm text-ink-muted">Policy answers with exact sources</p>
        </div>

        <Card>
          <CardBody className="px-6 py-6">
            <h1 className="text-lg font-semibold text-ink">Sign in</h1>
            <p className="mt-0.5 text-sm text-ink-muted">Use your PolicyLens account.</p>

            {expired && !error && (
              <div className="mt-4 flex items-start gap-2 rounded border border-warning/40 bg-amber-50 px-3 py-2 text-sm text-amber-800" role="status">
                <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                Your session has ended. Please sign in again.
              </div>
            )}
            {error && (
              <div className="mt-4 flex items-start gap-2 rounded border border-danger/30 bg-rose-50 px-3 py-2 text-sm text-rose-800" role="alert">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit} noValidate className="mt-5 space-y-4">
              <Input
                ref={usernameRef}
                label="Username"
                name="username"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                error={fieldErrors.username}
                maxLength={64}
              />
              <div className="space-y-1.5">
                <div className="relative">
                  <Input
                    label="Password"
                    name="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    error={fieldErrors.password}
                    maxLength={128}
                    className="pr-10"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    className="absolute right-2 top-[30px] rounded p-1 text-ink-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>
              <Button type="submit" size="lg" className="w-full" loading={submitting}>
                {!submitting && <LogIn className="h-4 w-4" aria-hidden />}
                {submitting ? "Signing in…" : "Sign in"}
              </Button>
            </form>
          </CardBody>
        </Card>

        <Card className="mt-4">
          <CardBody className="px-6 py-4">
            <div className="flex items-center justify-between">
              <p className="text-sm font-medium text-ink">Demo accounts</p>
              {USE_MOCKS && <Badge tone="warning">Mock mode</Badge>}
            </div>
            <p className="mt-0.5 text-xs text-ink-muted">Synthetic users for the hackathon demo. Click one to fill the form.</p>
            <ul className="mt-3 space-y-2">
              {DEMO_ACCOUNTS.map((a) => (
                <li key={a.username}>
                  <button
                    type="button"
                    onClick={() => fillDemo(a)}
                    className="flex w-full items-center gap-3 rounded border border-border px-3 py-2 text-left transition-colors hover:border-primary/40 hover:bg-primary-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                  >
                    <Badge tone={roleTone[a.role]}>{a.role}</Badge>
                    <span className="font-mono text-xs text-ink">
                      {a.username} / {a.password}
                    </span>
                    <span className="ml-auto hidden text-xs text-ink-muted sm:inline">{a.can}</span>
                  </button>
                </li>
              ))}
            </ul>
          </CardBody>
        </Card>

        <p className="mt-6 flex items-center justify-center gap-1.5 text-xs text-ink-muted">
          <ShieldCheck className="h-3.5 w-3.5" aria-hidden />
          Access is checked by the server on every request.
        </p>
      </div>
    </div>
  );
}

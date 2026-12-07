// Owner: Satya (Member 5 – Frontend, Evaluation & Documentation)
// The ONLY module that talks to the backend.
// - Base URL from VITE_API_URL
// - Adds the JWT (sessionStorage "token") as a Bearer header
// - Turns the §6 error shape into an ApiError
// - 401 → clear session and go to /login
// - VITE_USE_MOCKS=true → answers from src/mocks/<owner>/*.json instead of the network
import type { ApiErrorBody } from "./types";

export const API_URL: string = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";
export const USE_MOCKS: boolean = import.meta.env.VITE_USE_MOCKS === "true";

export const TOKEN_KEY = "token";
export const USER_KEY = "user";

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown[];

  constructor(status: number, code: string, message: string, details: unknown[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function clearSession() {
  sessionStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(USER_KEY);
}

// ---------- Mocks ----------
// Every JSON file under src/mocks/<owner>/ is bundled; the table below maps a route to a file.
const mockFiles = import.meta.glob("../mocks/*/*.json", { eager: true, import: "default" });

/** [method, path pattern, mock file]. ":id" matches one path segment. */
const MOCK_ROUTES: [string, string, string][] = [
  // Sunny
  ["POST", "/auth/login", "sunny/login"],
  ["GET", "/health", "sunny/health"],
  ["GET", "/documents", "sunny/documents"],
  ["POST", "/documents", "sunny/upload"],
  ["GET", "/documents/:id", "sunny/document_detail"],
  ["PATCH", "/documents/:id", "sunny/document_detail"],
  ["GET", "/documents/:id/chunks", "sunny/chunks"],
  ["GET", "/families", "sunny/families"],
  ["POST", "/search", "sunny/search"],
  // Monika
  ["POST", "/ask", "monika/ask"],
  ["POST", "/compare", "monika/compare"],
  ["GET", "/queries", "monika/queries"],
  ["GET", "/queries/:id", "monika/query_detail"],
  ["POST", "/queries/:id/feedback", "monika/feedback"],
  ["GET", "/metrics", "monika/metrics"],
];

function matchPath(pattern: string, path: string): boolean {
  const a = pattern.split("/");
  const b = path.split("/");
  return a.length === b.length && a.every((seg, i) => seg === ":id" || seg === b[i]);
}

// Demo accounts for mock mode only (same as backend/app/seed.py). Never used against a real backend.
const MOCK_ACCOUNTS: Record<string, { id: number; password: string; role: "employee" | "auditor" | "admin" }> = {
  emp1: { id: 1, password: "emp123", role: "employee" },
  aud1: { id: 2, password: "aud123", role: "auditor" },
  admin: { id: 3, password: "admin123", role: "admin" },
};

function mockAuth<T>(method: string, path: string, body?: BodyInit): T | undefined {
  if (method === "POST" && path === "/auth/login") {
    const { username = "", password = "" } = JSON.parse(String(body ?? "{}"));
    const account = MOCK_ACCOUNTS[username];
    if (!account || account.password !== password) {
      throw new ApiError(401, "UNAUTHORIZED", "invalid username or password");
    }
    const user = { id: account.id, username, role: account.role };
    return { access_token: `mock-token-${username}`, token_type: "bearer", user } as T;
  }
  if (method === "GET" && path === "/auth/me") {
    const raw = sessionStorage.getItem(USER_KEY);
    if (!raw) throw new ApiError(401, "UNAUTHORIZED", "missing bearer token");
    return JSON.parse(raw) as T;
  }
  return undefined;
}

async function mockRequest<T>(method: string, path: string, body?: BodyInit): Promise<T> {
  const cleanPath = path.split("?")[0];
  if (method === "DELETE") return undefined as T;
  const authResult = mockAuth<T>(method, cleanPath, body);
  if (authResult !== undefined) {
    await new Promise((r) => setTimeout(r, 300));
    return authResult;
  }
  const route = MOCK_ROUTES.find(([m, p]) => m === method && matchPath(p, cleanPath));
  const data = route ? mockFiles[`../mocks/${route[2]}.json`] : undefined;
  await new Promise((r) => setTimeout(r, 300)); // feel like a network call
  if (data === undefined) {
    throw new ApiError(404, "NOT_FOUND", `No mock for ${method} ${cleanPath}`);
  }
  return structuredClone(data) as T;
}

// ---------- Real requests ----------
async function request<T>(method: string, path: string, body?: BodyInit, json = true): Promise<T> {
  if (USE_MOCKS) return mockRequest<T>(method, path, body);

  const headers: Record<string, string> = {};
  const token = sessionStorage.getItem(TOKEN_KEY);
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined && json) headers["Content-Type"] = "application/json";

  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { method, headers, body });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the server. Check that the backend is running.");
  }

  if (res.status === 401 && path !== "/auth/login") {
    clearSession();
    if (window.location.pathname !== "/login") {
      const from = encodeURIComponent(window.location.pathname + window.location.search);
      window.location.assign(`/login?reason=expired&from=${from}`);
    }
  }

  if (!res.ok) throw await toApiError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

async function toApiError(res: Response): Promise<ApiError> {
  try {
    const body = (await res.json()) as Partial<ApiErrorBody>;
    if (body.error) {
      return new ApiError(res.status, body.error.code, body.error.message, body.error.details ?? []);
    }
  } catch {
    /* body was not JSON */
  }
  return new ApiError(res.status, "INTERNAL", res.statusText || "Something went wrong.");
}

// ---------- Typed helpers ----------
export const get = <T>(path: string) => request<T>("GET", path);
export const post = <T>(path: string, data?: unknown) =>
  request<T>("POST", path, data === undefined ? undefined : JSON.stringify(data));
export const patch = <T>(path: string, data: unknown) => request<T>("PATCH", path, JSON.stringify(data));
export const del = <T = void>(path: string) => request<T>("DELETE", path);
/** multipart/form-data (file upload). Browser sets the boundary header itself. */
export const postForm = <T>(path: string, form: FormData) => request<T>("POST", path, form, false);

/** Builds "?a=1&b=2", skipping empty values. */
export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
  }
  const s = sp.toString();
  return s ? `?${s}` : "";
}

/** Human-readable message for any thrown value. */
export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof Error) return err.message;
  return "Something went wrong.";
}

export const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export type User = { id: number; email: string; full_name?: string | null; language: string; role: string };
type Tokens = { access_token: string; refresh_token: string; user: User };

export type ApiErrorType = "network" | "timeout" | "unauthorized" | "forbidden" | "unprocessable" | "llm_unavailable" | "server" | "unknown";

const isBrowser = () => typeof window !== "undefined";
export const getAccess = () => (isBrowser() ? localStorage.getItem("sheria_access") : null);
const getRefresh = () => (isBrowser() ? localStorage.getItem("sheria_refresh") : null);

export function saveTokens(t: Tokens) {
  localStorage.setItem("sheria_access", t.access_token);
  localStorage.setItem("sheria_refresh", t.refresh_token);
  localStorage.setItem("sheria_user", JSON.stringify(t.user));
}
export function clearTokens() {
  ["sheria_access", "sheria_refresh", "sheria_user"].forEach((k) => localStorage.removeItem(k));
}
export function storedUser(): User | null {
  if (!isBrowser()) return null;
  try {
    return JSON.parse(localStorage.getItem("sheria_user") || "null");
  } catch {
    return null;
  }
}

export class ApiError extends Error {
  status: number;
  type: ApiErrorType;
  constructor(status: number, message: string, type: ApiErrorType = "unknown") {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.type = type;
  }
}

function classify(status: number): ApiErrorType {
  if (status === 401) return "unauthorized";
  if (status === 403) return "forbidden";
  if (status === 422) return "unprocessable";
  if (status === 503) return "llm_unavailable";
  if (status === 408 || status === 504) return "timeout";
  if (status === 500) return "server";
  return "unknown";
}

async function refreshTokens(): Promise<boolean> {
  const rt = getRefresh();
  if (!rt) return false;
  const r = await fetch(`${API_URL}/api/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: rt }),
  });
  if (!r.ok) return false;
  saveTokens(await r.json());
  return true;
}

type Opts = { method?: string; body?: unknown; form?: FormData; auth?: boolean; signal?: AbortSignal };

const FETCH_TIMEOUT_MS = 30000;

export async function api<T = any>(path: string, opts: Opts = {}, retry = true): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getAccess();
  if (opts.auth !== false && token) headers["Authorization"] = `Bearer ${token}`;
  let body: BodyInit | undefined;
  let controller: AbortController | undefined;
  let timeout: ReturnType<typeof setTimeout> | undefined;
  if (opts.form) body = opts.form;
  else if (opts.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(opts.body);
  }
  if (!opts.signal) {
    controller = new AbortController();
    timeout = setTimeout(() => controller?.abort(), FETCH_TIMEOUT_MS);
    opts.signal = controller.signal;
  }

  let res: Response;
  try {
    res = await fetch(`${API_URL}${path}`, { method: opts.method || (body ? "POST" : "GET"), headers, body, signal: opts.signal });
  } catch (exc: any) {
    if (timeout) clearTimeout(timeout);
    if (exc?.name === "AbortError") throw new ApiError(504, "Mara kwa muda / Request timed out", "timeout");
    throw new ApiError(0, "Rasingi ya mtandao haipo. Angalia sehemu kuu ya serveru / Network unavailable", "network");
  }
  if (timeout) clearTimeout(timeout);

  if (res.status === 401 && retry && opts.auth !== false && (await refreshTokens())) return api<T>(path, opts, false);
  if (!res.ok) {
    let msg: string = res.statusText;
    try {
      const j = await res.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch {}
    throw new ApiError(res.status, msg, classify(res.status));
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

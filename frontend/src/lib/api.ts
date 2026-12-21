const API = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";
export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); this.name = "ApiError"; }
}
export function token() { return typeof window !== "undefined" ? localStorage.getItem("infernexus_token") : null; }
export async function api(path: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  if (token()) headers.set("Authorization", `Bearer ${token()}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const response = await fetch(`${API}${path}`, { ...init, headers });
  if (!response.ok) { const body = await response.json().catch(() => ({})); throw new ApiError(body.detail || `Request failed (${response.status})`, response.status); }
  return response;
}
export async function json<T>(path: string, init?: RequestInit): Promise<T> { return (await api(path, init)).json(); }

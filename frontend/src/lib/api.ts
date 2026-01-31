/** Backend API base URL. In dev we always use same-origin (Vite proxies /api) so redirect-based Google Sign-In works. */
const isDev = (import.meta as { env?: { DEV?: boolean } }).env?.DEV ?? false;
export const API_BASE =
  isDev ? "" : ((import.meta as { env?: { VITE_API_URL?: string } }).env?.VITE_API_URL ?? "http://localhost:5000");

export function apiUrl(path: string): string {
  const p = path.startsWith("/") ? path : `/${path}`;
  return `${API_BASE}${p}`;
}

/** Fetch with credentials so Flask session (chat) works. */
export function fetchApi(path: string, options: RequestInit = {}): Promise<Response> {
  const url = apiUrl(path);
  const body = options.body;
  const headers: HeadersInit = {
    ...(body != null && !(body instanceof FormData)
      ? { "Content-Type": "application/json" }
      : {}),
    ...(options.headers as Record<string, string>),
  };
  return fetch(url, { ...options, credentials: "include", headers });
}

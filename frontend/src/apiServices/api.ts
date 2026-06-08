const API_BASE_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';
const API_TIMEOUT_MS = 8000;

function withTimeout<T>(promise: Promise<T>, ms: number): Promise<T> {
  return Promise.race([
    promise,
    new Promise<T>((_, reject) =>
      setTimeout(() => reject(new Error('Request timed out')), ms)
    ),
  ]);
}

export function buildHeaders(token?: string | null): HeadersInit {
  const headers: HeadersInit = { 'Content-Type': 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const json = await res.json();
      message = json?.message ?? json?.error ?? message;
    } catch {
      // ignore parse errors
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

async function apiFetch<T>(
  path: string,
  options: RequestInit = {},
  token?: string | null
): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const res = await withTimeout(
    fetch(url, {
      ...options,
      credentials: 'include',
      headers: { ...buildHeaders(token), ...(options.headers ?? {}) },
    }),
    API_TIMEOUT_MS
  );
  return handleResponse<T>(res);
}

export const api = {
  get: <T>(path: string, token?: string | null) =>
    apiFetch<T>(path, { method: 'GET' }, token),

  post: <T>(path: string, body?: unknown, token?: string | null) =>
    apiFetch<T>(path, { method: 'POST', body: JSON.stringify(body ?? {}) }, token),

  patch: <T>(path: string, body?: unknown, token?: string | null) =>
    apiFetch<T>(path, { method: 'PATCH', body: JSON.stringify(body ?? {}) }, token),

  delete: <T>(path: string, token?: string | null) =>
    apiFetch<T>(path, { method: 'DELETE' }, token),
};

export { API_BASE_URL };

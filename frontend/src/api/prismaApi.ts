import type { AuthStatus, PrismaState } from '../types/prisma';

let _csrfToken = '';

export function setCsrfToken(token: string): void {
  _csrfToken = token || '';
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  };
  if (_csrfToken && options.method && ['POST', 'PUT', 'PATCH', 'DELETE'].includes(options.method.toUpperCase())) {
    headers['X-CSRF-Token'] = _csrfToken;
  }
  const res = await fetch(path, { ...options, headers, credentials: 'same-origin' });
  const ct = res.headers.get('content-type') || '';
  const data = ct.includes('application/json') ? await res.json() : await res.text();
  if (!res.ok) {
    throw new Error((data && (data.error || data.detail)) || `HTTP ${res.status}`);
  }
  return data as T;
}

export const prismaApi = {
  getState: () => request<PrismaState>('/api/state'),
  getHealth: () => request<{ ok: boolean; version: string }>('/api/health'),
  getAuthStatus: async () => {
    const res = await request<AuthStatus>('/api/auth/status');
    if (res.csrf_token) setCsrfToken(res.csrf_token);
    return res;
  },
  login: async (password: string) => {
    const res = await request<AuthStatus>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ password }),
    });
    if (res.csrf_token) setCsrfToken(res.csrf_token);
    return res;
  },
  logout: () => request<{ ok: boolean }>('/api/auth/logout', { method: 'POST', body: '{}' }),
  sendChat: (message: string, sessionId: string | null) =>
    request<{ ok: boolean }>('/api/chat', {
      method: 'POST',
      body: JSON.stringify({ message, session_id: sessionId }),
    }),
  createSession: (title = 'New Chat') =>
    request<{ ok: boolean }>('/api/sessions', {
      method: 'POST',
      body: JSON.stringify({ title }),
    }),
};

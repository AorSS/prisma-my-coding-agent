/**
 * Standardized API client for Prisma React + Vite Frontend.
 */
const API_BASE = '';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  const ct = res.headers.get('content-type') || '';
  const data = ct.includes('application/json') ? await res.json() : await res.text();
  if (!res.ok) {
    throw new Error((data && (data.error || data.detail)) || `HTTP ${res.status}`);
  }
  return data;
}

export const prismaApi = {
  getState: () => request('/api/state'),
  getHealth: () => request('/api/health'),
  sendChat: (message, sessionId) =>
    request('/api/chat', {
      method: 'POST',
      body: JSON.stringify({ message, session_id: sessionId }),
    }),
  createSession: (title = 'New Chat') =>
    request('/api/sessions', {
      method: 'POST',
      body: JSON.stringify({ title }),
    }),
  checkAutoUpdate: () => request('/api/system/auto-update/check', { method: 'POST', body: '{}' }),
};

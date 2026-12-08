/**
 * Prisma Frontend Micro-Framework (v200)
 * Provides a reactive Store, standardized API client, and declarative Component registry.
 */
(function (global) {
  'use strict';

  class PrismaStore {
    constructor(initialState = {}) {
      this._state = { ...initialState };
      this._listeners = new Map();
    }

    get(key) {
      return key ? this._state[key] : { ...this._state };
    }

    set(patch) {
      const changedKeys = [];
      for (const [k, v] of Object.entries(patch || {})) {
        if (this._state[k] !== v) {
          this._state[k] = v;
          changedKeys.push(k);
        }
      }
      if (!changedKeys.length) return;
      for (const k of [...changedKeys, '*']) {
        const subs = this._listeners.get(k);
        if (subs) {
          subs.forEach((cb) => {
            try { cb(this._state, changedKeys); } catch (e) { console.error('[PrismaStore]', e); }
          });
        }
      }
    }

    subscribe(keyOrWildcard, cb) {
      if (!this._listeners.has(keyOrWildcard)) {
        this._listeners.set(keyOrWildcard, new Set());
      }
      this._listeners.get(keyOrWildcard).add(cb);
      return () => this._listeners.get(keyOrWildcard)?.delete(cb);
    }
  }

  class PrismaAPI {
    static async request(url, options = {}) {
      const opts = {
        headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
        ...options,
      };
      if (opts.body && typeof opts.body !== 'string' && !(opts.body instanceof FormData)) {
        opts.body = JSON.stringify(opts.body);
      }
      const res = await fetch(url, opts);
      const contentType = res.headers.get('content-type') || '';
      const payload = contentType.includes('application/json') ? await res.json() : await res.text();
      if (!res.ok) {
        const msg = (payload && typeof payload === 'object' && (payload.error || payload.detail)) || `HTTP ${res.status}`;
        const err = new Error(msg);
        err.status = res.status;
        err.payload = payload;
        throw err;
      }
      return payload;
    }

    static get(url) { return this.request(url, { method: 'GET' }); }
    static post(url, body) { return this.request(url, { method: 'POST', body }); }
    static put(url, body) { return this.request(url, { method: 'PUT', body }); }
    static patch(url, body) { return this.request(url, { method: 'PATCH', body }); }
    static del(url) { return this.request(url, { method: 'DELETE' }); }
  }

  const PrismaComponent = {
    _registry: new Map(),
    define(name, renderFn) {
      this._registry.set(name, renderFn);
    },
    mount(name, targetOrId, props = {}) {
      const fn = this._registry.get(name);
      const el = typeof targetOrId === 'string' ? document.getElementById(targetOrId) : targetOrId;
      if (!fn || !el) return null;
      const html = fn(props);
      if (typeof html === 'string') {
        el.innerHTML = html;
      }
      return el;
    },
  };

  global.PrismaStore = PrismaStore;
  global.PrismaAPI = PrismaAPI;
  global.PrismaComponent = PrismaComponent;
  global.prismaStore = global.prismaStore || new PrismaStore({
    version: 'v1.0.0-alpha',
    activeProfile: 'prisma',
    activeSession: null,
  });

  // v264: Global Error Boundary, Network Status Monitor & PWA Service Worker Registration
  if (typeof window !== 'undefined') {
    window.addEventListener('error', (ev) => {
      if (ev && ev.message) console.error('[Prisma ErrorBoundary]', ev.message, ev.filename, ev.lineno);
    });
    window.addEventListener('unhandledrejection', (ev) => {
      const reason = ev && ev.reason ? (ev.reason.message || String(ev.reason)) : 'Unknown promise error';
      console.error('[Prisma UnhandledRejection]', reason);
    });
    window.addEventListener('offline', () => {
      if (typeof global.toast === 'function') global.toast('Internet disconnected — waiting to reconnect...', 'err');
    });
    window.addEventListener('online', () => {
      if (typeof global.toast === 'function') global.toast('Internet connection restored', 'ok');
    });
    if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1')) {
      window.addEventListener('load', () => {
        navigator.serviceWorker.register('/sw.js').catch(() => {});
      });
    }
  }
})(window);

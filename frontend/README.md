# Prisma React + Vite + Tailwind Frontend

Optional React 19 + Vite 6 + Tailwind CSS v4 + Lucide workspace for extending Prisma Web UI.

- Development: `cd frontend && npm install && npm run dev` (proxies `/api` to `http://127.0.0.1:8765`)
- Production build: `npm run build` (outputs to `../src/web/static/dist/`, which `src/web/server.py` automatically serves!)
- To revert to the built-in zero-build Tailwind+RemixIcon UI, simply remove `src/web/static/dist/`.

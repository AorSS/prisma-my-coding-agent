# Security Policy & Honest Scope (`v1.0.0-alpha`)

## 1. Honest Security Posture (Lightweight Local-First Tool)
Prisma (`prisma-my-coding-agent-opensource`) is an independent, solo-developed open-source project built primarily for **simplicity, speed, small footprint, and easy local access to AI Agents**.

- **Not Enterprise-Hardened:** While Prisma includes practical baseline safeguards, it has **not** undergone formal third-party penetration testing or enterprise security certification.
- **Intended Environment:** Run Prisma on your own personal, trusted machine (currently tested primarily on Debian-based Linux). Avoid exposing it directly to the public internet without your own reverse proxy, TLS, firewall rules, and authentication controls.
- **Human-in-the-Loop Responsibility:** Because AI Agents can inspect files, edit code, and execute shell commands, always review interactive approval prompts carefully and keep **Auto-Approve** disabled unless you explicitly accept the risk.

## 2. Built-In Baseline Safeguards
- **User Data & Secret Protection:** `config.yaml`, `.env`, `workspace_memory/`, `profiles/`, and `skills/` are excluded via `.gitignore` and protected in `src/updater.py` (`PROTECTED_PATHS`).
- **HTTP Security & SSRF Controls:** `src/web/middleware.py` applies `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, and CSP headers; `/api/proxy/image` blocks private/loopback IP ranges; `src/web/security.py` enforces rate limiting, path traversal containment, and secret masking.
- **Authentication:** Web UI sessions support HMAC-signed cookies with CSRF protection; external `/api/v1/*` and mobile clients support Bearer / `X-API-Key` tokens and Multi-Device HS256 JWTs with refresh token rotation.

## 3. Disclaimer ("AS IS" — Zero Liability)
Prisma is provided **"AS IS"** under the [MIT License](../LICENSE), without warranty of any kind. The author (**Siripongs Suksumran**) and contributors assume **no responsibility or liability** for any security incidents, data loss, unintended file/shell modifications, API billing costs, or damages resulting from the use of this software.

## 4. Reporting a Vulnerability
Please do not open public issues containing live API keys, bot tokens, or `config.yaml` contents. Redact all credentials and report vulnerabilities responsibly to the repository maintainer so the community can fix them together.

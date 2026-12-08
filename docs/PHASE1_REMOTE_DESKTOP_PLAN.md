# Phase 1 Detailed Implementation Plan: Remote Desktop Control & Computer Use

> **Status**: Detailed Pre-Implementation Plan (No Production Code Written Yet)
> **Parent Blueprint**: [ROADMAP_NEXT_GEN_BLUEPRINT.md](./ROADMAP_NEXT_GEN_BLUEPRINT.md)
> **Target Baseline**: `v1.0.0-alpha+`

---

## 1. Design Philosophy & Why It Feels Fast

Modern computer-use agents (such as Claude Computer Use and Antigravity) feel smooth and human-like not because of magic Vision models, but because of **four engineering disciplines**:

1. **Action Batching (`See -> Batch Act -> Verify`)**: Instead of making one LLM call per mouse move, click, and keystroke, the model emits a single `batch` call (`move -> click -> wait(150ms) -> type -> hotkey(Enter)`) that executes locally in < 1 second, followed by one verification screenshot.
2. **Normalized `0..1000` Coordinate Space**: The LLM always reasons in a fixed `0..1000` integer grid regardless of whether the host monitor is `1920x1080`, `2560x1440`, or a `2x` Retina display. The OS adapter translates `0..1000` into exact logical/physical coordinates.
3. **Visual Grounding Aids**: Captured frames are downscaled to `1280x720` JPEG (quality `78`, ~45-85 KB) with a high-contrast cursor crosshair drawn at the current mouse position (and an optional `100`-unit grid) so the model immediately sees where the cursor already is.
4. **Flat Vision Token Budget (Sliding Image Window)**: Screenshots are injected via Prisma's existing Canonical IR `images` field on `role: "user"` frame messages, and pruned down to the latest `N = 2` frames before every LLM call. Long 30-step desktop tasks keep a constant Vision token footprint while preserving compact text receipts in `Work Scratchpad`.

---

## 2. Exact Integration Architecture in Prisma

### 2.1 Why `role: "user"` Frame Injection Matters (Translator Finding)
Inspection of `src/translators/gemini_translator.py` (lines 80-109), `src/translators/openai_chat_translator.py`, and `src/translators/anthropic_translator.py` shows:
- `role: "tool"` messages are serialized as `functionResponse` / `tool` text payloads and **do not** read `msg.get("images")`.
- `role: "user"` messages **do** read `msg.get("images")` (`[{"mime_type": "image/jpeg", "data": "<base64>"}]`).

**Design Rule**:
1. `desktop_control` returns a dict containing lightweight text metadata plus an internal `_desktop_image_b64` field.
2. `src/agents/base_agent_parts/react_loop.py` (around line 324) pops `_desktop_image_b64` **before** calling `self.memory.add_message({"role": "tool", ...})` so raw base64 never pollutes `role: "tool"` or `Work Scratchpad`.
3. Immediately after the `role: "tool"` message, `react_loop.py` appends a tagged frame message:
   ```python
   {
       "role": "user",
       "content": "[Desktop Frame step=3 cursor=(512,340) app='Firefox' diff=0.18]",
       "images": [{"mime_type": "image/jpeg", "data": b64_jpeg}],
       "_desktop_frame": True,
   }
   ```
4. `src/memory/manager_parts/llm_message_builder.py` applies a **Sliding Image Window** (`max_desktop_frames = 2`), stripping `"images"` from older `_desktop_frame` messages while retaining their 1-line text receipt.

### 2.2 Execution Flow
```
User Request
   │
   ▼
BaseAgent ReAct Loop (src/agents/base_agent_parts/react_loop.py)
   ├─ 0. Pre-flight: `desktop_control(action="doctor")` if display state is unknown
   ├─ 1. See: `desktop_control(action="screenshot")`
   ├─ 2. Act: `desktop_control(action="batch", steps=[...])`
   │      ├─ ExecutionController Approval Gate (sensitive apps / hotkeys / sudo)
   │      ├─ ExecutionController Kill Switch check between EVERY sub-step
   │      └─ Settle delay (150-300ms) + perceptual frame diff check
   └─ 3. Verify: Auto-captured post-batch screenshot -> `_desktop_frame` user message
          └─ Sliding Image Window keeps latest 2 images; older frames become text-only receipts
```

---

## 3. Step-by-Step Implementation Plan

### Step 1A: Cross-Platform OS & Display Adapter (`src/tools/desktop_os_adapter.py`)
- **Responsibilities**:
  - Auto-detect OS & display server:
    - **Windows**: `mss` (capture) + `pyautogui` / `ctypes` (`SetProcessDPIAware`) for exact pixel coordinates.
    - **macOS**: `mss` (capture) + `pyautogui` (input) + explicit check for Screen Recording & Accessibility permissions.
    - **Linux X11** (`DISPLAY` set, not Wayland): `mss` + `pyautogui` / `xdotool`.
    - **Linux Wayland** (`WAYLAND_DISPLAY` set): `grim` (capture) + `ydotool` / `wtype` (input, verifying `ydotoold` socket availability).
    - **Headless / SSH** (no `DISPLAY` or `WAYLAND_DISPLAY`): Fail fast with structured diagnostic JSON (`available: false`, `reason`, `remediation`), never hang.
  - Provide `desktop_doctor()` returning: `os`, `display_server`, `logical_size`, `physical_size`, `scale_factor`, `cursor_norm`, `active_window_title`, `permissions_ok`, `missing_deps`.
  - Provide `capture_screen(draw_cursor=True, draw_grid=False, max_width=1280, max_height=720, quality=78)` returning `(jpeg_b64, meta_dict, grayscale_64x36_thumb)`.
  - Provide `norm_to_px(x_norm, y_norm)` clamping `0..1000` to primary monitor bounds.

### Step 1B: `desktop_control` Tool & Registry (`src/tools/desktop_tools.py`)
- **Supported Actions**:
  - `doctor`: Run pre-flight OS/display/permission diagnostics.
  - `screenshot`: Capture current desktop frame (`grid=False` by default, `region` optional zoom crop in `0..1000`).
  - `click` / `double_click` / `right_click`: Target `(x, y)` in `0..1000` with optional `button` / `modifiers`.
  - `move` / `drag`: Smooth short-duration move or drag `(x1, y1) -> (x2, y2)`.
  - `type`: Type text (using clipboard paste fallback for non-ASCII/Thai characters so Unicode never breaks!).
  - `key` / `hotkey`: Press single key or combo (e.g., `["ctrl", "l"]`, `["alt", "tab"]`).
  - `scroll`: Directional scroll (`dx`, `dy`) at `(x, y)`.
  - `wait`: Explicit settle wait (capped at `5000ms`).
  - `batch`: Execute up to `8` sub-steps sequentially with a `stop_checker` callback between every sub-step and automatic post-batch screenshot.
- **Registry Wiring**:
  - Add `"desktop_control"` to `HERMES_UNIFIED_TOOLS` and `CORE_PLUS_TOOLS` in `src/tools/registry.py` and `src/tools/registry_parts/constants.py`.
  - Gate availability via settings flag (`desktop_control.enabled`, default `False` on headless/cloud unless enabled) so non-desktop deployments stay clean.

### Step 1C: `react_loop.py` Multimodal Hook & Sliding Window (`src/agents/base_agent_parts/react_loop.py`, `src/memory/manager_parts/llm_message_builder.py`)
- **In `react_loop.py`**:
  - Intercept `_desktop_image_b64` from `desktop_control` tool output before serialization into `role: "tool"`.
  - Append the `_desktop_frame` `role: "user"` message containing `images` + compact telemetry (`step`, `cursor`, `active_window`, `diff_score`).
  - If `consecutive_zero_diff >= 2`, append a system/tool hint advising the agent to switch strategy (`Alt+Tab`, keyboard shortcut, `run_shell`, or ask user).
- **In `llm_message_builder.py`**:
  - Add `_prune_desktop_frame_images(messages, keep_latest=2)` before sending `messages` to the LLM provider.
  - Strip `"images"` from older `_desktop_frame` entries while preserving `"content"` text receipts.

### Step 1D: Safety Guardrails, Approval Gates & Kill Switch (`src/agents/execution_controller.py`)
- **Instant Kill Switch**:
  - `POST /api/execution/stop` immediately aborts any in-progress `desktop_control(action="batch")` between sub-steps.
  - Optional local OS failsafe: moving mouse to top-left corner `(0, 0)` or pressing `Ctrl+Alt+Shift+Esc` triggers `ctrl.stop()`.
- **Approval Gates (`ctrl.request_approval(...)`)**:
  - Require explicit user confirmation before:
    - Destructive hotkeys (`Ctrl+W`, `Alt+F4`, `Cmd+Q`, `Ctrl+Shift+Delete`).
    - Typing into detected password fields or terminal elevation (`sudo`, `rm -rf`).
    - Interacting with sensitive/non-whitelisted apps (banking, system security settings, password managers).
- **Rate & Step Limits**:
  - Max `8` sub-steps per `batch`; max `30` desktop turns per run without user check-in.

### Step 1E: Operational Skill (`skills/desktop_computer_use/SKILL.md`)
- Enforce **CLI-First Rule**: Always prefer `run_shell`, `read_file`, or `patch_file` over GUI when the task can be done via terminal or file edits.
- Enforce **Batching & Keyboard-First**: Use `batch` for `click + type + Enter` sequences; use `Ctrl+L`, `Ctrl+F`, `Alt+Tab` instead of hunting tiny icons.
- Enforce **2-Stall Rule**: If two consecutive frames show `diff < 0.01`, stop clicking and either try a keyboard shortcut, check `desktop_doctor()`, or ask the user.
- Enforce **Unicode/Thai Input Rule**: Use `desktop_control(action="type")` (which uses clipboard-paste for non-ASCII) rather than raw key-by-key typing.

### Step 1F: Optional Live WebRTC Screen Stream (`src/web/webrtc_voice_bridge.py` + Stage UI)
- Extend the existing `aiortc` bridge in `src/web/webrtc_voice_bridge.py` (which already manages `RTCPeerConnection` and `MediaStreamTrack`) with an optional `ScreenVideoTrack`:
  - Captures `1280x720` frames at adaptive FPS (`10-15 FPS` while AI is actively operating, dropping to `2 FPS` when idle).
  - Streams to a live preview card in the Stage panel with a prominent **"Stop AI / Take Over"** button wired to `POST /api/execution/stop`.
  - Gracefully degrades to static latest-frame thumbnail polling if `aiortc` / `av` is unavailable.

---

## 4. Potential Problems & Mitigation Matrix

| # | Potential Problem | Root Cause | Mitigation & Design Solution |
|---|---|---|---|
| 1 | **DPI / Retina / Multi-Monitor Coordinate Drift** | Logical cursor coordinates differ from physical screenshot pixels (`1.25x`, `1.5x`, `2.0x`), or secondary monitors shift `(0,0)`. | Lock capture & input to primary monitor bounds; query both logical and physical sizes in `desktop_doctor()`; normalize all AI coordinates on `0..1000` and draw the cursor crosshair on the captured image so drift is immediately visible. |
| 2 | **Linux Wayland Black Screen / Blocked Input** | `mss` and `pyautogui` rely on X11 APIs (`XGetImage`, `XTest`) which Wayland blocks for security. | Detect `WAYLAND_DISPLAY` in `desktop_os_adapter.py` and route to `grim` + `ydotool`; if `ydotoold` is not running, `desktop_doctor()` returns exact setup instructions instead of failing silently. |
| 3 | **Non-ASCII / Thai Text Typing Failure** | `pyautogui.write()` only supports US ASCII keycodes and drops or scrambles Thai/Unicode characters. | In `desktop_tools.py`, detect non-ASCII characters in `type` and automatically route through clipboard copy + `Ctrl+V` (`Cmd+V` on macOS), restoring the previous clipboard if needed. |
| 4 | **Vision Token Explosion & Slow Turns** | Sending raw `1080p`/`4K` PNGs every turn costs 5,000-15,000+ tokens per step and compounds across history. | Downscale to `1280x720` JPEG (q=78), use `batch` to cut round-trips by 3-5x, and enforce the `N = 2` Sliding Image Window in `llm_message_builder.py`. |
| 5 | **Base64 Leakage into `role: "tool"` / Memory** | Returning raw base64 inside standard tool output strings bloats `Work Scratchpad` and `role: "tool"`. | Pop `_desktop_image_b64` in `react_loop.py` before `add_message(role="tool")` and attach it exclusively to the `_desktop_frame` `role: "user"` message. |
| 6 | **Runaway Clicking / Infinite Visual Loops** | Model misclicks a button repeatedly when a dialog is unfocused or loading. | Compute `64x36` grayscale frame diff after every action; trigger stall warning after `2` zero-diff steps; enforce `batch` sub-step Kill Switch checks. |
| 7 | **User-AI Mouse Contention** | User moves the physical mouse while the AI is mid-batch, causing misclicks. | Display live Stage status + "AI Controlling Desktop" badge; check if cursor jumped unexpectedly between `batch` sub-steps and pause/yield immediately if user override is detected. |
| 8 | **Headless / Docker / CI Environments** | No active GUI session exists on cloud servers or CI runners. | `desktop_doctor()` detects missing `DISPLAY`/`WAYLAND_DISPLAY` cleanly; `desktop_control` remains disabled by default unless `desktop_control.enabled` is turned on. |

---

## 5. Verification & CI Compliance Plan

1. **Unit Tests (Mocked OS Adapter)**:
   - Coordinate normalization (`0..1000` <-> logical/physical pixels across `1080p`, `4K`, and `2x` scaling).
   - `batch` execution aborting immediately when `ExecutionController.is_stopped()` flips mid-batch.
   - Non-ASCII / Thai text routing through clipboard-paste path.
   - `react_loop.py` stripping `_desktop_image_b64` from `role: "tool"` and emitting `_desktop_frame` `role: "user"`.
   - `llm_message_builder.py` pruning `_desktop_frame` images older than `N = 2` frames while preserving text receipts.
   - Zero-diff stall detector triggering after `2` unchanged frames.
2. **CI Quality Gate (`python3 scripts/quality_gate.py`)**:
   - Pure English in all `docs/` and `skills/` files.
   - Silent-except count strictly `<= 135` (no bare `except Exception: pass`).
   - Zero `'gemini-2.5'` references in `src/`.

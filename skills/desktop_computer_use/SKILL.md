---
name: desktop_computer_use
description: Safe, token-efficient autonomous desktop GUI control using normalized 0..1000 coordinates, batched actions, and visual verification.
---

# Desktop Computer Use Operational Guide

Follow these rules whenever using `desktop_control`:

## 1. CLI-First Rule
- **Always prefer terminal/file tools (`run_shell`, `read_file_range`, `patch_file`, `create_file`)** over GUI interaction whenever a task can be completed via CLI, scripts, or APIs.
- Use `desktop_control` only when the user explicitly asks to interact with a desktop application, browser GUI, or visual interface.

## 2. Pre-Flight & `See -> Batch Act -> Verify`
1. If you have not checked the display environment yet, call `desktop_control(action="doctor")` first to verify `available: true`, OS, display server, and active window.
2. Start with `desktop_control(action="screenshot")` to observe the current screen and cursor crosshair on the `0..1000` grid.
3. Combine multi-step UI interactions into a single `batch` call (up to 8 steps) to minimize LLM round-trips:
   - Example: `[{"action": "click", "x": 320, "y": 480}, {"action": "type", "text": "hello", "press_enter": true}]`
4. `desktop_control` automatically captures a verification frame after `batch` or single actions (`capture_after=true` by default).

## 3. Keyboard-First Navigation
- Prefer reliable keyboard shortcuts (`["ctrl", "l"]` for browser URL bar, `["ctrl", "f"]` for find, `["alt", "tab"]` to switch windows) over clicking tiny toolbar icons.
- For Thai or Unicode text, `desktop_control(action="type", text="...")` automatically uses clipboard paste (`Ctrl+V` / `Cmd+V`).

## 4. 2-Stall Rule & Safety
- Watch `diff_score` and `stall_warning` in the tool output.
- If **2 consecutive actions** produce `diff_score < 0.008` (`stall_warning` triggered), **stop repeating the same click**: switch strategy (keyboard shortcut, `Alt+Tab`, `desktop_control(action="doctor")`, `run_shell`) or ask the user.
- Never attempt to bypass `ExecutionController` approval prompts for sensitive windows or destructive hotkeys.

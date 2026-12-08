"""Cross-platform OS & Display Server Adapter for Prisma Phase 1 Desktop Control.

Auto-detects Windows, macOS, Linux X11, Linux Wayland, or Headless environments,
normalizes coordinates on a 0..1000 virtual grid, downscales captures to 1280x720
JPEG with optional cursor crosshair + coordinate grid, and computes lightweight
64x36 grayscale thumbnails for perceptual diff / stall detection.
"""

from __future__ import annotations

import base64
import io
import logging
import os
import platform
import shutil
import site
import subprocess
import sys
import time
from typing import Any

logger = logging.getLogger("prisma.desktop_adapter")

_DESKTOP_PATHS_BRIDGED = False


def ensure_desktop_site_packages() -> list[str]:
    """Bridge user-space (~/.local/lib/pythonX.Y/site-packages) and system dist-packages
    into sys.path when Prisma runs inside an isolated .venv where desktop deps were
    installed via `pip install --user` or `apt`.
    """
    global _DESKTOP_PATHS_BRIDGED
    if _DESKTOP_PATHS_BRIDGED:
        return []
    _DESKTOP_PATHS_BRIDGED = True
    added: list[str] = []
    candidates: list[str] = []
    try:
        usp = site.getusersitepackages()
        if usp:
            candidates.append(str(usp))
    except Exception as exc:
        logger.debug("site.getusersitepackages() skipped: %s", exc)
    ver = f"python{sys.version_info.major}.{sys.version_info.minor}"
    candidates.extend([
        os.path.expanduser(f"~/.local/lib/{ver}/site-packages"),
        "/usr/lib/python3/dist-packages",
    ])
    for c in candidates:
        if c and os.path.isdir(c) and c not in sys.path:
            sys.path.append(c)
            added.append(c)
    return added


def detect_display_server() -> tuple[str, str]:
    """Return (os_name, display_server) where display_server is one of:
    'windows', 'macos', 'x11', 'wayland', 'headless'.
    """
    sys_name = platform.system().lower()
    if sys_name == "windows":
        return "windows", "windows"
    if sys_name == "darwin":
        return "macos", "macos"
    wayland = str(os.environ.get("WAYLAND_DISPLAY") or "").strip()
    x11 = str(os.environ.get("DISPLAY") or "").strip()
    if wayland:
        return "linux", "wayland"
    if x11:
        return "linux", "x11"
    return sys_name or "linux", "headless"


def clamp_norm(val: Any) -> int:
    """Clamp a 0..1000 normalized coordinate integer."""
    try:
        n = int(round(float(val)))
    except (TypeError, ValueError):
        return 0
    return max(0, min(1000, n))


def norm_to_px(x_norm: Any, y_norm: Any, width: int, height: int) -> tuple[int, int]:
    """Convert normalized 0..1000 coordinates to pixel coordinates within [0, width-1] x [0, height-1]."""
    w = max(1, int(width))
    h = max(1, int(height))
    xn = clamp_norm(x_norm)
    yn = clamp_norm(y_norm)
    px = min(w - 1, max(0, int(round((xn / 1000.0) * (w - 1)))))
    py = min(h - 1, max(0, int(round((yn / 1000.0) * (h - 1)))))
    return px, py


def px_to_norm(x_px: Any, y_px: Any, width: int, height: int) -> tuple[int, int]:
    """Convert pixel coordinates to normalized 0..1000 coordinates."""
    w = max(2, int(width))
    h = max(2, int(height))
    try:
        xp = float(x_px)
        yp = float(y_px)
    except (TypeError, ValueError):
        return 0, 0
    xn = clamp_norm((xp / float(w - 1)) * 1000.0)
    yn = clamp_norm((yp / float(h - 1)) * 1000.0)
    return xn, yn


def compute_frame_diff(prev_thumb: bytes | None, cur_thumb: bytes | None) -> float:
    """Compute normalized Mean Absolute Difference (0.0..1.0) between two 64x36 grayscale byte buffers."""
    if not prev_thumb or not cur_thumb or len(prev_thumb) != len(cur_thumb):
        return 1.0
    total = sum(abs(a - b) for a, b in zip(prev_thumb, cur_thumb))
    return round(total / (255.0 * len(cur_thumb)), 4)


class DesktopOSAdapter:
    """Hardware/OS abstraction for screen capture, cursor telemetry, and input injection."""

    def __init__(self) -> None:
        self._dpi_initialized = False

    def _ensure_windows_dpi_awareness(self) -> None:
        if self._dpi_initialized or platform.system().lower() != "windows":
            return
        self._dpi_initialized = True
        try:
            import ctypes
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception as exc:
            logger.debug("Windows SetProcessDPIAware skipped: %s", exc)

    def _get_logical_screen_size(self) -> tuple[int, int]:
        ensure_desktop_site_packages()
        os_name, disp = detect_display_server()
        if disp == "headless":
            return 0, 0
        self._ensure_windows_dpi_awareness()
        try:
            import pyautogui
            sz = pyautogui.size()
            return int(sz.width), int(sz.height)
        except Exception as exc:
            logger.debug("pyautogui.size() fallback: %s", exc)
        try:
            import mss
            with mss.mss() as sct:
                mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                return int(mon["width"]), int(mon["height"])
        except Exception as exc:
            logger.debug("mss size fallback failed: %s", exc)
        if os_name == "linux" and disp == "wayland" and shutil.which("wlr-randr"):
            try:
                out = subprocess.check_output(["wlr-randr"], text=True, timeout=2.0)
                for line in out.splitlines():
                    if "current" in line and "x" in line:
                        res = line.strip().split()[0].split("x")
                        if len(res) == 2:
                            return int(res[0]), int(res[1])
            except Exception as exc:
                logger.debug("wlr-randr query failed: %s", exc)
        return 1920, 1080

    def get_cursor_px(self) -> tuple[int, int]:
        _, disp = detect_display_server()
        if disp == "headless":
            return 0, 0
        try:
            import pyautogui
            pos = pyautogui.position()
            return int(pos.x), int(pos.y)
        except Exception as exc:
            logger.debug("get_cursor_px failed: %s", exc)
            return 0, 0

    def get_active_window_title(self) -> str:
        os_name, disp = detect_display_server()
        if disp == "headless":
            return ""
        if disp == "x11" and shutil.which("xdotool"):
            try:
                out = subprocess.check_output(
                    ["xdotool", "getactivewindow", "getwindowname"],
                    text=True,
                    timeout=1.0,
                    stderr=subprocess.DEVNULL,
                )
                return out.strip()[:120]
            except Exception as exc:
                logger.debug("xdotool window title failed: %s", exc)
        if os_name == "windows":
            try:
                import ctypes
                user32 = ctypes.windll.user32
                hwnd = user32.GetForegroundWindow()
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    return str(buf.value or "").strip()[:120]
            except Exception as exc:
                logger.debug("Windows GetForegroundWindow failed: %s", exc)
        if os_name == "macos" and shutil.which("osascript"):
            try:
                script = 'tell application "System Events" to get name of first application process whose frontmost is true'
                out = subprocess.check_output(["osascript", "-e", script], text=True, timeout=1.0)
                return out.strip()[:120]
            except Exception as exc:
                logger.debug("osascript window title failed: %s", exc)
        return ""

    def doctor(self) -> dict[str, Any]:
        """Run pre-flight OS, display server, dependency, and permission diagnostics."""
        ensure_desktop_site_packages()
        os_name, disp = detect_display_server()
        missing_deps: list[str] = []
        remediation: list[str] = []

        if disp == "headless":
            return {
                "available": False,
                "os": os_name,
                "display_server": "headless",
                "logical_size": [0, 0],
                "physical_size": [0, 0],
                "scale_factor": 1.0,
                "cursor_norm": [0, 0],
                "active_window": "",
                "missing_deps": [],
                "remediation": [
                    "No DISPLAY or WAYLAND_DISPLAY detected (headless environment).",
                    "Run inside a desktop session or start Xvfb (e.g. Xvfb :99 -screen 0 1280x720x24 & export DISPLAY=:99).",
                ],
            }

        has_pil = False
        try:
            import PIL  # noqa: F401
            has_pil = True
        except ImportError:
            missing_deps.append("Pillow")

        if disp == "wayland":
            if not shutil.which("grim"):
                missing_deps.append("grim")
            if not shutil.which("ydotool") and not shutil.which("wtype"):
                missing_deps.append("ydotool")
            if missing_deps:
                remediation.append("Install Wayland capture/input tools: sudo apt install grim ydotool")
        else:
            try:
                import mss  # noqa: F401
            except ImportError:
                missing_deps.append("mss")
            try:
                import pyautogui  # noqa: F401
            except ImportError:
                missing_deps.append("pyautogui")
            if missing_deps:
                remediation.append(f"Install into Prisma Python environment: {sys.executable} -m pip install {' '.join(missing_deps)}")

        w_log, h_log = self._get_logical_screen_size()
        w_phys, h_phys = w_log, h_log
        if disp != "wayland":
            try:
                import mss
                with mss.mss() as sct:
                    mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                    w_phys, h_phys = int(mon["width"]), int(mon["height"])
            except Exception as exc:
                logger.debug("mss physical size check failed: %s", exc)

        scale = round(w_phys / max(1, w_log), 2) if w_log > 0 else 1.0
        cx, cy = self.get_cursor_px()
        c_norm = list(px_to_norm(cx, cy, max(1, w_log), max(1, h_log)))

        return {
            "available": len(missing_deps) == 0 and has_pil,
            "python_executable": sys.executable,
            "os": os_name,
            "display_server": disp,
            "logical_size": [w_log, h_log],
            "physical_size": [w_phys, h_phys],
            "scale_factor": scale,
            "cursor_norm": c_norm,
            "active_window": self.get_active_window_title(),
            "missing_deps": missing_deps,
            "remediation": remediation,
        }

    def capture_screen(
        self,
        draw_cursor: bool = True,
        draw_grid: bool = False,
        max_width: int = 1280,
        max_height: int = 720,
        quality: int = 78,
        region: list[int] | None = None,
    ) -> tuple[str, dict[str, Any], bytes]:
        """Capture primary screen, downscale to <= max_width x max_height JPEG,
        optionally draw cursor crosshair & 0..1000 grid, and return (b64_jpeg, meta, thumb_64x36).
        """
        ensure_desktop_site_packages()
        _, disp = detect_display_server()
        if disp == "headless":
            raise RuntimeError("Headless environment: no DISPLAY or WAYLAND_DISPLAY available.")

        from PIL import Image, ImageDraw

        img = None
        if disp == "wayland":
            if not shutil.which("grim"):
                raise RuntimeError("Wayland capture requires 'grim' (sudo apt install grim).")
            raw_png = subprocess.check_output(["grim", "-t", "png", "-"], timeout=4.0)
            img = Image.open(io.BytesIO(raw_png)).convert("RGB")
        else:
            import mss
            with mss.mss() as sct:
                mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
                shot = sct.grab(mon)
                img = Image.frombytes("RGB", shot.size, shot.rgb)

        orig_w, orig_h = img.size
        log_w, log_h = self._get_logical_screen_size()
        if log_w <= 0:
            log_w, log_h = orig_w, orig_h

        if region and len(region) == 4:
            rx1, ry1 = norm_to_px(region[0], region[1], orig_w, orig_h)
            rx2, ry2 = norm_to_px(region[2], region[3], orig_w, orig_h)
            if rx2 > rx1 + 10 and ry2 > ry1 + 10:
                img = img.crop((rx1, ry1, rx2, ry2))

        img.thumbnail((max_width, max_height), Image.Resampling.LANCZOS)
        out_w, out_h = img.size

        if draw_grid:
            draw = ImageDraw.Draw(img)
            for step in range(100, 1000, 100):
                gx = int(round((step / 1000.0) * (out_w - 1)))
                gy = int(round((step / 1000.0) * (out_h - 1)))
                draw.line([(gx, 0), (gx, out_h)], fill=(0, 210, 255), width=1)
                draw.line([(0, gy), (out_w, gy)], fill=(0, 210, 255), width=1)

        cx_px, cy_px = self.get_cursor_px()
        cx_norm, cy_norm = px_to_norm(cx_px, cy_px, log_w, log_h)

        if draw_cursor and not region:
            draw = ImageDraw.Draw(img)
            mx = int(round((cx_norm / 1000.0) * (out_w - 1)))
            my = int(round((cy_norm / 1000.0) * (out_h - 1)))
            r = 10
            draw.ellipse([(mx - r, my - r), (mx + r, my + r)], outline=(255, 60, 60), width=2)
            draw.line([(mx - r - 4, my), (mx + r + 4, my)], fill=(255, 255, 0), width=2)
            draw.line([(mx, my - r - 4), (mx, my + r + 4)], fill=(255, 255, 0), width=2)

        thumb = img.convert("L").resize((64, 36), Image.Resampling.BILINEAR).tobytes()
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=max(40, min(95, int(quality))), optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")

        meta = {
            "width": out_w,
            "height": out_h,
            "logical_size": [log_w, log_h],
            "cursor_norm": [cx_norm, cy_norm],
            "active_window": self.get_active_window_title(),
        }
        return b64, meta, thumb

    def _paste_unicode(self, text: str) -> bool:
        """Copy text to clipboard and paste via Ctrl+V / Cmd+V for reliable Thai/Unicode input."""
        os_name, _ = detect_display_server()
        copied = False
        try:
            import pyperclip
            pyperclip.copy(text)
            copied = True
        except Exception as exc:
            logger.debug("pyperclip unavailable: %s", exc)

        if not copied and os_name == "linux":
            for cmd in (["xclip", "-selection", "clipboard"], ["xsel", "--clipboard", "--input"], ["wl-copy"]):
                if shutil.which(cmd[0]):
                    subprocess.run(cmd, input=text.encode("utf-8"), timeout=2.0, check=True)
                    copied = True
                    break
        elif not copied and os_name == "macos" and shutil.which("pbcopy"):
            subprocess.run(["pbcopy"], input=text.encode("utf-8"), timeout=2.0, check=True)
            copied = True

        if not copied:
            return False
        mod = "command" if os_name == "macos" else "ctrl"
        self.hotkey([mod, "v"])
        return True

    def move(self, x_norm: Any, y_norm: Any, duration: float = 0.08) -> tuple[int, int]:
        w, h = self._get_logical_screen_size()
        px, py = norm_to_px(x_norm, y_norm, w, h)
        _, disp = detect_display_server()
        if disp == "wayland" and shutil.which("ydotool"):
            subprocess.run(["ydotool", "mousemove", "--absolute", "-x", str(px), "-y", str(py)], timeout=2.0, check=True)
            return px, py
        import pyautogui
        pyautogui.moveTo(px, py, duration=max(0.0, min(1.0, float(duration))))
        return px, py

    def click(self, x_norm: Any, y_norm: Any, button: str = "left", clicks: int = 1) -> tuple[int, int]:
        w, h = self._get_logical_screen_size()
        px, py = norm_to_px(x_norm, y_norm, w, h)
        _, disp = detect_display_server()
        if disp == "wayland" and shutil.which("ydotool"):
            subprocess.run(["ydotool", "mousemove", "--absolute", "-x", str(px), "-y", str(py)], timeout=2.0, check=True)
            btn_code = "0xC0" if button == "left" else ("0xC1" if button == "right" else "0xC2")
            for _ in range(max(1, int(clicks))):
                subprocess.run(["ydotool", "click", btn_code], timeout=2.0, check=True)
            return px, py
        import pyautogui
        pyautogui.click(x=px, y=py, clicks=max(1, int(clicks)), button=button)
        return px, py

    def drag(self, x1_norm: Any, y1_norm: Any, x2_norm: Any, y2_norm: Any, duration: float = 0.2) -> tuple[int, int, int, int]:
        w, h = self._get_logical_screen_size()
        x1, y1 = norm_to_px(x1_norm, y1_norm, w, h)
        x2, y2 = norm_to_px(x2_norm, y2_norm, w, h)
        import pyautogui
        pyautogui.moveTo(x1, y1, duration=0.05)
        pyautogui.dragTo(x2, y2, duration=max(0.05, min(2.0, float(duration))), button="left")
        return x1, y1, x2, y2

    def type_text(self, text: str, press_enter: bool = False) -> str:
        s = str(text or "")
        is_ascii = all(ord(ch) < 128 for ch in s)
        if not is_ascii:
            if self._paste_unicode(s):
                if press_enter:
                    self.press_key("enter")
                return "clipboard_paste"
        _, disp = detect_display_server()
        if disp == "wayland" and shutil.which("wtype"):
            subprocess.run(["wtype", s], timeout=4.0, check=True)
            if press_enter:
                self.press_key("enter")
            return "wtype"
        import pyautogui
        pyautogui.write(s, interval=0.01)
        if press_enter:
            pyautogui.press("enter")
        return "pyautogui_write"

    def press_key(self, key: str) -> None:
        k = str(key or "").strip().lower()
        if not k:
            return
        import pyautogui
        pyautogui.press(k)

    def hotkey(self, keys: list[str]) -> None:
        cleaned = [str(k or "").strip().lower() for k in keys if str(k or "").strip()]
        if not cleaned:
            return
        import pyautogui
        pyautogui.hotkey(*cleaned)

    def scroll(self, clicks: int, x_norm: Any = None, y_norm: Any = None) -> None:
        import pyautogui
        if x_norm is not None and y_norm is not None:
            w, h = self._get_logical_screen_size()
            px, py = norm_to_px(x_norm, y_norm, w, h)
            pyautogui.scroll(int(clicks), x=px, y=py)
        else:
            pyautogui.scroll(int(clicks))

    def sleep_ms(self, ms: int) -> None:
        time.sleep(max(0.0, min(5.0, float(ms) / 1000.0)))

"""Modern Cross-OS Terminal UI (TUI) with Mouse Scrolling, Locked Dashboard, Live Hot-Reload, and Interactive Approval Modal.

Built on Textual (pure-Python, works on Windows Terminal, macOS, and Linux) with
automatic fallback to Rich CLI (src/main.py) if textual is not yet installed.
"""

from __future__ import annotations

import argparse
import sys
import threading
import time
from pathlib import Path
from typing import Any

from src.agents.orchestrator import Orchestrator
from src.config_loader import load_config
from src.hot_reload import HotReloadWatcher

PROJECT_ROOT = Path(__file__).resolve().parent.parent

try:
    from rich.markdown import Markdown
    from rich.panel import Panel
    from rich.text import Text
    from textual.app import App, ComposeResult
    from textual.binding import Binding
    from textual.containers import Horizontal, Vertical
    from textual.screen import ModalScreen
    from textual.widgets import Button, Footer, Header, Input, RichLog, Static

    TEXTUAL_AVAILABLE = True
except ImportError:
    TEXTUAL_AVAILABLE = False


# Canonical keyboard shortcuts (exported for tests & documentation)
TUI_KEYBINDINGS: list[tuple[str, str, str]] = [
    ("ctrl+l", "toggle_lock_dashboard", "Lock/Unlock Dashboard"),
    ("ctrl+p", "focus_plan", "Plan (/plan)"),
    ("ctrl+r", "run_todo_loop", "Run Loop"),
    ("ctrl+m", "show_repo_map", "Repo Map"),
    ("ctrl+t", "show_todo", "Todo"),
    ("ctrl+k", "compact_and_gc", "Compact+RAM"),
    ("ctrl+n", "new_session", "New Session"),
    ("f1", "show_help", "Help"),
    ("ctrl+q", "quit_app", "Save & Quit"),
]


PRISMA_SLASH_COMMANDS = (
    ("/plan <เป้าหมาย>", "วางแผนโปรเจกต์เป็นขั้นตอน Todo"),
    ("/run", "รัน Auto-Loop ทำงานตามรายการ Todo"),
    ("/profile [ชื่อ]", "ดูหรือสลับโปรไฟล์บอท"),
    ("/skills", "ดูรายการสกิลที่เปิดใช้งานของโปรไฟล์นี้"),
    ("/map", "ดูโครงสร้างไฟล์โปรเจกต์ (Repo Mind-Map)"),
    ("/todo", "ดูรายการงาน Todo ทั้งหมด"),
    ("/compact", "บีบอัดความจำและล้าง RAM"),
    ("/reload", "รีโหลด config.yaml ทันที"),
    ("/help", "ดูคีย์ลัดและคำสั่งทั้งหมด"),
    ("/quit", "บันทึก Session และออกจาก Prisma TUI"),
)

BRAILLE_SPINNER_FRAMES = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")


def _describe_tui_activity(event_type: str, message: str) -> str:
    """Convert raw orchestrator events into friendly Thai status text for the Prisma TUI spinner."""
    et = (event_type or "").strip().lower()
    msg = (message or "").strip()
    low = msg.lower()
    if et in ("tool_call", "tool"):
        if "read_file" in low or "read" in low:
            return f"กำลังเปิดอ่านไฟล์: {msg[:68]}"
        if "write_file" in low or "edit_file" in low or "replace" in low:
            return f"กำลังแก้ไข/เขียนไฟล์: {msg[:68]}"
        if "run_shell" in low or "shell" in low or "terminal" in low:
            return f"กำลังรันคำสั่งในเครื่อง: {msg[:68]}"
        if "search" in low or "grep" in low or "find" in low or "list_dir" in low:
            return f"กำลังค้นหาไฟล์และโค้ดในโปรเจกต์: {msg[:64]}"
        if "web" in low or "fetch" in low or "browse" in low:
            return f"กำลังค้นหาข้อมูลจากเว็บ: {msg[:66]}"
        if "skill" in low:
            return f"กำลังเรียกใช้งานสกิล: {msg[:68]}"
        if "cron" in low:
            return f"กำลังจัดการตารางงานอัตโนมัติ: {msg[:64]}"
        if "agent" in low:
            return f"กำลังประสานงานกับ Agent อื่น: {msg[:64]}"
        return f"กำลังใช้เครื่องมือ: {msg[:72]}"
    if et == "tool_result":
        return "ได้รับผลลัพธ์จากเครื่องมือแล้ว — กำลังวิเคราะห์และเรียบเรียงคำตอบ..."
    if msg:
        return msg[:80]
    return "กำลังคิดและประมวลผล..."

if TEXTUAL_AVAILABLE:

    class ApprovalModalScreen(ModalScreen[tuple[bool, bool]]):
        """Interactive 3-way approval modal (Allow Once / Allow Always / Deny) for Shell & External File Access."""

        CSS = """
        ApprovalModalScreen {
            align: center middle;
            background: rgba(0, 0, 0, 0.72);
        }
        #appr-dialog {
            width: 76;
            max-width: 92%;
            height: auto;
            background: #141418;
            border: heavy #f59e0b;
            padding: 1 2;
        }
        #appr-title {
            text-style: bold;
            color: #fbbf24;
            margin-bottom: 1;
        }
        #appr-target {
            background: #09090b;
            border: solid #27272a;
            padding: 1 1;
            margin-bottom: 1;
            color: #f4f4f5;
        }
        #appr-buttons {
            height: auto;
            align: right middle;
        }
        #appr-buttons Button {
            margin-left: 1;
        }
        """

        BINDINGS = [
            Binding("y", "allow_once", "Allow Once"),
            Binding("a", "allow_always", "Allow Always"),
            Binding("n", "deny", "Deny"),
            Binding("escape", "deny", "Deny"),
        ]

        def __init__(self, kind: str, target: str) -> None:
            super().__init__()
            self.kind = kind
            self.target = target

        def compose(self) -> ComposeResult:
            labels = {
                "shell": "⚠️ AI ขออนุมัติรันคำสั่ง Shell",
                "external_read": "⚠️ AI ขออนุมัติอ่านไฟล์/โฟลเดอร์นอก Workspace",
                "external_write": "⚠️ AI ขออนุมัติแก้ไข/สร้างไฟล์นอก Workspace",
            }
            with Vertical(id="appr-dialog"):
                yield Static(labels.get(self.kind, f"⚠️ AI ขออนุมัติ ({self.kind})"), id="appr-title")
                yield Static(self.target, id="appr-target")
                with Horizontal(id="appr-buttons"):
                    yield Button("✅ อนุญาตครั้งเดียว (Y)", variant="success", id="btn-allow-once")
                    yield Button("⚡ อนุญาตตลอด Session (A)", variant="primary", id="btn-allow-always")
                    yield Button("❌ ปฏิเสธ (N)", variant="error", id="btn-deny")

        def on_button_pressed(self, event: Button.Pressed) -> None:
            if event.button.id == "btn-allow-once":
                self.dismiss((True, False))
            elif event.button.id == "btn-allow-always":
                self.dismiss((True, True))
            else:
                self.dismiss((False, False))

        def action_allow_once(self) -> None:
            self.dismiss((True, False))

        def action_allow_always(self) -> None:
            self.dismiss((True, True))

        def action_deny(self) -> None:
            self.dismiss((False, False))




    class AgentTUIApp(App):
        """Full-screen Mouse-Scrollable TUI with Locked Dashboard, Live Hot-Reload & Interactive Approval Modal."""

        TITLE = "◈ Prisma TUI — Multi-Agent AI Core (v168)"
        CSS = """
        Screen {
            layout: vertical;
            background: #09090b;
            color: #f4f4f5;
        }
        #main-body {
            height: 1fr;
            layout: horizontal;
        }
        #dashboard-sidebar {
            width: 34;
            min-width: 28;
            background: #0f0f13;
            border-right: solid #27272a;
            padding: 1 1;
            overflow-y: auto;
        }
        #dashboard-sidebar.hidden {
            display: none;
        }
        .dash-card {
            background: #141418;
            border: round #27272a;
            padding: 1 1;
            margin-bottom: 1;
        }
        #chat-pane {
            width: 1fr;
            layout: vertical;
        }
        #status-strip {
            height: 2;
            background: #111118;
            border-bottom: solid #27272a;
            padding: 0 2;
            content-align: left middle;
            color: #38bdf8;
        }
        #thinking-strip {
            height: 2;
            background: #13131f;
            border-top: solid #6366f1;
            padding: 0 2;
            content-align: left middle;
            color: #c4b5fd;
        }
        #thinking-strip.hidden {
            display: none;
        }
        #slash-palette {
            height: auto;
            max-height: 11;
            background: #141724;
            border: round #6366f1;
            padding: 0 2;
            color: #e2e8f0;
            margin: 0 1;
        }
        #slash-palette.hidden {
            display: none;
        }
        #history-log {
            height: 1fr;
            background: #09090b;
            padding: 1 2;
            scrollbar-gutter: stable;
        }
        #prompt-input {
            dock: bottom;
            height: 3;
            border: tall #6366f1;
            background: #141418;
            color: #f4f4f5;
        }
        """

        BINDINGS = [Binding(key, action, desc) for key, action, desc in TUI_KEYBINDINGS]

        def __init__(
            self,
            workspace_root: str | Path,
            config_path: str | Path,
            llm_client: Any | None = None,
        ) -> None:
            super().__init__()
            self.workspace_root = Path(workspace_root).resolve()
            self.config_path = Path(config_path).resolve()
            self.config = load_config(self.config_path)
            self.dashboard_locked: bool = False
            self.recent_events: list[str] = []
            self._is_busy: bool = False
            self._busy_started_at: float = 0.0
            self._busy_status: str = ""
            self._spinner_idx: int = 0
            self._auto_approve_kinds: set[str] = {"shell"} if self.config.security.auto_approve_shell else set()

            self.orchestrator = Orchestrator(
                config=self.config,
                workspace_root=self.workspace_root,
                profiles_dir=PROJECT_ROOT / "profiles",
                skills_dir=PROJECT_ROOT / "skills",
                config_path=self.config_path,
                llm_client=llm_client,
                on_diff=self._on_diff,
                on_event=self._on_event,
                confirm_shell_fn=lambda cmd: self._request_tui_approval("shell", cmd),
                confirm_external_fn=lambda kind, target: self._request_tui_approval(kind, target),
                approve_plan_fn=lambda r, p: True,
            )
            self.hot_reloader = HotReloadWatcher(
                config_path=self.config_path,
                profiles_dir=PROJECT_ROOT / "profiles",
                skills_dir=PROJECT_ROOT / "skills",
            )

        def _request_tui_approval(self, kind: str, target: str) -> bool:
            """Show an interactive ApprovalModalScreen from a worker thread and wait for Allow Once / Always / Deny."""
            kind_key = (kind or "shell").strip().lower()
            if kind_key in self._auto_approve_kinds:
                return True
            if kind_key == "shell" and self.orchestrator.config.security.auto_approve_shell:
                return True

            done_ev = threading.Event()
            result_box: dict[str, Any] = {"approved": False, "always": False}

            def _on_dismiss(choice: tuple[bool, bool] | None) -> None:
                if choice:
                    result_box["approved"], result_box["always"] = bool(choice[0]), bool(choice[1])
                done_ev.set()

            def _push() -> None:
                self.push_screen(ApprovalModalScreen(kind_key, target), _on_dismiss)

            try:
                self.call_from_thread(_push)
                done_ev.wait(timeout=180.0)
            except Exception:
                return False

            if result_box["approved"] and result_box["always"]:
                self._auto_approve_kinds.add(kind_key)
            return bool(result_box["approved"])

        def compose(self) -> ComposeResult:
            yield Header(show_clock=True)
            with Horizontal(id="main-body"):
                with Vertical(id="dashboard-sidebar", classes="hidden"):
                    yield Static("", id="dash-system", classes="dash-card")
                    yield Static("", id="dash-todo", classes="dash-card")
                    yield Static("", id="dash-events", classes="dash-card")
                with Vertical(id="chat-pane"):
                    yield Static("", id="status-strip")
                    yield RichLog(id="history-log", wrap=True, highlight=True, markup=True)
                    yield Static("", id="slash-palette", classes="hidden")
                    yield Static("", id="thinking-strip", classes="hidden")
                    yield Input(
                        placeholder="พิมพ์คำสั่งถึง Prisma หรือ /plan, /run, /map, /todo, /reload ... (เลื่อนเมาส์ดูประวัติได้)",
                        id="prompt-input",
                    )
            yield Footer()

        def on_mount(self) -> None:
            if not (self.orchestrator.memory_dir / "repo_map.md").exists():
                self.orchestrator.refresh_repo_map()
            self._refresh_dashboard()
            self.set_interval(1.5, self._check_hot_reload)
            self.set_interval(0.12, self._tick_spinner)
            log = self.query_one("#history-log", RichLog)
            cfg = self.orchestrator.config
            log.write(
                Panel(
                    f"[bold cyan]Workspace:[/bold cyan] {self.workspace_root}\n"
                    f"[bold cyan]Model:[/bold cyan]     {cfg.models.orchestrator.display_name}\n"
                    f"[bold cyan]Tokens:[/bold cyan]    MaxReq={cfg.limits.max_request_tokens:,} · Auto@{int(round(cfg.limits.compact_threshold_ratio*100))}%\n"
                    f"[bold cyan]Session:[/bold cyan]   {self.orchestrator.get_active_session_id()}\n"
                    "[dim]⚡ Live Hot-Reload เปิดใช้งานอัตโนมัติ (แก้ config.yaml แล้วอัปเดตทันทีไม่ต้องปิดเปิดใหม่) · กด Ctrl+L ล็อก/ซ่อน Dashboard · กด F1 ดูคำสั่ง[/dim]",
                    title="◈ Prisma TUI v168",
                    border_style="bright_blue",
                )
            )
            self.query_one("#prompt-input", Input).focus()

        def _check_hot_reload(self) -> None:
            changed = self.hot_reloader.check_once()
            if "config" in changed:
                try:
                    self.config = self.orchestrator.reload_config_in_place(self.config_path)
                    if self.config.security.auto_approve_shell:
                        self._auto_approve_kinds.add("shell")
                    self._refresh_dashboard()
                    self._write_log(
                        f"[bold green]⚡ Hot-Reload:[/bold green] โหลด config.yaml ใหม่แล้ว "
                        f"(Model={self.config.models.orchestrator.model}, MaxReq={self.config.limits.max_request_tokens:,}, "
                        f"Auto@{int(round(self.config.limits.compact_threshold_ratio*100))}%)"
                    )
                except Exception:
                    pass
            elif "profiles" in changed or "skills" in changed:
                self._refresh_dashboard()

        def _on_diff(self, file_path: str, diff_text: str) -> None:
            styled = Text()
            adds, dels = 0, 0
            for line in diff_text.splitlines():
                if line.startswith("+") and not line.startswith("+++"):
                    adds += 1
                    styled.append(f" {line}\n", style="bold #34d399 on #0d2b1f")
                elif line.startswith("-") and not line.startswith("---"):
                    dels += 1
                    styled.append(f" {line}\n", style="bold #fb7185 on #33101a")
                elif line.startswith("@@"):
                    styled.append(f" {line}\n", style="bold #38bdf8 on #0f2236")
                elif line.startswith(("+++", "---")):
                    styled.append(f" {line}\n", style="bold dim")
                else:
                    styled.append(f" {line}\n", style="dim")
            title = f"Diff: {file_path}  [bold #34d399]+{adds}[/] [bold #fb7185]-{dels}[/]"
            self.call_from_thread(self._write_log, Panel(styled, title=title, border_style="bright_cyan"))

        def _set_busy(self, busy: bool, status: str = "") -> None:
            self._is_busy = busy
            if busy:
                self._busy_started_at = time.time()
                self._busy_status = status or "กำลังทำความเข้าใจคำสั่งและวางแผนขั้นตอน..."
                self._spinner_idx = 0
                try:
                    strip = self.query_one("#thinking-strip", Static)
                    strip.remove_class("hidden")
                    self._render_thinking_strip()
                except Exception:
                    pass
            else:
                self._busy_status = ""
                try:
                    strip = self.query_one("#thinking-strip", Static)
                    strip.add_class("hidden")
                    strip.update("")
                except Exception:
                    pass

        def _render_thinking_strip(self) -> None:
            if not self._is_busy:
                return
            frame = BRAILLE_SPINNER_FRAMES[self._spinner_idx % len(BRAILLE_SPINNER_FRAMES)]
            elapsed = max(0, int(time.time() - self._busy_started_at))
            try:
                self.query_one("#thinking-strip", Static).update(
                    f"[bold #38bdf8]{frame}[/] [bold #e4e4e7]{self._busy_status}[/]  [dim]({elapsed}s)[/]"
                )
            except Exception:
                pass

        def _tick_spinner(self) -> None:
            if not self._is_busy:
                return
            self._spinner_idx = (self._spinner_idx + 1) % len(BRAILLE_SPINNER_FRAMES)
            self._render_thinking_strip()

        def _on_event(self, event_type: str, message: str) -> None:
            self.recent_events.append(f"[{event_type}] {message}")
            if len(self.recent_events) > 12:
                self.recent_events[:] = self.recent_events[-12:]
            if self._is_busy:
                self._busy_status = _describe_tui_activity(event_type, message)
            try:
                self.call_from_thread(self._refresh_dashboard)
                if self._is_busy:
                    self.call_from_thread(self._render_thinking_strip)
            except Exception:
                pass

        def _write_log(self, renderable: Any) -> None:
            self.query_one("#history-log", RichLog).write(renderable)

        def _refresh_dashboard(self) -> None:
            cfg = self.orchestrator.config
            self.config = cfg
            usage = self.orchestrator.get_token_usage()
            ram = self.orchestrator.get_ram_stats()
            pct = min(100.0, usage["ratio"] * 100.0)
            auto_pct = int(round(cfg.limits.compact_threshold_ratio * 100))
            lock_tag = "🔒 LOCKED" if self.dashboard_locked else "🔓 UNLOCKED"

            prof_id = getattr(self.orchestrator, "active_profile", "default")
            self.query_one("#status-strip", Static).update(
                f" [bold #c4b5fd]◈ Prisma v168[/]  |  {lock_tag}  |  Profile: [bold #38bdf8]{prof_id}[/]  |  "
                f"Model: {cfg.models.orchestrator.model}  |  "
                f"Tokens: {usage['current_tokens']:,}/{usage.get('max_request_tokens', usage['max_tokens']):,} ({pct:.1f}%)  |  "
                f"RAM: {ram['rss_mb']} MB"
            )

            sm = (
                self.orchestrator.get_profile_skill_manager(prof_id)
                if hasattr(self.orchestrator, "get_profile_skill_manager")
                else self.orchestrator.skill_manager
            )
            skills = [s.name for s in sm.discover(include_disabled=False)]
            self.query_one("#dash-system", Static).update(
                "[bold cyan]SYSTEM DASHBOARD[/bold cyan]\n"
                f"Model: [green]{cfg.models.orchestrator.model}[/green]\n"
                f"Provider: {cfg.models.orchestrator.provider}\n"
                f"MaxReq: {cfg.limits.max_request_tokens:,} (Auto@{auto_pct}%)\n"
                f"RAM: {ram['rss_mb']} / {ram['max_ram_mb']} MB\n"
                f"Skills: {', '.join(skills) or '-'}"
            )

            todo = self.orchestrator.get_todo_data()
            tasks = todo.get("tasks", [])
            if tasks:
                icons = {"done": "[green]✓[/green]", "in_progress": "[yellow]~[/yellow]", "in_review": "[cyan]?[/cyan]", "blocked": "[red]![/red]", "pending": "[dim]·[/dim]"}
                t_lines = ["[bold magenta]TODO LIST[/bold magenta]"]
                for t in tasks[:10]:
                    ic = icons.get(t.get("status", "pending"), "·")
                    t_lines.append(f"{ic} {t['id']}: {t['title'][:22]}")
                self.query_one("#dash-todo", Static).update("\n".join(t_lines))
            else:
                self.query_one("#dash-todo", Static).update("[bold magenta]TODO LIST[/bold magenta]\n[dim]ยังไม่มี Task (กด Ctrl+P)[/dim]")

            ev_text = "\n".join(self.recent_events[-6:]) if self.recent_events else "[dim]ยังไม่มีกิจกรรม[/dim]"
            self.query_one("#dash-events", Static).update(f"[bold blue]LIVE LOGS[/bold blue]\n{ev_text}")

        # --- Keyboard Shortcut Actions ---

        def action_toggle_lock_dashboard(self) -> None:
            sidebar = self.query_one("#dashboard-sidebar")
            self.dashboard_locked = not self.dashboard_locked
            sidebar.set_class(not self.dashboard_locked, "hidden")
            self._refresh_dashboard()

        def action_focus_plan(self) -> None:
            inp = self.query_one("#prompt-input", Input)
            inp.value = "/plan "
            inp.cursor_position = len(inp.value)
            inp.focus()

        def action_run_todo_loop(self) -> None:
            self._write_log("[bold yellow]▶ กำลังรัน Deterministic Auto-Loop ในพื้นหลัง...[/bold yellow]")
            self.run_worker(self._worker_run_loop, thread=True)

        def _worker_run_loop(self) -> None:
            self.call_from_thread(self._set_busy, True, "กำลังรัน Auto-Loop ทำงานตามรายการ Todo...")
            try:
                res = self.orchestrator.run_todo_loop(auto_approve=True)
                self.call_from_thread(self._write_log, Panel(res["message"], title=f"◈ Prisma Auto-Loop ({res['status']})", border_style="green"))
            finally:
                self.call_from_thread(self._set_busy, False)
                self.call_from_thread(self._refresh_dashboard)

        def action_show_repo_map(self) -> None:
            rm = self.orchestrator.refresh_repo_map()
            self._write_log(Panel(Markdown(rm), title="Repository Mind-Map", border_style="green"))

        def action_show_todo(self) -> None:
            data = self.orchestrator.get_todo_data()
            tasks = data.get("tasks", [])
            if not tasks:
                self._write_log("[dim]ยังไม่มีรายการงานใน todo_list.json[/dim]")
                return
            lines = [f"- [{t['status']}] **{t['id']}** {t['title']} ({t.get('notes', '')})" for t in tasks]
            self._write_log(Panel(Markdown("\n".join(lines)), title="Todo List", border_style="cyan"))

        def action_compact_and_gc(self) -> None:
            res = self.orchestrator.cleanup_memory(force_compact=True)
            self._write_log(
                f"[yellow]🧹 Compact + RAM GC: {res['rss_before_mb']} MB -> {res['rss_after_mb']} MB (compacted={res['compacted']})[/yellow]"
            )
            self._refresh_dashboard()

        def action_new_session(self) -> None:
            sess = self.orchestrator.new_session("TUI Session")
            self._write_log(f"[green]+ สร้าง Session ใหม่: {sess['id']}[/green]")
            self._refresh_dashboard()

        def action_show_help(self) -> None:
            self._write_log(
                Panel(
                    "[bold]คีย์ลัด (Keyboard Shortcuts):[/bold]\n"
                    "  Ctrl+L — ล็อก/ซ่อน Dashboard ด้านซ้าย\n"
                    "  Ctrl+P — วางแผนงานใหม่ (/plan)\n"
                    "  Ctrl+R — รัน Auto-Loop (/run)\n"
                    "  Ctrl+M — รีเฟรชและดู Repo Mind-Map (/map)\n"
                    "  Ctrl+T — ดูรายการ Todo (/todo)\n"
                    "  Ctrl+K — บีบอัด Context + ล้าง RAM\n"
                    "  Ctrl+N — สร้าง Session ใหม่\n"
                    "  Ctrl+Q — บันทึก Session และออก\n\n"
                    "[bold]คำสั่งพิเศษ:[/bold] /reload (รีโหลด config.yaml ทันที — ปกติรีโหลดอัตโนมัติทุก 1.5 วิอยู่แล้ว)\n"
                    "[bold]การเลื่อนดูประวัติ:[/bold] ใช้ลูกกลิ้งเมาส์, แถบ Scrollbar, หรือปุ่ม PageUp / PageDown",
                    title="TUI Help",
                    border_style="blue",
                )
            )

        def action_quit_app(self) -> None:
            self.orchestrator.save_session()
            self.exit()

        def on_input_changed(self, event: Input.Changed) -> None:
            val = (event.value or "").strip()
            try:
                pal = self.query_one("#slash-palette", Static)
            except Exception:
                return
            if not val.startswith("/"):
                pal.add_class("hidden")
                pal.update("")
                return
            q = val.lower()
            matches = [c for c in PRISMA_SLASH_COMMANDS if c[0].lower().startswith(q) or q in c[0].lower() or q[1:] in c[1].lower()]
            if not matches:
                pal.add_class("hidden")
                pal.update("")
                return
            lines = ["[bold #38bdf8]◈ Slash Commands[/] [dim](พิมพ์ต่อแล้วกด Enter)[/]"]
            for cmd, desc in matches[:7]:
                lines.append(f"  [bold #c4b5fd]{cmd:<18}[/] [dim]{desc}[/]")
            pal.remove_class("hidden")
            pal.update("\n".join(lines))

        async def on_input_submitted(self, event: Input.Submitted) -> None:
            text = event.value.strip()
            event.input.value = ""
            try:
                self.query_one("#slash-palette", Static).add_class("hidden")
            except Exception:
                pass
            if not text:
                return
            if text == "/skills":
                prof_id = getattr(self.orchestrator, "active_profile", "default")
                sm = self.orchestrator.get_profile_skill_manager(prof_id) if hasattr(self.orchestrator, "get_profile_skill_manager") else self.orchestrator.skill_manager
                items = sm.discover(include_disabled=True)
                lines = [f"- `{'ON' if s.enabled else 'OFF'}` **{s.name}** — {s.description}" for s in items]
                self._write_log(Panel(Markdown("\n".join(lines) or "ยังไม่มีสกิลในโปรไฟล์นี้"), title=f"◈ Skills (@{prof_id})", border_style="cyan"))
                return
            if text == "/profile" or text.startswith("/profile "):
                target = text[8:].strip()
                if not target:
                    profs = [p.name for p in self.orchestrator.profile_manager.list_profiles()] if hasattr(self.orchestrator, "profile_manager") else [getattr(self.orchestrator, "active_profile", "default")]
                    self._write_log(Panel(f"โปรไฟล์ปัจจุบัน: [bold cyan]@{getattr(self.orchestrator, 'active_profile', 'default')}[/]\nทั้งหมด: {', '.join('@'+p for p in profs)}\n[dim]พิมพ์ /profile <ชื่อ> เพื่อสลับทันที[/dim]", title="◈ Profiles", border_style="magenta"))
                else:
                    try:
                        self.orchestrator.switch_profile(target)
                        self._refresh_dashboard()
                        self._write_log(f"[bold green]✓ สลับไปยังโปรไฟล์ @{target} แล้ว[/bold green]")
                    except Exception as exc:
                        self._write_log(f"[bold red]สลับโปรไฟล์ไม่สำเร็จ:[/bold red] {exc}")
                return
            if text in ("/exit", "/quit"):
                self.action_quit_app()
                return
            if text == "/reload":
                self.config = self.orchestrator.reload_config_in_place(self.config_path)
                self._refresh_dashboard()
                self._write_log("[bold green]⚡ รีโหลด config.yaml สำเร็จแล้ว[/bold green]")
                return
            if text == "/map":
                self.action_show_repo_map()
                return
            if text == "/todo":
                self.action_show_todo()
                return
            if text == "/compact":
                self.action_compact_and_gc()
                return
            if text == "/run":
                self.action_run_todo_loop()
                return
            if text == "/help":
                self.action_show_help()
                return
            if text.startswith("/plan "):
                goal = text[6:].strip()
                self._write_log(f"[bold green]You >[/bold green] /plan {goal}")
                self.run_worker(lambda: self._worker_plan(goal), thread=True)
                return

            self._write_log(f"[bold green]You >[/bold green] {text}")
            self.run_worker(lambda: self._worker_chat(text), thread=True)

        def _worker_plan(self, goal: str) -> None:
            self.call_from_thread(self._set_busy, True, "กำลังวิเคราะห์เป้าหมายและวางแผนขั้นตอนการทำงาน...")
            try:
                reply = self.orchestrator.plan_project(goal)
                self.call_from_thread(self._write_log, Panel(Markdown(reply), title="◈ Prisma Planner", border_style="cyan"))
            except Exception as exc:
                self.call_from_thread(self._write_log, f"[bold red]Error:[/bold red] {exc}")
            finally:
                self.call_from_thread(self._set_busy, False)
                self.call_from_thread(self._refresh_dashboard)

        def _worker_chat(self, text: str) -> None:
            self.call_from_thread(self._set_busy, True, "กำลังทำความเข้าใจคำสั่งและเตรียมคำตอบ...")
            try:
                reply = self.orchestrator.handle_user_message(text)
                self.call_from_thread(self._write_log, Panel(Markdown(reply), title="◈ Prisma", border_style="magenta"))
            except Exception as exc:
                self.call_from_thread(self._write_log, f"[bold red]Error:[/bold red] {exc}")
            finally:
                self.call_from_thread(self._set_busy, False)
                self.call_from_thread(self._refresh_dashboard)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Prisma — Multi-Agent AI Core TUI (v168)")
    parser.add_argument("--workspace", type=str, default=".")
    parser.add_argument("--config", type=str, default=str(PROJECT_ROOT / "config.yaml"))
    args = parser.parse_args(argv)

    if not TEXTUAL_AVAILABLE:
        print("ยังไม่ได้ติดตั้ง 'textual' (กำลังสลับไปโหมด Rich CLI ชั่วคราว — ติดตั้งด้วย: pip install textual)")
        from src.main import main as cli_main
        return cli_main(["--workspace", args.workspace, "--config", args.config])

    app = AgentTUIApp(workspace_root=args.workspace, config_path=args.config)
    app.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())

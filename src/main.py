"""Rich CLI entry point with Diff Viewer, Token Bar, Auto-Loop, Skills, Sessions, and Multi-Model Switching."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from src.agents.orchestrator import Orchestrator
from src.config_loader import load_config

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def render_diff_panel(console: Console, file_path: str, diff_text: str) -> None:
    """Display a color-coded green/red unified diff panel whenever patch_file runs."""
    styled = Text()
    for line in diff_text.splitlines():
        if line.startswith("+++") or line.startswith("---"):
            styled.append(line + "\n", style="bold cyan")
        elif line.startswith("@@"):
            styled.append(line + "\n", style="bold magenta")
        elif line.startswith("+"):
            styled.append(line + "\n", style="bold green")
        elif line.startswith("-"):
            styled.append(line + "\n", style="bold red")
        else:
            styled.append(line + "\n", style="dim")
    console.print(Panel(styled, title=f"Diff: {file_path}", border_style="yellow"))


def render_token_status_bar(console: Console, usage: dict, session_id: str = "") -> None:
    """Render a compact token usage bar + active session ID."""
    current = usage["current_tokens"]
    maximum = usage["max_tokens"]
    pct = min(100.0, usage["ratio"] * 100.0)
    filled = int(pct / 5)
    bar = "█" * filled + "░" * (20 - filled)
    color = "green" if pct < 50 else ("yellow" if pct < 70 else "red")
    sess_tag = f"  [dim]| Session: {session_id}[/dim]" if session_id else ""
    console.print(
        f"[{color}]Tokens: [{bar}] {current:,} / {maximum:,} ({pct:.1f}%)[/{color}]{sess_tag}"
    )


def render_todo_table(console: Console, data: dict) -> None:
    tasks = data.get("tasks", [])
    goal = data.get("project_goal") or "(Not set)"
    table = Table(title=f"Todo List — {goal}", show_lines=True)
    table.add_column("ID", style="bold cyan", no_wrap=True)
    table.add_column("Phase", style="magenta")
    table.add_column("Title", style="white")
    table.add_column("Role", style="blue")
    table.add_column("Status", no_wrap=True)
    table.add_column("Depends On", style="dim")
    table.add_column("Retries", justify="right")
    table.add_column("Notes", style="dim")

    status_styles = {
        "pending": "dim white",
        "in_progress": "bold yellow",
        "in_review": "bold cyan",
        "blocked": "bold red",
        "done": "bold green",
    }

    if not tasks:
        console.print(Panel("ยังไม่มีรายการงานใน todo_list.json", title="Todo List"))
        return

    for t in tasks:
        st = t.get("status", "pending")
        st_style = status_styles.get(st, "white")
        deps = ", ".join(t.get("depends_on") or []) or "-"
        table.add_row(
            str(t.get("id", "")),
            str(t.get("phase", "")),
            str(t.get("title", "")),
            str(t.get("assigned_to", "coder")),
            f"[{st_style}]{st}[/{st_style}]",
            deps,
            str(t.get("retry_count", 0)),
            str(t.get("notes", "")),
        )
    console.print(table)


def render_skills_table(console: Console, orchestrator: Orchestrator) -> None:
    skills = orchestrator.skill_manager.discover(include_disabled=True)
    if not skills:
        console.print(Panel("ยังไม่มีสกิลในโฟลเดอร์ skills/", title="Skills"))
        return
    table = Table(title="Transparent Skills (skills/*/SKILL.md)", show_lines=True)
    table.add_column("Name", style="bold cyan", no_wrap=True)
    table.add_column("Status", no_wrap=True)
    table.add_column("Allowed Roles", style="magenta")
    table.add_column("Description", style="white")
    for sk in skills:
        st = "[bold green]enabled[/bold green]" if sk.enabled else "[dim red]disabled[/dim red]"
        table.add_row(sk.name, st, ", ".join(sk.allowed_roles), sk.description)
    console.print(table)


def render_sessions_table(console: Console, orchestrator: Orchestrator) -> None:
    sessions = orchestrator.list_sessions()
    active_id = orchestrator.get_active_session_id()
    if not sessions:
        console.print(Panel("ยังไม่มี Session ที่บันทึกไว้", title="Sessions"))
        return
    table = Table(title="Saved Sessions (workspace_memory/sessions/)", show_lines=True)
    table.add_column("Active", justify="center", no_wrap=True)
    table.add_column("Session ID", style="bold cyan", no_wrap=True)
    table.add_column("Title", style="white")
    table.add_column("Messages", justify="right")
    table.add_column("Updated At", style="dim")
    for s in sessions:
        marker = "[bold green]*[/bold green]" if s["id"] == active_id else ""
        table.add_row(
            marker,
            s["id"],
            str(s.get("title", "")),
            str(s.get("message_count", 0)),
            str(s.get("updated_at", "")),
        )
    console.print(table)


def render_models_table(console: Console, orchestrator: Orchestrator) -> None:
    """Display active provider, protocol type, and model for every agent role."""
    table = Table(title="Multi-Provider Model Routing", show_lines=True)
    table.add_column("Agent Role", style="bold cyan", no_wrap=True)
    table.add_column("Provider", style="magenta")
    table.add_column("Adapter Type", style="yellow")
    table.add_column("Model", style="bold green")
    table.add_column("Native Tools", justify="center")

    for role in ("orchestrator", "architect", "coder", "qa_reviewer", "compressor"):
        rm = orchestrator.config.models.for_role(role)
        prov = orchestrator.config.get_provider(rm.provider)
        table.add_row(
            role,
            rm.provider,
            prov.type,
            rm.model,
            "Yes" if rm.supports_tools else "Fallback JSON",
        )
    console.print(table)


def handle_slash_command(command: str, orchestrator: Orchestrator, console: Console) -> bool:
    """Handle all CLI slash commands. Returns False to exit."""
    raw = command.strip()
    parts = raw.split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd in ("/exit", "/quit"):
        orchestrator.save_session()
        console.print("[dim]บันทึก Session และออกจากโปรแกรมแล้ว[/dim]")
        return False
    if cmd == "/help":
        console.print(
            Panel(
                "/plan <โจทย์>                     — วางแผนงานและสร้าง roadmap.md + todo_list.json\n"
                "/run                              — รัน Deterministic Auto-Loop ไล่ทำทีละ Task จนจบ\n"
                "/map                              — รีเฟรชและแสดง Repo Mind-Map\n"
                "/roadmap                          — แสดงแผนงานใหญ่ (roadmap.md)\n"
                "/todo                             — แสดงตาราง Todo List ปัจจุบัน\n"
                "/compact                          — สั่งบีบอัด Context (L1) ทันที\n"
                "/models                           — แสดงตาราง Provider และโมเดลของแต่ละ Agent\n"
                "/model <role> <provider:model>    — สลับโมเดล/Provider ของ Agent ทันที (เช่น /model coder ollama:qwen2.5-coder)\n"
                "/skills                           — แสดงรายการสกิลทั้งหมดใน skills/\n"
                "/skill use <name>                 — โหลดสกิลเข้าบริบทของ Session ปัจจุบัน\n"
                "/skill enable|disable <name>      — เปิดหรือปิดใช้งานสกิล\n"
                "/skill create <name> <desc>       — สร้างไฟล์แม่แบบ skills/<name>/SKILL.md ใหม่\n"
                "/sessions                         — แสดงรายการ Session ที่บันทึกไว้ทั้งหมด\n"
                "/session new [title]              — สร้าง Session ใหม่\n"
                "/session resume <id>              — กลับมาทำต่อจาก Session เดิม\n"
                "/session save                     — บันทึก Session ปัจจุบันทันที\n"
                "/exit                             — บันทึกและออกจากโปรแกรม",
                title="CLI Commands",
                border_style="blue",
            )
        )
        return True
    if cmd == "/models":
        render_models_table(console, orchestrator)
        return True
    if cmd == "/model":
        sub = arg.split(maxsplit=1)
        if len(sub) < 2:
            console.print("[yellow]วิธีใช้: /model <role> <provider:model> (เช่น /model coder anthropic:claude-sonnet-4-20250514)[/yellow]")
            return True
        console.print(orchestrator.set_role_model(sub[0], sub[1]))
        render_models_table(console, orchestrator)
        return True
    if cmd == "/plan":
        if not arg:
            console.print("[yellow]วิธีใช้: /plan <ระบุเป้าหมายหรืองานที่ต้องการวางแผน>[/yellow]")
            return True
        reply = orchestrator.plan_project(arg)
        console.print(Panel(Markdown(reply), title="Planner Summary", border_style="cyan"))
        render_todo_table(console, orchestrator.get_todo_data())
        return True
    if cmd == "/run":
        result = orchestrator.run_todo_loop()
        border = "green" if result["status"] == "ALL_DONE" else ("red" if result["status"] == "BLOCKED" else "yellow")
        console.print(Panel(result["message"], title=f"Auto-Loop Result ({result['status']})", border_style=border))
        render_todo_table(console, orchestrator.get_todo_data())
        return True
    if cmd == "/map":
        repo_map = orchestrator.refresh_repo_map()
        console.print(Panel(Markdown(repo_map), title="Repository Mind-Map", border_style="green"))
        return True
    if cmd == "/roadmap":
        roadmap = orchestrator.get_roadmap()
        console.print(Panel(Markdown(roadmap), title="Roadmap", border_style="cyan"))
        return True
    if cmd == "/todo":
        render_todo_table(console, orchestrator.get_todo_data())
        return True
    if cmd == "/compact":
        did_compact, usage = orchestrator.force_compact()
        msg = "บีบอัด Context เรียบร้อยแล้ว" if did_compact else "จำนวนข้อความใน L1 ยังน้อยเกินกว่าจะบีบอัด"
        console.print(f"[yellow]{msg}[/yellow]")
        render_token_status_bar(console, usage, orchestrator.get_active_session_id())
        return True

    if cmd == "/skills":
        render_skills_table(console, orchestrator)
        return True
    if cmd == "/skill":
        sub = arg.split(maxsplit=2)
        if not sub:
            render_skills_table(console, orchestrator)
            return True
        action = sub[0].lower()
        if action == "use" and len(sub) >= 2:
            console.print(orchestrator.use_skill(sub[1]))
            return True
        if action == "enable" and len(sub) >= 2:
            console.print(orchestrator.skill_manager.set_enabled(sub[1], True))
            return True
        if action == "disable" and len(sub) >= 2:
            console.print(orchestrator.skill_manager.set_enabled(sub[1], False))
            return True
        if action == "create" and len(sub) >= 2:
            desc = sub[2] if len(sub) >= 3 else "Custom project skill"
            console.print(orchestrator.skill_manager.create_skill(sub[1], desc))
            return True
        console.print("[yellow]วิธีใช้: /skill use|enable|disable|create <name> [description][/yellow]")
        return True

    if cmd == "/sessions":
        render_sessions_table(console, orchestrator)
        return True
    if cmd == "/session":
        sub = arg.split(maxsplit=1)
        if not sub or sub[0].lower() == "list":
            render_sessions_table(console, orchestrator)
            return True
        action = sub[0].lower()
        rest = sub[1].strip() if len(sub) > 1 else ""
        if action == "new":
            sess = orchestrator.new_session(title=rest or "New Session")
            console.print(f"[green]สร้าง Session ใหม่แล้ว: {sess['id']} ({sess['title']})[/green]")
            return True
        if action == "resume" and rest:
            try:
                sess = orchestrator.resume_session(rest)
                console.print(
                    f"[green]กู้คืน Session {sess['id']} ({sess['title']}) — โหลด {sess.get('message_count', 0)} ข้อความ[/green]"
                )
            except FileNotFoundError as exc:
                console.print(f"[red]{exc}[/red]")
            return True
        if action == "save":
            sess = orchestrator.save_session()
            console.print(f"[green]บันทึก Session {sess['id']} เรียบร้อยแล้ว[/green]")
            return True
        console.print("[yellow]วิธีใช้: /session list | new [title] | resume <id> | save[/yellow]")
        return True

    console.print(f"[red]ไม่รู้จักคำสั่ง '{command}' (พิมพ์ /help เพื่อดูคำสั่งทั้งหมด)[/red]")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Transparent Multi-Agent Coding Tool (Zero Black-Box Architecture)"
    )
    parser.add_argument(
        "--workspace",
        type=str,
        default=".",
        help="Path to the target repository workspace (default: current directory)",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=str(PROJECT_ROOT / "config.yaml"),
        help="Path to config.yaml",
    )
    args = parser.parse_args(argv)

    console = Console()
    config = load_config(args.config)
    workspace_root = Path(args.workspace).resolve()
    profiles_dir = PROJECT_ROOT / "profiles"
    skills_dir = PROJECT_ROOT / "skills"

    def on_diff(file_path: str, diff_text: str) -> None:
        render_diff_panel(console, file_path, diff_text)

    def on_event(event_type: str, message: str) -> None:
        style_map = {
            "loop": "bold bright_green",
            "delegate": "bold magenta",
            "delegate_done": "magenta",
            "tool_call": "dim cyan",
            "tool_result": "dim green",
            "compact": "bold yellow",
            "flush": "bold blue",
        }
        console.print(f"[{style_map.get(event_type, 'dim')}]{message}[/]")

    def confirm_shell(command: str) -> bool:
        console.print(Panel(command, title="Shell Confirmation Required", border_style="red"))
        ans = console.input("[bold yellow]Allow running command? [y/N]: [/bold yellow]")
        return ans.strip().lower() in ("y", "yes")

    def approve_plan(roadmap_text: str, task_plan_text: str) -> bool:
        if roadmap_text:
            console.print(Panel(Markdown(roadmap_text), title="Roadmap Preview", border_style="cyan"))
        console.print(Panel(Markdown(task_plan_text), title="Task Plan Preview", border_style="green"))
        ans = console.input("[bold yellow]Approve Roadmap & Todo Plan? [y/N]: [/bold yellow]")
        return ans.strip().lower() in ("y", "yes")

    orchestrator = Orchestrator(
        config=config,
        workspace_root=workspace_root,
        profiles_dir=profiles_dir,
        skills_dir=skills_dir,
        on_diff=on_diff,
        on_event=on_event,
        confirm_shell_fn=confirm_shell,
        approve_plan_fn=approve_plan,
    )

    console.print(
        Panel(
            f"[bold]Workspace:[/bold] {workspace_root}\n"
            f"[bold]Session:[/bold]   {orchestrator.get_active_session_id()}\n"
            f"[bold]Models:[/bold]    Orchestrator={config.models.orchestrator.display_name} | "
            f"Coder={config.models.coder.display_name} | Compressor={config.models.compressor.display_name}\n"
            f"[dim]คำสั่งลัด: /plan, /run, /models, /model, /skills, /sessions, /map, /todo, /compact, /help, /exit[/dim]",
            title="Zero Black-Box Multi-Agent Coding Tool",
            border_style="bright_blue",
        )
    )

    if not (orchestrator.memory_dir / "repo_map.md").exists():
        orchestrator.refresh_repo_map()
        console.print("[dim]สร้าง workspace_memory/repo_map.md เริ่มต้นเรียบร้อยแล้ว[/dim]")

    while True:
        render_token_status_bar(
            console, orchestrator.get_token_usage(), orchestrator.get_active_session_id()
        )
        try:
            user_input = console.input("[bold green]You > [/bold green]").strip()
        except (EOFError, KeyboardInterrupt):
            orchestrator.save_session()
            console.print("\n[dim]บันทึก Session และออกจากโปรแกรมแล้ว[/dim]")
            break

        if not user_input:
            continue

        if user_input.startswith("/"):
            if not handle_slash_command(user_input, orchestrator, console):
                break
            continue

        try:
            reply = orchestrator.handle_user_message(user_input)
            console.print(Panel(Markdown(reply), title="Orchestrator", border_style="blue"))
        except Exception as exc:
            console.print(f"[bold red]Error:[/bold red] {exc}")

    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Clean, Rock-Solid Standard ReAct Agent Loop (v39): Hard Per-Tool Watchdog Timeout, Auto-Retry, Loop Guard & Zero Hangs."""
from __future__ import annotations
import json
import re
import threading
import time
from typing import Any, Callable
from src.agents.execution_controller import ExecutionController
from src.config_loader import AppConfig
from src.llm_client import LLMClient, ToolCall
from src.memory.compressor import truncate_tool_output
from src.memory.memory_manager import MemoryManager
from src.tools.registry import ToolRegistry
DEFAULT_TOOL_TIMEOUT_SECONDS = 35.0
SHELL_TOOL_TIMEOUT_SECONDS = 65.0
FLOW_DIRECTIVES: dict[str, str] = {
    "chat": (
        "<!-- ACTIVE FLOW: CHAT (คุยทั่วไป — รวดเร็ว เป็นธรรมชาติ) -->\n"
        "โหมดคุยทั่วไป: ตอบกลับอย่างเป็นธรรมชาติ กระชับ และรวดเร็ว "
        "หากต้องใช้เครื่องมือ ค้นเว็บ หรือเขียนโค้ดสามารถลงมือทำได้ทันทีโดยไม่ต้องวางแผนยืดยาว"
    ),
    "coding": (
        "<!-- ACTIVE FLOW: CODING (เขียนโค้ดคุณภาพสูง — อ่านก่อนแก้ + ตรวจหลังแก้) -->\n"
        "โหมดเขียนโค้ด: ปฏิบัติตามขั้นตอนวิศวกรซอฟต์แวร์อย่างเคร่งครัด:\n"
        "1. สำรวจโครงสร้างและอ่านไฟล์โค้ดจริงก่อนแก้ไขทุกครั้ง (ห้ามเดา)\n"
        "2. แก้ไขแบบเจาะจงจุด (Minimal Diff) ไม่ทิ้งโค้ดค้างหรือไฟล์พัง\n"
        "3. รันเทสต์หรือตรวจ Syntax ยืนยันว่าใช้งานได้จริงก่อนตอบสรุปให้ผู้ใช้"
    ),
    "plan": (
        "<!-- ACTIVE FLOW: PLAN & EXECUTE (วิเคราะห์ วางแผน และลงมือทำอย่างเป็นระบบ) -->\n"
        "โหมดวิเคราะห์ วางแผน และทำงาน:\n"
        "1. วิเคราะห์โจทย์ เป้าหมาย เงื่อนไข และจุดเสี่ยงให้รอบด้านก่อน\n"
        "2. วางแผนแตกขั้นตอนการทำงานอย่างชัดเจนเป็นลำดับ\n"
        "3. ลงมือทำทีละขั้นอย่างเป็นระบบ ตรวจสอบผลลัพธ์แต่ละขั้น แล้วสรุปภาพรวมเมื่อจบงาน"
    ),
}
ACTION_FIRST_DIRECTIVE: str = (
    "<!-- ACTION-FIRST & ANTI-PREAMBLE RULE (v122 — Claude Code Style) -->\n"
    "กฎการเรียกเครื่องมือ (สำคัญมาก):\n"
    "1. ห้ามตอบรับ เกริ่นนำ ขอเวลา หรือสัญญาว่าจะทำ (เช่น 'รับทราบครับ ขอเวลาสำรวจสักครู่', 'เดี๋ยวเช็กให้') แล้วจบเทิร์นโดยไม่แนบ tool_calls เด็ดขาด — หากต้องใช้เครื่องมือ ให้เรียก tool_calls ทันทีในรอบแรกเลย\n"
    "2. แยกสิทธิ์ Read vs Write ชัดเจน: เครื่องมือสายอ่าน/สำรวจ (list_directory, find_files, read_file_range, search_code, get_repo_map, web_search ฯลฯ) ให้ลงมือเรียกทันทีโดยไม่ต้องขออนุญาตก่อน แม้ผู้ใช้จะสั่งว่า 'ยังไม่ต้องแก้' หรือ 'ต้องถามก่อนแก้' (กฎห้ามแก้หมายถึงห้ามแก้/ลบไฟล์ ไม่ใช่ห้ามอ่าน)\n"
    "3. เฉพาะการแก้ไข/ลบไฟล์ หรือรันคำสั่งที่มีผลเปลี่ยนแปลงระบบเท่านั้น ที่ต้องรอคำสั่งหรือการอนุมัติจากผู้ใช้\n"
    "4. วินัยการแก้ปัญหาเมื่อ Build/รันคำสั่งพัง (ห้ามวนลูปซ้ำเดิม): หากคำสั่ง build/compile/test พังด้วย error เดิม 2 รอบ ห้ามรันคำสั่งเดิมซ้ำอีก ให้หยุดวิเคราะห์ต้นเหตุจริงและเปลี่ยนแนวทาง (เช่น Path มีภาษาไทย/อักขระพิเศษให้ย้ายไป build ใน /tmp, แคช/โฟลเดอร์ android เก่าค้างให้ลบสร้างใหม่, ปิด incremental build, หรือโหลด Skill ที่เกี่ยวข้อง) หากลองเปลี่ยนแนวทางแล้วยังไม่ผ่านให้สรุป Error จริงให้ผู้ใช้ทันที\n"
    "5. ห้ามเดาหรือมโนข้อมูลจริงเด็ดขาด (Anti-Hallucination): สำหรับคำถามเรื่องสภาพอากาศ อุณหภูมิ ตำบล/อำเภอ/จังหวัด สถานที่ ราคา ข่าว หรือข้อเท็จจริงภายนอกที่เปลี่ยนแปลงได้ ต้องเรียก `get_weather` หรือ `web_search` เพื่อดึงข้อมูลจริงก่อนตอบเสมอ ห้ามเดาตัวเลขหรือปฏิเสธว่าไม่มีสถานที่นั้นโดยไม่ได้ค้นหาก่อน"
)
_OUTPUT_FAILURE_PATTERNS = (
    re.compile(r"execution failed for task\s+'[^']+'[^\n]*", re.IGNORECASE),
    re.compile(r"changes are not tracked[^\n]*", re.IGNORECASE),
    re.compile(r"gradle task\s+\S+\s+failed[^\n]*", re.IGNORECASE),
    re.compile(r"build failed[^\n]*", re.IGNORECASE),
    re.compile(r"(?:modulenotfounderror|importerror|syntaxerror|nameerror|typeerror|valueerror|filenotfounderror):[^\n]*", re.IGNORECASE),
    re.compile(r"command not found[^\n]*", re.IGNORECASE),
    re.compile(r"permission denied[^\n]*", re.IGNORECASE),
    re.compile(r"fatal:[^\n]*", re.IGNORECASE),
)

from src.agents.base_agent_parts.models import normalize_flow_mode, _extract_output_error_signature, _parse_loose_tool_args, _extract_leaked_text_tool_calls
from src.agents.base_agent_parts.tool_executor import BaseAgentMixin01
from src.agents.base_agent_parts.retry_and_scratchpad import BaseAgentMixin02
from src.agents.base_agent_parts.react_loop import BaseAgentMixin03
from src.agents.base_agent_parts.reply_formatter import BaseAgentMixin04


class BaseAgent(BaseAgentMixin01, BaseAgentMixin02, BaseAgentMixin03, BaseAgentMixin04):
    """Simple, reliable, zero-hang Native ReAct Agent loop (Claude Code / Cursor style)."""

    def __init__(
        self,
        role: str,
        config: AppConfig,
        llm_client: LLMClient,
        memory_manager: MemoryManager,
        tool_registry: ToolRegistry,
        delegation_depth: int = 0,
        on_event: Callable[[str, str], None] | None = None,
        controller: ExecutionController | None = None,
    ) -> None:
        self.role = role
        self.config = config
        self.llm_client = llm_client
        self.memory = memory_manager
        self.registry = tool_registry
        self.delegation_depth = delegation_depth
        self.on_event = on_event
        self.controller = controller

        self.last_tool_traces: list[dict[str, Any]] = []
        self.last_run_had_errors: bool = False
        self.last_run_was_steered: bool = False
        self.last_run_stopped: bool = False


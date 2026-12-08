"""Sub-Layer 3C: Idempotent L3 Persistent Knowledge Graph bound to [Source_Message_ID | Timestamp | State_Hash]."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.memory.bm25 import rank_bm25


class KnowledgeGraphManager:
    """Persistent entity-relation knowledge store with strict idempotency via Source_Message_ID + State_Hash."""

    def __init__(self, workspace_memory_dir: str | Path) -> None:
        self.memory_dir = Path(workspace_memory_dir).resolve()
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.json_path = self.memory_dir / "knowledge_graph.json"
        self.md_path = self.memory_dir / "knowledge_graph.md"

    @staticmethod
    def _now_iso() -> str:
        return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")

    @staticmethod
    def compute_state_hash(entity: str, kind: str, content: str) -> str:
        raw = f"{entity.strip().lower()}|{kind.strip().lower()}|{content.strip()}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def load(self) -> dict[str, Any]:
        if not self.json_path.exists():
            return {"nodes": [], "indexed_message_ids": []}
        try:
            data = json.loads(self.json_path.read_text(encoding="utf-8"))
            data.setdefault("nodes", [])
            data.setdefault("indexed_message_ids", [])
            return data
        except json.JSONDecodeError:
            return {"nodes": [], "indexed_message_ids": []}

    def _save_and_render(self, data: dict[str, Any]) -> None:
        self.json_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        lines = [
            "# L3 Persistent Knowledge Graph",
            f"- Nodes: {len(data['nodes'])} | Indexed Message IDs: {len(data['indexed_message_ids'])}",
            "",
        ]
        for n in data["nodes"][-40:]:
            rels = ", ".join(f"{r.get('type','rel')}->{r.get('target','')}" for r in (n.get("relations") or []))
            rel_str = f" | Relations: {rels}" if rels else ""
            lines.append(
                f"- **[{n['kind']}] {n['entity']}**: {n['content']}"
                f" `[{n.get('source_message_id','-')} | {n.get('timestamp','')} | {n.get('state_hash','')}]`{rel_str}"
            )
        self.md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def upsert_node(
        self,
        entity: str,
        kind: str,
        content: str,
        source_message_id: str = "",
        relations: list[dict[str, str]] | None = None,
    ) -> str:
        """Idempotently store a memory node. Duplicate (source_message_id, state_hash) pairs are skipped."""
        ent = (entity or "").strip()
        knd = (kind or "decision").strip().lower()
        txt = (content or "").strip()
        if not ent or not txt:
            return "ERROR: entity and content must not be empty."

        msg_id = (source_message_id or "").strip() or f"evt_{secrets.token_hex(3)}"
        state_hash = self.compute_state_hash(ent, knd, txt)
        data = self.load()

        # Idempotency check: skip if exact same state_hash OR same (source_message_id + entity) already exists
        for existing in data["nodes"]:
            if existing.get("state_hash") == state_hash:
                return f"SKIPPED_IDEMPOTENT: Node '{ent}' already indexed (state_hash={state_hash})."
            if source_message_id and existing.get("source_message_id") == msg_id and existing.get("entity", "").lower() == ent.lower():
                return f"SKIPPED_IDEMPOTENT: Source_Message_ID '{msg_id}' for '{ent}' already indexed."

        node = {
            "id": f"kg_{secrets.token_hex(3)}",
            "entity": ent,
            "kind": knd,
            "content": txt[:1000],
            "relations": list(relations or []),
            "source_message_id": msg_id,
            "timestamp": self._now_iso(),
            "state_hash": state_hash,
        }
        data["nodes"].append(node)
        if msg_id not in data["indexed_message_ids"]:
            data["indexed_message_ids"].append(msg_id)
        self._save_and_render(data)
        return f"OK: Indexed L3 Knowledge Node '{ent}' ({knd}) [{msg_id} | {state_hash}]."

    def query(self, query: str = "", kind: str = "", limit: int = 20) -> list[dict[str, Any]]:
        data = self.load()
        q = (query or "").strip()
        k = (kind or "").strip().lower()
        cap = max(1, min(int(limit or 20), 50))
        pool = [n for n in reversed(data["nodes"]) if not k or n.get("kind", "").lower() == k]
        if not q:
            return pool[:cap]
        ranked = rank_bm25(
            q,
            pool,
            text_fn=lambda n: f"{n.get('entity', '')} {n.get('kind', '')} {n.get('content', '')}",
            limit=cap,
        )
        return [item for _, item in ranked]

    def query_text(self, query: str = "", kind: str = "", limit: int = 15) -> str:
        nodes = self.query(query=query, kind=kind, limit=limit)
        if not nodes:
            return "(ไม่พบข้อมูลใน L3 Knowledge Graph ที่ตรงเงื่อนไข)"
        return json.dumps(nodes, ensure_ascii=False, indent=2)

    def render_prompt_summary(self, max_chars: int = 2200) -> str:
        if not self.md_path.exists():
            return ""
        txt = self.md_path.read_text(encoding="utf-8", errors="replace").strip()
        return txt[-max_chars:]

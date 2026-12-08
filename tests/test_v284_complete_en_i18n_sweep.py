import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class TestV284CompleteEnI18nSweep(unittest.TestCase):
    def test_phrases_en_covers_all_reported_thai_ui_strings(self):
        phrases = json.loads((ROOT / "src/web/static/i18n/phrases-en.json").read_text(encoding="utf-8"))
        required = [
            "โฟลเดอร์แยกอิสระ:",
            "ช่องทาง:",
            "· ประสานงานข้ามโปรไฟล์ได้ผ่าน",
            "● เชื่อมต่อแล้ว",
            "● ปิดใช้งาน",
            "อัปเดตแบบปลอดภัย",
            "(ยังไม่มี Verification Log)",
            "(ยังไม่มี Execution Log)",
            "คิวยังว่าง — กด \"+ ใส่คิวถัดไป\" เพื่อวางแผนคำสั่งล่วงหน้า",
            "แก้คำผิด & ไวยากรณ์",
            "คงน้ำเสียงเดิม แก้คำพิมพ์ผิด/ตกหล่น",
            "เรียบเรียงใหม่ให้ชัดเจน",
            "จัดรูปประโยคให้อ่านลื่น กระชับ",
            "แปลงเป็น Prompt ระดับโปร",
            "เพิ่มโครงสร้างและเงื่อนไขให้ AI ตอบตรงจุด",
            "ใช้ข้อความนี้",
            "เลือกใช้ได้ทั้ง Built-in ในตัว Prisma, ตัวเสริมแยก tunnel_hub.py (ไม่ดับตอนรีสตาร์ท Prisma), หรือ Tunnel/โดเมนเดิมที่มีอยู่แล้ว — พร้อม Reverse Proxy กระจาย /proxy/<ชื่อแอป> ไปยังบริการอื่นที่ไม่เกี่ยวข้องบนเครื่องได้ไม่จำกัด",
        ]
        for k in required:
            self.assertIn(k, phrases, f"Missing EN phrase for: {k}")
            self.assertTrue(phrases[k].strip(), f"Empty EN translation for: {k}")

    def test_i18n_engine_dynamic_patterns_and_data_prisma_tip(self):
        src = (ROOT / "src/web/static/js/core/prisma-i18n.js").read_text(encoding="utf-8")
        self.assertIn("data-prisma-tip", src)
        self.assertIn("Step $1 / $2", src)
        self.assertIn("$1 channel(s)", src)
        self.assertIn("$1 · No Token set", src)
        self.assertIn("Original: $1", src)
        self.assertIn("Daily $1", src)

    def test_tooltip_dedupes_info_icons_and_3d_studio_reads_parent_i18n(self):
        tip_js = (ROOT / "src/web/static/js/components/ui/ui-tooltip.js").read_text(encoding="utf-8")
        self.assertIn("_attachOrMergeTip", tip_js)
        self.assertIn("_trTip", tip_js)

        studio_js = (ROOT / "src/web/static/js/prisma-3d-studio.js").read_text(encoding="utf-8")
        self.assertIn("_getI18n3d", studio_js)
        self.assertIn("window.parent.PrismaI18n", studio_js)


if __name__ == "__main__":
    unittest.main()

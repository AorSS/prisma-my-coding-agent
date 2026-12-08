import json
import unittest
from pathlib import Path

from src.memory.session_manager import SessionManager

ROOT = Path(__file__).resolve().parent.parent


class TestV289SearchModalUpdateI18nAndLocaleSummary(unittest.TestCase):
    def test_update_progress_bar_translates_labels_and_message_counts(self):
        cu = (ROOT / "src/web/static/js/views/cloud-update-view.js").read_text(encoding="utf-8")
        self.assertIn("PrismaI18n.translateText(label)", cu)

        i18n = (ROOT / "src/web/static/js/core/prisma-i18n.js").read_text(encoding="utf-8")
        self.assertIn("$1 · $2 message(s)", i18n)
        self.assertIn("Updated to $1 — restarting...", i18n)

        phrases = json.loads((ROOT / "src/web/static/i18n/phrases-en.json").read_text(encoding="utf-8"))
        self.assertIn("กำลังเชื่อมต่อและดาวน์โหลดไฟล์จาก Cloud...", phrases)
        self.assertIn("กำลังสำรองข้อมูลและอัปเดตโค้ด...", phrases)

    def test_search_modal_and_backup_card_decluttered(self):
        dd = (ROOT / "src/web/static/partials/drawer-and-dialogs.html").read_text(encoding="utf-8")
        self.assertIn('id="topGlobalSearchModal"', dd)
        self.assertIn("tb-gs-modal-dialog", dd)

        sm = (ROOT / "src/web/static/partials/modals/settings-modal.html").read_text(encoding="utf-8")
        self.assertIn("ระบบสำรองข้อมูลออนไลน์ (Online Hot Backup)", sm)
        self.assertIn('style="display:none"', sm)

    def test_locale_aware_room_title_and_summary_for_new_summaries(self):
        msgs = [
            {"role": "user", "content": "Help me design a REST API"},
            {"role": "assistant", "content": "Here is the REST API design with FastAPI."},
        ]
        _, sum_en = SessionManager.build_fallback_title_and_summary(msgs, locale="en")
        self.assertIn("Latest topic:", sum_en)
        self.assertIn("Summary:", sum_en)
        self.assertNotIn("หัวข้อล่าสุด", sum_en)

        _, sum_th = SessionManager.build_fallback_title_and_summary(msgs, locale="th")
        self.assertIn("หัวข้อล่าสุด:", sum_th)

        ctl = (ROOT / "src/web/context_parts/controllers_and_reload.py").read_text(encoding="utf-8")
        self.assertIn("Write a concise 3-7 word chat room title in {lang_name}", ctl)
        self.assertIn("locale=ui_locale", ctl)

        srv = (ROOT / "src/web/server.py").read_text(encoding="utf-8")
        self.assertIn("X-Prisma-Locale", srv)


if __name__ == "__main__":
    unittest.main()

import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestV277BeginnerFirstSettingsAndNoRoleSwap(unittest.TestCase):
    def _read(self, rel_path: str) -> str:
        with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
            return f.read()

    def test_role_hot_swap_removed_and_backend_group_at_bottom(self):
        sm = self._read("src/web/static/partials/modals/settings-modal.html")
        self.assertNotIn("smMountRoleSwap", sm)
        self.assertNotIn("สลับโมเดลเฉพาะบทบาท", sm)
        self.assertIn('id="smBackendGroup"', sm)
        self.assertIn("ระบบหลังบ้าน", sm)
        # Backend group must appear below profile items in sidebar
        self.assertLess(sm.index('data-sm-pane="profiles"'), sm.index('id="smBackendGroup"'))

    def test_profile_first_scope_defaults_to_prisma_and_core_at_bottom(self):
        mv = self._read("src/web/static/partials/settings/pane-models-voice.html")
        self.assertIn("โปรไฟล์:", mv)
        self.assertLess(mv.index('value="prisma"'), mv.index('value="__core__"'))
        self.assertIn("ระบบหลังบ้าน (ค่าเริ่มต้นระบบ)", mv)
        self.assertIn("บันทึกและเริ่มใช้งานทันที", mv)

        sync = self._read("src/web/static/js/prisma-state-sync.js")
        # In prisma-state-sync.js, profiles are appended BEFORE __core__
        idx_prof = sync.index("profilesCache.map(p => `<option value=")
        idx_core = sync.index("ระบบหลังบ้าน (ค่าเริ่มต้นระบบ)")
        self.assertLess(idx_prof, idx_core)


if __name__ == "__main__":
    unittest.main()

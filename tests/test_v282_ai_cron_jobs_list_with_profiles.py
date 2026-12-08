import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestV282AiCronJobsListWithProfiles(unittest.TestCase):
    def _read(self, rel_path: str) -> str:
        with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
            return f.read()

    def test_autostart_pane_has_all_cron_jobs_list_with_profile_filter(self):
        sm_html = self._read("src/web/static/partials/modals/settings-modal.html")
        self.assertIn('id="allCronJobsCard"', sm_html)
        self.assertIn('id="allCronProfileFilter"', sm_html)
        self.assertIn('id="allCronJobsList"', sm_html)

        sm_js = self._read("src/web/static/js/components/settings-modal.js")
        self.assertIn("loadAllCronJobsList()", sm_js)

    def test_cron_cards_render_profile_badge_and_actions(self):
        psc = self._read("src/web/static/js/views/profiles-skills-config-view.js")
        self.assertIn("async function loadAllCronJobsList()", psc)
        self.assertIn("function _renderCronJobCardsHtml(", psc)
        self.assertIn("cron-job-card", psc)
        self.assertIn("@${escapeHtml(pid)}", psc)


if __name__ == "__main__":
    unittest.main()

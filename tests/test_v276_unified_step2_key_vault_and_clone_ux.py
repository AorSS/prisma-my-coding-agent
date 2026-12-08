import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestV276UnifiedStep2KeyVaultAndCloneUX(unittest.TestCase):
    def _read(self, rel_path: str) -> str:
        with open(os.path.join(ROOT, rel_path), "r", encoding="utf-8") as f:
            return f.read()

    def test_step2_has_add_key_button_and_no_duplicate_vault_form(self):
        mv = self._read("src/web/static/partials/settings/pane-models-voice.html")
        self.assertIn('id="btnAddKeyFromStep2"', mv)
        self.assertIn("addCurrentKeyFromStep2()", mv)
        # Duplicate add-key form removed from kvVaultAcc
        self.assertNotIn('id="kvNewName"', mv)
        self.assertNotIn('id="kvNewApiKey"', mv)
        # Provider context filter buttons exist
        self.assertIn('id="kvProviderContextBadge"', mv)
        self.assertIn("setKvProviderFilter(true)", mv)
        self.assertIn("setKvProviderFilter(false)", mv)
        # Clone profile bar is usable in Easy Mode too (not hidden by cfg-adv-only)
        self.assertNotIn('id="cloneProfileBar" class="card cfg-adv-only"', mv)
        self.assertIn('id="cloneTargetBadge"', mv)

    def test_saved_models_card_has_inline_model_clone_and_modal_order(self):
        ou = self._read("src/web/static/partials/settings/pane-ops-updates.html")
        self.assertIn('id="savedModelsCloneRow"', ou)
        self.assertIn('id="savedModelsCloneSrc"', ou)
        self.assertIn("cloneModelsOnlyFromProfile()", ou)

        sm_html = self._read("src/web/static/partials/modals/settings-modal.html")
        self.assertIn('id="smMountKeyRouting"', sm_html)
        self.assertLess(sm_html.index('id="smMountSavedModels"'), sm_html.index('id="smMountKeyRouting"'))

        init_js = self._read("src/web/static/js/views/stage-3d-sync-and-modal-init.js")
        self.assertIn("move(document.getElementById('kvVaultAcc'), 'smMountKeyRouting')", init_js)

    def test_clone_profile_works_from_core_scope_and_provider_sync_wired(self):
        sm_js = self._read("src/web/static/js/views/saved-models-and-quota-view.js")
        self.assertIn("function _getEffectiveCloneTarget()", sm_js)
        self.assertIn("async function cloneModelsOnlyFromProfile()", sm_js)
        self.assertIn("async function addCurrentKeyFromStep2()", sm_js)
        self.assertIn("window.syncKeyVaultToCurrentProvider", sm_js)
        self.assertIn("function onSwapRoleOrProviderChange()", sm_js)


if __name__ == "__main__":
    unittest.main()

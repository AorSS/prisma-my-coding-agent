import subprocess
import sys
import unittest
from pathlib import Path

from scripts import bootstrap

ROOT = Path(__file__).resolve().parent.parent


class TestV294OneClickBootstrapWebRtcAndDoctor(unittest.TestCase):
    def test_cross_platform_launchers_and_webrtc_requirements_exist(self):
        req_w = (ROOT / "requirements/webrtc.txt").read_text(encoding="utf-8")
        self.assertIn("aiortc", req_w)
        self.assertIn("av>=", req_w)
        self.assertIn("numpy>=", req_w)

        win = (ROOT / "start_windows.bat").read_text(encoding="utf-8")
        self.assertIn("winget install", win)
        self.assertIn("scripts\\bootstrap.py --open", win)

        sh = (ROOT / "start_mac_linux.sh").read_text(encoding="utf-8")
        self.assertIn("scripts/bootstrap.py --open", sh)
        self.assertIn("brew install python@3.12", sh)

        mac = (ROOT / "Start_Prisma_Mac.command").read_text(encoding="utf-8")
        self.assertIn("./start_mac_linux.sh", mac)

        linux_dt = (ROOT / "Start_Prisma_Linux.desktop").read_text(encoding="utf-8")
        self.assertIn("[Desktop Entry]", linux_dt)
        self.assertIn("./start_mac_linux.sh", linux_dt)

    def test_preflight_doctor_runs_cleanly_and_reports_webrtc_status(self):
        report = bootstrap.run_preflight_checks(ROOT, host="127.0.0.1", preferred_port=8765)
        self.assertTrue(report["ok"])
        for key in ("python", "config", "storage", "core", "webrtc", "port"):
            self.assertIn(key, report["checks"])
        self.assertTrue(report["checks"]["webrtc"].get("optional"))

        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts/bootstrap.py"), "--doctor"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        self.assertIn("Prisma Preflight Doctor", proc.stdout)
        self.assertIn("webrtc", proc.stdout)


if __name__ == "__main__":
    unittest.main()

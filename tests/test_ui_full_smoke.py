"""Headless smoke test of the full (Phase 2) web UI, ui/app_full.py (Streamlit AppTest): every page renders
without exceptions against the live PostgreSQL database.

Run (services up):  python -m unittest tests.test_ui_smoke -v
"""
import unittest
from pathlib import Path

from logetl import spec

APP = str(Path(__file__).resolve().parent.parent / "ui" / "app_full.py")


class UISmoke(unittest.TestCase):
    def _page(self, page: str, **params):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_file(APP, default_timeout=120)
        at.query_params["page"] = page
        for k, v in params.items():
            at.query_params[k] = str(v)
        at.run()
        self.assertFalse(at.exception, f"{page}: {[e.value for e in at.exception]}")
        return at

    def test_run_page(self):
        at = self._page("Run")
        radio = next(r for r in at.radio if r.label.startswith("Execution pipeline"))
        self.assertEqual(len(radio.options), len(spec.PIPELINES))     # exactly-one selector
        self.assertEqual(radio.value, spec.PIPELINES[0])
        self.assertEqual(at.button[0].label, "Run ETL")

    def test_reports_page(self):
        at = self._page("Reports")
        self.assertTrue(any("Run " in h.value for h in at.subheader) or at.info, "report or info expected")

    def test_compare_page(self):
        self._page("Compare")

    def test_services_page(self):
        at = self._page("Services")
        self.assertGreaterEqual(len(at.dataframe), 1)


if __name__ == "__main__":
    unittest.main()

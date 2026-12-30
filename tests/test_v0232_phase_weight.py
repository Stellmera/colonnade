import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")


class PhaseWeightV0232Test(unittest.TestCase):
    def test_sidebar_phase_is_tinted_pill_with_dot(self):
        self.assertIn(".r-phase{display:inline-flex;align-items:center;gap:5px;height:20px;padding:0 7px;border:1px solid var(--ph-bd);border-radius:6px;background:var(--ph-bg);color:var(--ph-fg);font-family:inherit;font-size:11px;font-weight:600;", HTML)
        self.assertIn('<button type="button" class="r-phase ${ui.cls}" data-phase-btn="${esc(r.key)}" title="${esc(ui.label)}：${esc(ui.desc)}。点击切换状态"><span class="ph-dot ${ui.cls}"></span>${esc(ui.label)}</button>', HTML)
        self.assertNotIn('.r-phase{border:0;background:transparent;padding:0 2px;', HTML)

    def test_phase_tokens_and_chip_state_variants(self):
        for key in ("kickoff", "sprint", "wrap", "maintain", "rest", "sealed"):
            self.assertIn(f'.chip.phase-chip[data-ph="{key}"]', HTML)
        self.assertIn(".ph-sprint{--ph-bg:var(--sand-soft);--ph-fg:var(--sand-ink);", HTML)
        self.assertIn(".ph-wrap{--ph-bg:#D5EAE4;", HTML)
        self.assertIn(':root[data-theme="dark"] .ph-wrap{--ph-bg:#123A33;', HTML)

    def test_phase_chip_passes_state_data_attr(self):
        self.assertIn('class="chip phase-chip phase-btn" data-ph="${key}"', HTML)
        self.assertIn('class="chip phase-chip" data-ph="${key}"', HTML)


if __name__ == "__main__":
    unittest.main()

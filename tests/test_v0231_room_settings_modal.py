#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.3.1 房间设置窗口：参考西窗设置窗口的胶囊页签、表单与底栏。"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")


class RoomSettingsModalV0231Test(unittest.TestCase):
    def test_modal_window_widened_and_structured(self):
        self.assertTrue(".modal.room-set-modal{width:640px" in HTML)
        self.assertTrue("height:600px" in HTML)
        self.assertTrue("openModal(`<div class=\"rs-shell\">" in HTML)
        self.assertTrue("'room-set-modal');" in HTML)
        for cls in ("rs-head", "rs-mark", "rs-heading", "rs-tabs", "rs-body", "rs-foot", "rs-foot-actions"):
            self.assertTrue(cls in HTML, cls)
        self.assertTrue("@media(max-width:640px)" in HTML)

    def test_pill_tabs_and_keyboard_navigation(self):
        self.assertTrue('role="tablist"' in HTML)
        self.assertTrue("data-rs-tab" in HTML)
        self.assertTrue("['basic','基本资料'],['status','状态与协作']" in HTML)
        self.assertTrue("if (hasArchive) tabs.push(['archive','归档'])" in HTML)
        self.assertTrue("id=\"rsTab-${t[0]}\"" in HTML)
        self.assertTrue("aria-selected=\"${i === 0 ? 'true' : 'false'}\"" in HTML)
        self.assertTrue("const setTab = name =>" in HTML)
        self.assertTrue("e.key === 'ArrowRight' ? 1 : -1" in HTML)
        self.assertTrue("document.querySelectorAll('.rs-pane')" in HTML)

    def test_form_fields_and_phase_picker(self):
        self.assertTrue("id=\"rmName\"" in HTML)
        self.assertTrue("id=\"rmKey\"" in HTML)
        self.assertTrue("id=\"rmRoot\"" in HTML)
        self.assertTrue("id=\"rmAbout\"" in HTML)
        self.assertTrue("id=\"rmAboutCount\"" in HTML)
        self.assertTrue("syncAboutCount" in HTML)
        self.assertTrue("rs-key-hint" in HTML)
        self.assertTrue("data-phase-opt=\"${k}\"" in HTML)
        self.assertGreaterEqual(HTML.count("rs-phase-opt"), 4)  # CSS 样式 + JS 拼装/选择器
        self.assertTrue("id=\"rmPhase\"" in HTML)
        self.assertTrue("style=\"display:none\"" in HTML)
        self.assertTrue("id=\"rmWatcherBtn\"" in HTML)
        self.assertTrue("role=\"switch\"" in HTML)
        self.assertTrue("aria-checked=\"${initWatcher ? 'true' : 'false'}\"" in HTML)
        self.assertTrue("wChk.checked = !wChk.checked" in HTML)
        self.assertTrue("phaseSel.value = k" in HTML)

    def test_archive_panel_and_footer(self):
        self.assertTrue("id=\"rsPane-archive\"" in HTML)
        self.assertTrue("rs-danger-card" in HTML)
        self.assertTrue("rs-danger-list" in HTML)
        self.assertTrue("id=\"rmArchive\"" in HTML)
        self.assertTrue("回廊 Colonnade · ${edit ? esc(room.key) : '新房间'}" in HTML)
        self.assertTrue("id=\"rmSave\"" in HTML)
        self.assertTrue("setTab('basic'); nameEl.focus(); return;" in HTML)

    def test_linear_icons_follow_icon_spec(self):
        self.assertTrue("const X_SVG = '<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\"" in HTML)
        self.assertTrue("const ROOM_SVG = '<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\"" in HTML)
        self.assertTrue("const CHECK_SVG = '<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\"" in HTML)
        self.assertTrue('class="rs-close" onclick="closeModal()" aria-label="关闭">${X_SVG}</button>' in HTML)


if __name__ == "__main__":
    unittest.main()

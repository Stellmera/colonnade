#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.0.1 大厅界面优化：去数字统计卡、卡片/列表视图切换、通用新建示例。"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")


class HallViewV0201Test(unittest.TestCase):
    def test_hall_total_cards_removed(self):
        self.assertNotIn("hallTot", HTML)
        self.assertNotIn("hall-tot", HTML)
        self.assertIn('<div class="hall-hero">', HTML)
        self.assertIn('<b>房间</b>', HTML)

    def test_hall_has_card_and_list_view_toggle(self):
        self.assertIn('id="hallViewToggle"', HTML)
        self.assertIn('data-hview="cards"', HTML)
        self.assertIn('data-hview="list"', HTML)
        self.assertEqual(HTML.count('aria-label="卡片视图"'), 1)
        self.assertEqual(HTML.count('aria-label="列表视图"'), 1)
        # 默认卡片视图，偏好写入 localStorage
        self.assertIn("hallView: 'cards'", HTML)
        self.assertIn("localStorage.getItem('colon.hallView')", HTML)
        self.assertIn("localStorage.setItem('colon.hallView', v)", HTML)
        self.assertIn("wrap.className = view === 'list' ? 'hall-list' : 'hg'", HTML)

    def test_list_view_is_compact_without_about_or_root(self):
        start = HTML.index("function renderHall(){")
        end = HTML.index("function renderRoomHeader(){", start)
        body = HTML[start:end]
        list_start = body.index("if (view === 'list') {")
        card_start = body.index("return `<div class=\"hcard\" data-key=", list_start)
        list_branch = body[list_start:card_start]
        self.assertIn('class="hrow"', list_branch)
        self.assertNotIn("hc-about", list_branch)
        self.assertNotIn("hc-path", list_branch)
        self.assertNotIn("r.about", list_branch)
        self.assertNotIn("r.root", list_branch)
        # 归档房间也有列表形态，且不显示简介
        arch_start = body.index("const archCards =")
        arch_end = body.index("const archBlock =", arch_start)
        arch_branch = body[arch_start:arch_end]
        self.assertIn('hrow archived', arch_branch)
        self.assertNotIn("hc-about", arch_branch.split(": `<div class=\"hcard\"")[0])
        # 新建入口在两种视图下都有
        self.assertIn('class="hrow new" id="hallNewRoom"', body)
        self.assertIn('class="hcard new" id="hallNewRoom"', body)

    def test_new_room_examples_are_generic(self):
        self.assertIn('placeholder="例如：新媒体自动发布项目"', HTML)
        self.assertIn('placeholder="例如：media-publish（不填就按名称自动生成）"', HTML)
        self.assertNotIn("例如：签到会 / 银海星遥官网", HTML)
        self.assertNotIn("例如：qdh、stellar（不填就按名称自动生成）", HTML)
        self.assertNotIn("例：qdh、stellar、xm-sleep",
                         (ROOT / "colonnade" / "core.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
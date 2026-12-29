#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.1 图标与品牌标识规范：统一线性图标、清除 emoji 与旧版双拱标残留。"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")
OFFICIAL_ARCH = "M18 47V31a14 14 0 0 1 28 0v16h-6.6V31a7.4 7.4 0 0 0-14.8 0v16zM27.4 47V31a4.6 4.6 0 0 1 9.2 0v16h-3.2V31a1.4 1.4 0 0 0-2.8 0v16z"


class IconsV0221Test(unittest.TestCase):
    def test_unified_icon_system(self):
        self.assertIn("const ICON_SVG_OPEN = '<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\"", HTML)
        self.assertIn("const UI_ICON = {", HTML)
        for key in ("sun", "moon", "share", "sliders", "bell", "database", "monitor", "feedback", "info",
                    "wechat", "moments", "xhs", "weibo", "qq", "x", "feishu", "dingtalk", "sysShare", "link"):
            self.assertIn(key + ": ICON_SVG_OPEN", HTML)
        # 线宽统一 1.8，不允许旧版 1.7 / 2 残留
        self.assertNotIn('stroke-width="1.7"', HTML)
        self.assertNotIn('stroke-width="2"', HTML)
        self.assertGreaterEqual(HTML.count('stroke-width="1.8"'), 8)

    def test_settings_and_share_consume_ui_icon(self):
        nav = HTML[HTML.index("const SET_NAV_ICONS = {"):HTML.index("};", HTML.index("const SET_NAV_ICONS = {"))]
        for key in ("usage: UI_ICON.sliders", "notify: UI_ICON.bell", "look: UI_ICON.sun",
                    "storage: UI_ICON.database", "desktop: UI_ICON.monitor", "share: UI_ICON.share",
                    "feedback: UI_ICON.feedback", "about: UI_ICON.info"):
            self.assertIn(key, nav)
        share = HTML[HTML.index("const SHARE_ICON = {"):HTML.index("};", HTML.index("const SHARE_ICON = {"))]
        for key in ("wechat", "moments", "xhs", "weibo", "qq", "x", "feishu", "dingtalk", "sys", "copy"):
            self.assertIn(key + ": UI_ICON.", share)
        # 分享渠道不再使用手绘文字字形（红 / Q）与五彩品牌底色
        self.assertNotIn("<text", share)
        chs = HTML[HTML.index("const SHARE_CHANNELS = ["):HTML.index("];", HTML.index("const SHARE_CHANNELS = ["))]
        self.assertNotIn("bg:'#", chs)
        self.assertNotIn("fg:'#", chs)
        self.assertIn("background:var(--surface);color:var(--ink-2)", HTML)
        self.assertNotIn("style=\"background:${c.bg};color:${c.fg}\"", HTML)

    def test_topbar_no_emoji_icon_residual(self):
        self.assertNotIn("⚙ 设置", HTML)
        self.assertNotIn("b.textContent = dark ? '🌙 深色' : '☀️ 浅色';", HTML)
        line = next(l for l in HTML.splitlines() if 'id="btnSettings"' in l)
        self.assertIn("<svg", line)
        self.assertNotIn("⚙", line)
        theme_fn = HTML[HTML.index("function renderThemeBtn()"):HTML.index("/* 顶栏主题开关", HTML.index("function renderThemeBtn()"))]
        self.assertIn("UI_ICON.moon", theme_fn)
        self.assertIn("UI_ICON.sun", theme_fn)
        self.assertNotIn("🌙", theme_fn)
        self.assertNotIn("☀️", theme_fn)

    def test_official_logo_mark_everywhere_no_stale_path(self):
        # 旧版非标双拱（rx=14 / M14 52 / M24 52）不得再出现在 WebUI
        self.assertNotIn("M14 52V28", HTML)
        self.assertNotIn("M24 52V28", HTML)
        self.assertNotIn("rx=\"14\"", HTML)
        self.assertNotIn("rx='14'", HTML)
        # favicon（URL 编码）、顶栏、设置左栏、分享卡片全部使用官方母版几何与 rx=18
        self.assertIn("rx='18'", HTML)
        self.assertIn("fill='%230B7A63'", HTML)
        self.assertIn(OFFICIAL_ARCH, HTML)
        self.assertIn("fill='%23fff'", HTML)
        encoded_arch = OFFICIAL_ARCH.replace(" ", "%20")
        # 允许原文或 URI 编码形式至少出现在 favicon
        self.assertTrue(OFFICIAL_ARCH in HTML or encoded_arch in HTML)
        self.assertGreaterEqual(HTML.count(OFFICIAL_ARCH), 3)  # 顶栏、分享、设置（原文）
        self.assertIn("rx=\"18\"", HTML)
        self.assertNotIn("background:var(--accent);flex-shrink:0;display:grid;place-items:center", HTML)

    def test_narrow_header_keeps_icon_buttons_without_overflow(self):
        self.assertIn("@media(max-width:820px)", HTML)
        self.assertIn("#btnSettings span{display:none}", HTML)
        self.assertIn(".top #live{display:none}", HTML)


if __name__ == "__main__":
    unittest.main()

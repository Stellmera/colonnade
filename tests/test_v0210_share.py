#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.1.0 一键分享：顶栏入口、设置分享页、官网卡片与社交渠道文案。"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")
SITE = (ROOT / "site" / "index.html").read_text(encoding="utf-8")


class ShareV0210Test(unittest.TestCase):
    def test_topbar_share_button_between_settings_and_json(self):
        self.assertIn('id="btnSettings"', HTML)
        self.assertIn('id="btnShare"', HTML)
        self.assertIn('id="jsonLink"', HTML)
        self.assertLess(HTML.index('id="btnSettings"'), HTML.index('id="btnShare"'))
        self.assertLess(HTML.index('id="btnShare"'), HTML.index('id="jsonLink"'))
        start = HTML.index('id="btnShare"') - 120
        tag = HTML[start:HTML.index('</button>', HTML.index('id="btnShare"'))]
        self.assertIn('aria-label="分享回廊"', tag)
        self.assertIn('<svg', tag)
        self.assertIn("$('#btnShare').onclick = openShareModal", HTML)

    def test_settings_has_share_pane_sharing_same_panel(self):
        self.assertIn("['share','分享',SET_NAV_ICONS.share]", HTML)
        self.assertIn('id="pane-share"', HTML)
        self.assertIn('data-pane="share"', HTML)
        self.assertIn("${sharePanelHtml()}", HTML)
        self.assertGreaterEqual(HTML.count('${sharePanelHtml()}'), 2)
        self.assertIn("bindSharePanel($('#pane-share'))", HTML)
        self.assertIn("'share'", HTML[HTML.index("const startPane ="):HTML.index("showSettingsPane(startPane)")])
        self.assertIn("function openShareModal", HTML)
        self.assertIn("bindSharePanel($('#modal'))", HTML)

    def test_share_targets_official_site_card_consistent_with_og(self):
        for token in (
            "const SHARE_URL = 'https://colonnade.stellmera.com/';",
            "回廊 Colonnade · 你的 AI 们，在同一条回廊里上班",
            "开源免费的多 Agent 协作平台，覆盖高阶 AI 应用与团队 AI 解决方案定制：多 AI 助手同屋派活、看进度、拍板验收，约 2 分钟装好。",
            'class="share-card-title"', 'class="share-card-desc"', 'class="share-card-thumb"',
            'property="og:title"', 'property="og:description"', 'property="og:image"',
        ):
            self.assertIn(token, HTML + SITE)
        self.assertIn('property="og:image"', SITE)
        self.assertIn('assets/og.jpg', SITE)
        self.assertIn('assets/favicon.svg', SITE)

    def test_share_channels_and_external_intents(self):
        for ch in ("wechat", "moments", "xhs", "weibo", "qq", "x", "sys", "copy"):
            self.assertIn('data-share-ch="${c.id}"', HTML)
            self.assertIn("id:'%s'" % ch, HTML)
        for url in ("service.weibo.com/share/share.php", "connect.qq.com/widget/shareqq/index.html",
                    "twitter.com/intent/tweet"):
            self.assertIn(url, HTML)
        self.assertIn("navigator.share", HTML)
        self.assertIn("navigator.clipboard", HTML)
        self.assertIn("document.execCommand('copy')", HTML)

    def test_publish_composer_copy_for_wechat_moments_and_xhs(self):
        self.assertIn("title: '分享到微信好友'", HTML)
        self.assertIn("title: '发布到朋友圈'", HTML)
        self.assertIn("title: '发布到小红书'", HTML)
        self.assertIn("const SHARE_MOMENTS_TEXT", HTML)
        self.assertIn("const SHARE_XHS_TEXT", HTML)
        for token in ("最近在用「回廊 Colonnade」", "人只管派活和拍板", "安全、便捷、高效",
                      "把一堆 AI 助手管明白", "#AI工具 #多Agent协作", "回廊Colonnade",
                      "官网：' + SHARE_URL", "官网：' + SHARE_URL"):
            self.assertIn(token, HTML)
        # 朋友圈/小红书有发布提示与卡片说明
        self.assertIn("朋友圈不支持网页直接发布", HTML)
        self.assertIn("小红书笔记不支持点击外链", HTML)
        self.assertIn("assets/og.jpg", HTML)


if __name__ == "__main__":
    unittest.main()
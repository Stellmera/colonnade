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
        for ch in ("wechat", "moments", "xhs", "weibo", "qq", "x", "feishu", "dingtalk", "sys", "copy"):
            self.assertIn('data-share-ch="${c.id}"', HTML)
            self.assertIn("id:'%s'" % ch, HTML)
        for url in ("service.weibo.com/share/share.php", "connect.qq.com/widget/shareqq/index.html",
                    "twitter.com/intent/tweet", "applink.feishu.cn/client/chat/open",
                    "dingtalk://dingtalkclient/page/link"):
            self.assertIn(url, HTML)
        self.assertIn("navigator.share", HTML)
        self.assertIn("navigator.clipboard", HTML)
        self.assertIn("document.execCommand('copy')", HTML)

    def test_publish_composer_copy_for_wechat_moments_and_xhs(self):
        for title in ("分享到微信好友", "发布到朋友圈", "发布到小红书", "发布到微博",
                      "发布到 X", "分享到飞书", "分享到钉钉"):
            self.assertIn("title: '%s'" % title, HTML)
        for name in ("SHARE_MOMENTS_TEXT", "SHARE_XHS_TEXT", "SHARE_WEIBO_TEXT", "SHARE_X_TEXT",
                     "SHARE_FEISHU_TEXT", "SHARE_DINGTALK_TEXT", "SHARE_INVITE_LINE"):
            self.assertIn("const " + name, HTML)
        for token in ("推荐一个我自己在用的本地工具", "最近把几个 AI 助手拉进了同一个“办公室”",
                      "把一堆 AI 助手管明白", "AI 助手越来越多，怎么让它们真正一起干活",
                      "Your AI agents shouldn't live in separate chats",
                      "分享一个适合团队试用的多 Agent 协作空间", "推荐一个可以本地部署的多 Agent 协作工具",
                      "#AI工具 #多Agent协作", "#AIAgents #OpenSource", "#回廊Colonnade"):
            self.assertIn(token, HTML)
        self.assertIn("微信不支持网页直接唤起聊天窗口", HTML)
        self.assertIn("朋友圈不支持网页直接发布", HTML)
        self.assertIn("小红书笔记不支持点击外链", HTML)
        self.assertIn("assets/og.jpg", HTML)
        self.assertIn("浏览器无法把文字直接塞进飞书会话框", HTML)
        self.assertIn("钉钉不支持从外部网页预填会话消息", HTML)

    def test_weibo_x_intent_uses_edited_copy_and_url(self):
        self.assertIn("function shareIntentUrl(kind, text)", HTML)
        self.assertIn("if (kind === 'weibo')", HTML)
        self.assertIn("if (kind === 'x')", HTML)
        self.assertIn("openLabel: '打开微博发布页 ↗', intent: 'weibo'", HTML)
        self.assertIn("openLabel: '打开 X 发布页 ↗', intent: 'x'", HTML)
        self.assertIn("refreshOpenBtn()", HTML)
        self.assertIn("shareStripUrl", HTML)

    def test_copy_link_carries_invite_line(self):
        self.assertIn("function shareLinkCopyText", HTML)
        self.assertIn("SHARE_INVITE_LINE + '\\n' + SHARE_URL", HTML)
        self.assertIn("copyAndReport(shareLinkCopyText(), '邀请文案和官网链接已复制'", HTML)
        self.assertIn("data-share-copy-link title=\"复制一句邀请文案 + 官网链接\"", HTML)


if __name__ == "__main__":
    unittest.main()
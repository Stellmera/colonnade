#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.2.0 分享渠道扩展：飞书 / 钉钉、微博 / X 发布页、分渠道占位文案与复制链接邀请语。"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")


class ShareChannelsV0220Test(unittest.TestCase):
    def test_ten_channels_five_columns(self):
        self.assertIn(".share-grid{display:grid;grid-template-columns:repeat(5,1fr);gap:8px}", HTML)
        self.assertIn("{id:'feishu', label:'飞书'", HTML)
        self.assertIn("{id:'dingtalk', label:'钉钉'", HTML)
        for ch in ("wechat", "moments", "xhs", "weibo", "qq", "x", "feishu", "dingtalk", "sys", "copy"):
            self.assertIn("id:'%s'" % ch, HTML)

    def test_channel_specific_placeholder_copy(self):
        # 各平台拥有独立文案，而不是复用同一条
        self.assertIn("const SHARE_WECHAT_TEXT", HTML)
        self.assertIn("const SHARE_MOMENTS_TEXT", HTML)
        self.assertIn("const SHARE_XHS_TEXT", HTML)
        self.assertIn("const SHARE_WEIBO_TEXT", HTML)
        self.assertIn("const SHARE_X_TEXT", HTML)
        self.assertIn("const SHARE_FEISHU_TEXT", HTML)
        self.assertIn("const SHARE_DINGTALK_TEXT", HTML)
        for token in ("推荐一个我自己在用的本地工具", "最近把几个 AI 助手拉进了同一个“办公室”",
                      "把一堆 AI 助手管明白", "AI 助手越来越多，怎么让它们真正一起干活",
                      "Your AI agents shouldn't live in separate chats",
                      "分享一个适合团队试用的多 Agent 协作空间", "推荐一个可以本地部署的多 Agent 协作工具"):
            self.assertIn(token, HTML)
        # 每条文案都带官网链接
        self.assertGreaterEqual(HTML.count("+ SHARE_URL"), 7)

    def test_compose_actions_for_feishu_dingtalk_weibo_x(self):
        for token in ("openLabel: '复制并打开飞书 ↗'", "copyOnOpen: true",
                      "openLabel: '复制并打开钉钉 ↗'",
                      "https://applink.feishu.cn/client/chat/open",
                      "dingtalk://dingtalkclient/page/link?url=",
                      "openLabel: '打开微博发布页 ↗', intent: 'weibo'",
                      "openLabel: '打开 X 发布页 ↗', intent: 'x'",
                      "浏览器无法把文字直接塞进飞书会话框",
                      "钉钉不支持从外部网页预填会话消息"):
            self.assertIn(token, HTML)
        self.assertIn("activeCfg.copyOnOpen", HTML)
        self.assertIn("发布文案已复制，选择会话粘贴发送即可", HTML)

    def test_weibo_and_x_use_current_edited_text(self):
        self.assertIn("function shareStripUrl(text)", HTML)
        self.assertIn("function shareIntentUrl(kind, text)", HTML)
        self.assertIn("openBtn.href = activeCfg.intent ? shareIntentUrl(activeCfg.intent, area.value)", HTML)
        self.assertIn("refreshOpenBtn();", HTML)
        self.assertIn("area.addEventListener('input'", HTML)

    def test_copy_link_carries_invite_sentence(self):
        self.assertIn("const SHARE_INVITE_LINE", HTML)
        self.assertIn("function shareLinkCopyText()", HTML)
        self.assertIn("SHARE_INVITE_LINE + '\\n' + SHARE_URL", HTML)
        self.assertGreaterEqual(HTML.count("shareLinkCopyText()"), 3)
        self.assertIn("邀请文案和官网链接已复制", HTML)
        self.assertIn('title="复制一句邀请文案 + 官网链接"', HTML)


if __name__ == "__main__":
    unittest.main()
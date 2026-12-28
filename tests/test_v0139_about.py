#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v0.1.39 设置→关于页：融合西窗关于内容与银海星遥产品矩阵/需求定制入口。"""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")


class AboutPaneV0139Test(unittest.TestCase):
    def setUp(self):
        start = HTML.index('<section class="set-pane" id="pane-about"')
        self.about = HTML[start:HTML.index('</section>', start)]

    def test_about_has_brand_intro_and_agent_onboarding(self):
        for token in ("回廊 Colonnade", "免费开源的多 Agent 协作空间",
                      "消息、任务与文件均保存在本地电脑，安全、便捷、高效",
                      "AI 数字员工与协作伙伴", "以项目制协同管理", "谁在办、办到哪、卡在哪",
                      "人负责派活与拍板", "让 Agent 上台", "在大厅创建任务房间",
                      "右上角「邀请 Agent 加入」", "自动加入房间并携带身份上台", "新成员显示在左侧列表",
                      "分工、接棒、机面信号与验收均记录在当前房间", "适用哪些 Agent",
                      "豆包工作", "Codex", "GPT 桌面", "Hermes 桌面", "千问办公", "Trae",
                      "Claude", "Cursor", "WorkBuddy", "百度搭子", "小浣熊", "支持 MCP 的 Agent 接入更便捷"):
            self.assertIn(token, self.about)
        # 去掉与正文重复的“关于”头部与重复图标，页面只保留一处主标题，
        # 定位语与名称同行，首行卖点加粗
        self.assertNotIn('set-pane-head', self.about)
        self.assertNotIn('set-about-logo', self.about)
        self.assertEqual(self.about.count('<h2'), 1)
        self.assertIn('<div class="set-about-title-row">', self.about)
        self.assertIn('class="set-about-lead strong"', self.about)

    def test_about_has_stellmera_brand_and_product_links(self):
        for token in ("关于银海星遥 StellMera", "光而不耀", "浩海铺银，一星遥明",
                      "AI 创新应用的落地与网络开发定制", "办公自动化", "小程序 / H5 与业务系统的定制开发"):
            self.assertIn(token, self.about)
        for url in ("https://colonnade.stellmera.com", "https://docket.stellmera.com",
                    "https://signin.stellmera.com", "https://stellmera.com"):
            self.assertIn('href="%s"' % url, self.about)
        for product in ("回廊 Colonnade", "西窗 Docket", "签到会", "银海星遥 StellMera"):
            self.assertIn(product, self.about)

    def test_about_has_custom_cta_and_existing_info(self):
        self.assertIn("mailto:custom@stellmera.com", self.about)
        self.assertIn("需求定制", self.about)
        for token in ("版本", "数据目录", "colonnade.stellmera.com", "github.com/Stellmera/colonnade",
                      "id=\"aboutFeedbackLink\"", "data-open-feedback", "反馈与建议 →",
                      "${esc(ver)}", "${esc(home || '—')}"):
            self.assertIn(token, self.about)

    def test_about_product_cards_use_safe_external_links(self):
        links = re.findall(r'<a class="set-about-product[^"]*"[^>]*>', self.about)
        self.assertEqual(len(links), 4)
        for tag in links:
            self.assertIn('target="_blank"', tag)
            self.assertIn('rel="noopener"', tag)


if __name__ == "__main__":
    unittest.main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.0.0 反馈与建议：回廊设置页表单、本地代理与来源标记。"""

import json
import threading
import unittest
import urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from colonnade import __version__, feedback

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")
SERVER = (ROOT / "colonnade" / "server.py").read_text(encoding="utf-8")


class _Upstream(BaseHTTPRequestHandler):
    records = []

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n).decode("utf-8"))
        _Upstream.records.append({"path": self.path, "body": body, "ua": self.headers.get("User-Agent")})
        out = json.dumps({"ok": True, "id": "FB-LIVE01"}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


class FeedbackProxyTest(unittest.TestCase):
    def test_submit_adds_huilang_source_and_env(self):
        calls = []

        def fake(url, data, timeout):
            calls.append((url, data, timeout))
            return {"ok": True, "id": "FB-ABC123"}

        r = feedback.submit({
            "type": "bug", "content": "  点发送没反应  ",
            "contact": "  me@example.com  ", "include_env": True,
            "os_version": "macOS · Chrome 143",
        }, post=fake)
        self.assertEqual(r, {"ok": True, "id": "FB-ABC123", "source": "回廊"})
        self.assertEqual(len(calls), 1)
        _, data, timeout = calls[0]
        self.assertEqual(data["source"], "回廊")
        self.assertEqual(data["type"], "bug")
        self.assertEqual(data["content"], "点发送没反应")
        self.assertEqual(data["contact"], "me@example.com")
        self.assertEqual(data["app_version"], __version__)
        self.assertEqual(data["os_version"], "macOS · Chrome 143")
        self.assertTrue(data["ts"].endswith("Z"))
        self.assertEqual(timeout, 12)

    def test_env_info_is_always_included(self):
        got = {}

        def fake(url, data, timeout):
            got.update(data)
            return {"ok": True, "id": ""}

        r = feedback.submit({"type": "feature", "content": "希望支持导出", "include_env": False,
                             "os_version": "macOS · Chrome 143"}, post=fake)
        self.assertTrue(r["ok"])
        self.assertEqual(r["source"], "回廊")
        self.assertEqual(got["app_version"], __version__)
        self.assertEqual(got["os_version"], "macOS · Chrome 143")

    def test_validation_and_type_fallback(self):
        calls = []

        def fake(url, data, timeout):
            calls.append(data)
            return {"ok": True, "id": "FB-1"}

        self.assertEqual(feedback.submit({"content": "  "}, post=fake)["code"], "empty_content")
        self.assertEqual(feedback.submit({"content": "x" * 2001}, post=fake)["code"], "too_long")
        self.assertEqual(calls, [])
        r = feedback.submit({"type": "weird", "content": "x", "contact": "c" * 250}, post=fake)
        self.assertTrue(r["ok"])
        self.assertEqual(calls[0]["type"], "other")
        self.assertEqual(len(calls[0]["contact"]), 200)

    def test_rate_limit_and_upstream_errors(self):
        def too_many(url, data, timeout):
            raise urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)

        r = feedback.submit({"content": "x"}, post=too_many)
        self.assertFalse(r["ok"])
        self.assertEqual(r["code"], "rate_limited")
        self.assertIn("发送太频繁", r["error"])

        def bad_gateway(url, data, timeout):
            raise urllib.error.HTTPError(url, 502, "Bad Gateway", {}, None)

        r = feedback.submit({"content": "x"}, post=bad_gateway)
        self.assertEqual(r["code"], "upstream_error")
        self.assertIn("502", r["error"])

        def offline(url, data, timeout):
            raise urllib.error.URLError("offline")

        r = feedback.submit({"content": "x"}, post=offline)
        self.assertEqual(r["code"], "network_error")

        r = feedback.submit({"content": "x"}, post=lambda *_: {"ok": False, "error": "rate_limited"})
        self.assertEqual(r["code"], "rate_limited")

    def test_real_http_roundtrip_to_upstream(self):
        _Upstream.records = []
        srv = ThreadingHTTPServer(("127.0.0.1", 0), _Upstream)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            url = "http://127.0.0.1:%d/api/feedback" % srv.server_address[1]
            r = feedback.submit({"type": "experience", "content": "整体很顺手", "include_env": True,
                                 "os_version": "macOS · Safari 18"}, url=url)
            self.assertEqual(r, {"ok": True, "id": "FB-LIVE01", "source": "回廊"})
            self.assertEqual(len(_Upstream.records), 1)
            rec = _Upstream.records[0]
            self.assertEqual(rec["path"], "/api/feedback")
            self.assertEqual(rec["body"]["source"], "回廊")
            self.assertEqual(rec["body"]["app_version"], __version__)
            self.assertEqual(rec["body"]["os_version"], "macOS · Safari 18")
            self.assertEqual(rec["ua"], "Colonnade/" + __version__)
        finally:
            srv.shutdown()
            srv.server_close()


class FeedbackUiTest(unittest.TestCase):
    def test_settings_nav_has_feedback_tab_and_about_entry(self):
        self.assertIn("feedback: UI_ICON.feedback", HTML)
        self.assertIn('data-setpane="feedback" aria-controls="pane-feedback"', HTML)
        self.assertIn("<span>反馈与建议</span>", HTML)
        self.assertIn("feedback','about'].includes(state.settingsPane)", HTML)
        self.assertIn("id=\"aboutFeedbackLink\" data-open-feedback", HTML)
        self.assertIn("showSettingsPane('feedback')", HTML)

    def test_feedback_form_fields_and_fallback(self):
        start = HTML.index('<section class="set-pane" id="pane-feedback"')
        pane = HTML[start:HTML.index('</section>', start)]
        for token in ("反馈与建议", "提交时自动带上「回廊」来源、版本与系统 / 浏览器信息", 'id="fbType"',
                      'value="feature"', 'value="experience"', 'value="bug"', 'value="other"',
                      'id="fbContact"', 'maxlength="200"', 'id="fbBody"', 'maxlength="2000"',
                      'id="fbCount"', '0 / 2000', 'id="fbSend"', "发送反馈",
                      "提交时自动带上「回廊」来源、版本与系统 / 浏览器信息",
                      'id="fbFallback" hidden', 'id="fbCopy"', "复制反馈内容",
                      'id="fbMail"', 'mailto:stellmera@qq.com', "GitHub Issues"):
            self.assertIn(token, pane)
        self.assertNotIn('id="fbEnv"', pane)
        self.assertNotIn("附带环境信息（回廊版本、系统 / 浏览器）", pane)

    def test_feedback_js_posts_to_local_proxy_and_handles_result(self):
        for token in ("function initFeedbackPane", "post('/api/feedback'",
                      "os_version: d.envText", "toast(id ? ('反馈已发送，编号 '",
                      "已收到，编号 ", "已收到，感谢反馈", "发送中…", "发送反馈",
                      "mailto:stellmera@qq.com", "fbEnvText", "navigator.clipboard"):
            self.assertIn(token, HTML)
        self.assertNotIn('id="fbEnv"', HTML)
        self.assertNotIn("include_env:", HTML)

    def test_server_has_feedback_route(self):
        self.assertIn("from . import __version__, core, feedback, shortcut, storage", SERVER)
        self.assertIn('if u.path == "/api/feedback":', SERVER)
        self.assertIn("r = feedback.submit(b)", SERVER)
        self.assertIn('"rate_limited": 429', SERVER)


if __name__ == "__main__":
    unittest.main()
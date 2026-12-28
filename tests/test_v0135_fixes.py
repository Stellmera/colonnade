#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v0.1.35 验收修复回归单测：init 自动入房 / 多 Agent 身份 / doctor / poll/read 前缀 / UI 锚点与热区 / 站点链接检查。"""

import argparse
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

_ROOT = Path(__file__).resolve().parent.parent
_TMP = tempfile.mkdtemp(prefix="colonnade-v0135-test-")
os.environ["COLON_DB"] = str(Path(_TMP) / "test.db")

from colonnade import cli  # noqa: E402


def _run_cli(func, args):
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            func(args)
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
    return code, out.getvalue(), err.getvalue()


class InitFixesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.identity_file = Path(self._tmp.name) / "identity"
        self.current_file = Path(self._tmp.name) / "current"
        self._identity_patch = mock.patch.object(cli, "IDENTITY_FILE", self.identity_file)
        self._current_patch = mock.patch.object(cli, "CURRENT_FILE", self.current_file)
        self._up_patch = mock.patch.object(cli, "cmd_up", return_value=None)
        for p in (self._identity_patch, self._current_patch, self._up_patch):
            p.start()
            self.addCleanup(p.stop)

    def test_init_auto_joins_agent_into_new_room(self):
        posts = []

        def fake_http(method, path, payload=None, **kw):
            posts.append((method, path, payload))
            if path == "/api/projects":
                return {"ok": True, "key": "rev", "name": "评审房间"}
            if path == "/api/join":
                return {"ok": True, "name": payload["name"]}
            raise AssertionError("unexpected request: %s %s" % (method, path))

        args = argparse.Namespace(project="rev", name="评审房间", root="/tmp/rev", agent="doubao")
        with mock.patch.object(cli, "_http", side_effect=fake_http), \
                mock.patch.object(cli, "_registered_agents", return_value=["@doubao"]):
            code, out, err = _run_cli(cli.cmd_init, args)
        self.assertEqual(code, 0, err)
        join_posts = [p for p in posts if p[1] == "/api/join"]
        self.assertEqual(join_posts,
                         [("POST", "/api/join", {"name": "@doubao", "kind": "agent", "project": "rev"})])
        self.assertIn("已把 @doubao 加入房间：rev", out)
        self.assertIn("已把本机身份设为 @doubao", out)
        self.assertIn("./bin/colon --as @doubao --project rev poll", out)
        self.assertIn("./bin/colon --as @doubao --project rev read <id>", out)
        self.assertIn("./bin/colon --as @doubao --project rev ack <id> --proof 文件:行", out)
        self.assertEqual(self.identity_file.read_text(encoding="utf-8"), "@doubao")

    def test_init_multi_agent_does_not_write_shared_identity(self):
        self.identity_file.write_text("@doubao", encoding="utf-8")
        posts = []

        def fake_http(method, path, payload=None, **kw):
            posts.append((method, path, payload))
            if path == "/api/projects":
                return {"ok": True, "key": "rev2", "name": "第二房间"}
            if path == "/api/join":
                return {"ok": True, "name": payload["name"]}
            raise AssertionError("unexpected request")

        args = argparse.Namespace(project="rev2", name="第二房间", root="/tmp/rev2", agent="@qwen")
        with mock.patch.object(cli, "_http", side_effect=fake_http), \
                mock.patch.object(cli, "_registered_agents", return_value=["@doubao", "@trae", "@qwen"]):
            code, out, err = _run_cli(cli.cmd_init, args)
        self.assertEqual(code, 0, err)
        join_posts = [p for p in posts if p[1] == "/api/join"]
        self.assertEqual(join_posts[0][2]["project"], "rev2")
        self.assertNotIn("已把本机身份设为", out)
        self.assertIn("跳过写共享默认身份", out)
        self.assertIn("--as @qwen", out)
        self.assertIn("./bin/colon --as @qwen --project rev2 poll", out)
        self.assertEqual(self.identity_file.read_text(encoding="utf-8"), "@doubao")


class DoctorAndWorkflowFixesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.identity_file = Path(self._tmp.name) / "identity"
        self.identity_file.write_text("@doubao", encoding="utf-8")
        self._file_patch = mock.patch.object(cli, "IDENTITY_FILE", self.identity_file)
        self._file_patch.start()
        self.addCleanup(self._file_patch.stop)
        self._human_patch = mock.patch.object(cli, "_human_name", return_value="human")
        self._human_patch.start()
        self.addCleanup(self._human_patch.stop)

    def test_doctor_multi_agent_identity_is_warning_not_check(self):
        agents = {"items": [{"name": "@doubao"}, {"name": "@trae"}]}
        args = argparse.Namespace(as_=None, project="twin", no_notify=True)
        with mock.patch.object(cli, "HOME", Path(self._tmp.name)), \
                mock.patch.object(cli, "_health", return_value={"ok": True, "version": "0.1.35"}), \
                mock.patch.object(cli, "_registered_agents", return_value=["@doubao", "@trae"]), \
                mock.patch.object(cli, "_http", return_value=agents):
            code, out, err = _run_cli(cli.cmd_doctor, args)
        self.assertEqual(code, 0, err)
        self.assertNotIn("✓ 本机身份", out)
        self.assertIn("本机共享默认身份", out)
        self.assertIn("已停用", out)
        self.assertNotIn("全部就绪，可以上台。", out)
        self.assertIn("上台命令请一律带 --as @你的名字", out)

    def test_checklist_warns_when_identity_not_member(self):
        room = {"key": "twin", "name": "个人数字分身", "watcher": 0,
                "members": [{"agent": "@doubao", "role": "后端"}]}
        args = argparse.Namespace(as_="@trae", project="twin")
        with mock.patch.object(cli, "_http", return_value=room):
            code, out, err = _run_cli(lambda a: cli._print_checklist(a, "twin", "@trae"), args)
        self.assertEqual(code, 0, err)
        self.assertIn("还没加入房间「twin」的成员名单", out)
        self.assertIn("./bin/colon --as @trae --project twin join @trae", out)

    def test_checklist_no_join_warning_for_member(self):
        room = {"key": "twin", "name": "个人数字分身", "watcher": 0,
                "members": [{"agent": "@trae", "role": "验收"}]}
        args = argparse.Namespace(as_="@trae", project="twin")
        with mock.patch.object(cli, "_http", return_value=room):
            code, out, err = _run_cli(lambda a: cli._print_checklist(a, "twin", "@trae"), args)
        self.assertEqual(code, 0, err)
        self.assertNotIn("还没加入房间", out)

    def test_poll_index_and_read_hint_use_full_prefix(self):
        resp = {
            "items": [{
                "id": 1361, "ts": "2026-12-28 18:44:17", "sender": "@doubao",
                "to": ["@trae"], "kind": "ask", "thread": "话题",
                "needs_reply": True, "summary": "看这个", "chars": 100, "pointer": "方案.md:10",
            }],
            "count": 1, "project": "twin", "cursor": 0, "next_seq": 1361,
            "in_hand": 1, "mode": "index", "hint": None,
        }
        poll_args = argparse.Namespace(as_="@trae", project="twin", limit=20, full=False, budget=None)
        with mock.patch.object(cli, "_http", return_value=resp):
            code, out, err = _run_cli(cli.cmd_poll, poll_args)
        self.assertEqual(code, 0, err)
        self.assertIn("./bin/colon --as @trae --project twin read 1361 看全文", out)
        self.assertNotIn("→ colon read", out)

        msg = {
            "id": 1361, "ts": "2026-12-28 18:44:17", "sender": "@doubao",
            "to": ["@trae"], "kind": "ask", "thread": "话题", "summary": "",
            "body": "正文", "needs_reply": True, "state": "open", "refs": [],
            "claimed_by": None,
        }
        read_args = argparse.Namespace(id=1361, as_="@trae", project="twin")
        with mock.patch.object(cli, "_http", return_value=msg):
            code, out, err = _run_cli(cli.cmd_read, read_args)
        self.assertEqual(code, 0, err)
        self.assertIn("./bin/colon --as @trae --project twin resolve 1361", out)
        self.assertNotIn("记得 colon resolve", out)


class UiAndSiteFixesTest(unittest.TestCase):
    def test_webui_no_empty_href_and_prio_target(self):
        text = (_ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")
        self.assertNotIn('href="#"', text)
        self.assertIn('href="#contactFab"', text)
        self.assertIn('href="#inviteText"', text)
        self.assertRegex(text, r"\.t-prio\{[^}]*min-height:24px")

    def test_check_links_checks_preview_under_dist(self):
        with tempfile.TemporaryDirectory() as td:
            preview = Path(td) / "dist" / "site-preview"
            preview.mkdir(parents=True)
            (preview / "index.html").write_text('<a href="missing.html">x</a>', encoding="utf-8")
            p = subprocess.run([sys.executable, str(_ROOT / "site" / "scripts" / "check-links.py"),
                                "--root", str(preview)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
        self.assertIn("MISSING index.html -> missing.html", p.stdout)
        self.assertNotIn("0 个页面", p.stdout)

    def test_check_links_fails_on_zero_pages(self):
        with tempfile.TemporaryDirectory() as td:
            p = subprocess.run([sys.executable, str(_ROOT / "site" / "scripts" / "check-links.py"),
                                "--root", td], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn("没有找到任何 HTML 页面", p.stdout)


if __name__ == "__main__":
    unittest.main()
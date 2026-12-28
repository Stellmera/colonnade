#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多 Agent 身份护栏与引导话术单测（v0.1.34）。"""

import argparse
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

# 必须在导入 colonnade 之前锁定隔离库，避免碰用户生产库。
_ID_TMP = tempfile.mkdtemp(prefix="colonnade-id-test-")
os.environ["COLON_DB"] = str(Path(_ID_TMP) / "test.db")

from colonnade import cli


def _args(**kw):
    base = dict(as_=None, project="twin")
    base.update(kw)
    return argparse.Namespace(**base)


def _run_cli(func, args):
    out, err = io.StringIO(), io.StringIO()
    code = 0
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            func(args)
        except SystemExit as e:
            code = e.code if isinstance(e.code, int) else 1
    return code, out.getvalue(), err.getvalue()


class IdentityGuardTest(unittest.TestCase):
    def tearDown(self):
        self._env_patch.stop()
        self._tmp.cleanup()

    def setUp(self):
        self._env_patch = mock.patch.dict(os.environ, {}, clear=False)
        self._env_patch.start()
        os.environ.pop("COLON_AGENT", None)
        self._tmp = tempfile.TemporaryDirectory()
        self.identity_file = Path(self._tmp.name) / "identity"
        self.identity_file.write_text("@doubao", encoding="utf-8")
        self._file_patch = mock.patch.object(cli, "IDENTITY_FILE", self.identity_file)
        self._file_patch.start()
        self.addCleanup(self._file_patch.stop)

    def test_shared_identity_blocked_when_multiple_agents(self):
        agents = {"items": [
            {"name": "@doubao", "kind": "agent"},
            {"name": "@trae", "kind": "agent"},
            {"name": "@human", "kind": "human"},
        ]}
        with mock.patch.object(cli, "_http", return_value=agents), \
                contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as cm:
                cli._identity(_args())
            self.assertEqual(cm.exception.code, 2)
            self.assertEqual(cli._identity(_args(as_="@trae")), "@trae")
            self.assertEqual(cli._identity(_args(), allow_shared=True), "@doubao")

    def test_shared_identity_error_message_is_actionable(self):
        agents = {"items": [
            {"name": "@doubao", "kind": "agent"},
            {"name": "@trae", "kind": "agent"},
        ]}
        err = io.StringIO()
        with mock.patch.object(cli, "_http", return_value=agents), \
                contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit):
                cli._identity(_args())
        text = err.getvalue()
        self.assertIn("共享默认身份 @doubao 已停用", text)
        self.assertIn("--as @你的名字", text)
        self.assertIn("@trae", text)

    def test_single_agent_keeps_identity_file_fallback(self):
        agents = {"items": [{"name": "@doubao", "kind": "agent"}]}
        with mock.patch.object(cli, "_http", return_value=agents):
            self.assertEqual(cli._identity(_args()), "@doubao")

    def test_colon_agent_env_still_works(self):
        agents = {"items": [
            {"name": "@doubao", "kind": "agent"},
            {"name": "@trae", "kind": "agent"},
        ]}
        with mock.patch.dict(os.environ, {"COLON_AGENT": "@trae"}), \
                mock.patch.object(cli, "_http", return_value=agents):
            self.assertEqual(cli._identity(_args()), "@trae")

    def test_checklist_uses_explicit_as_and_project_on_every_command(self):
        room = {
            "key": "twin", "name": "个人数字分身", "watcher": 0,
            "members": [{"agent": "@trae", "role": "评测与验收 · 交互/视觉走查"}],
        }
        args = _args(as_="@trae")
        with mock.patch.object(cli, "_http", return_value=room), \
                mock.patch.object(cli, "_human_name", return_value="Mr.R"):
            code, out, err = _run_cli(lambda a: cli._print_checklist(a, "twin", "@trae"), args)
        self.assertEqual(code, 0, err)
        self.assertIn("./bin/colon --as @trae --project twin poll", out)
        self.assertIn("./bin/colon --as @trae --project twin read <id>", out)
        self.assertIn("./bin/colon --as @trae --project twin claim <id>", out)
        self.assertIn("./bin/colon --as @trae --project twin ack <next_seq> --proof 文件:行", out)
        self.assertIn("./bin/colon --as @trae --project twin send @human", out)
        self.assertNotIn("colon --project twin", out)
        self.assertIn("共享默认身份是 @doubao", out)
        self.assertIn("不是你", out)

    def test_poll_empty_shows_identity_and_room(self):
        resp = {"items": [], "project": "twin", "cursor": 0, "hint": None}
        args = argparse.Namespace(as_="@trae", project="twin", limit=20, full=False, budget=None)
        with mock.patch.object(cli, "_http", return_value=resp):
            code, out, err = _run_cli(cli.cmd_poll, args)
        self.assertEqual(code, 0, err)
        self.assertIn("没有新消息", out)
        self.assertIn("身份 @trae", out)
        self.assertIn("房间 twin", out)

    def test_poll_nonempty_shows_identity_and_explicit_followup(self):
        resp = {
            "items": [{
                "id": 1361, "ts": "2026-12-28 18:44:17", "sender": "@doubao",
                "to": ["@trae"], "kind": "ask", "thread": "个人数字分身产品策划",
                "needs_reply": True, "summary": "评测题", "chars": 100, "pointer": "",
            }],
            "count": 1, "project": "twin", "cursor": 0, "next_seq": 1361,
            "in_hand": 1, "mode": "index", "hint": None,
        }
        args = argparse.Namespace(as_="@trae", project="twin", limit=20, full=False, budget=None)
        with mock.patch.object(cli, "_http", return_value=resp):
            code, out, err = _run_cli(cli.cmd_poll, args)
        self.assertEqual(code, 0, err)
        self.assertIn("身份 @trae", out)
        self.assertIn("./bin/colon --as @trae --project twin read <id>", out)

    def test_whoami_without_as_blocked_in_multi_agent(self):
        agents = {"items": [
            {"name": "@doubao", "kind": "agent"},
            {"name": "@trae", "kind": "agent"},
        ]}
        with mock.patch.object(cli, "_http", return_value=agents):
            code, out, err = _run_cli(cli.cmd_whoami, _args())
        self.assertEqual(code, 2)
        self.assertIn("共享默认身份 @doubao 已停用", err)
        self.assertIn("--as @你的名字", err)

    def test_identity_set_refused_when_multi_agent(self):
        agents = {"items": [
            {"name": "@doubao", "kind": "agent"},
            {"name": "@trae", "kind": "agent"},
        ]}
        args = argparse.Namespace(action="set", who="@trae")
        with mock.patch.object(cli, "_registered_agents", return_value=["@doubao", "@trae"]):
            code, out, err = _run_cli(cli.cmd_identity, args)
        self.assertEqual(code, 2)
        self.assertIn("不要再设共享默认身份", err)
        self.assertEqual(self.identity_file.read_text(encoding="utf-8"), "@doubao")


if __name__ == "__main__":
    unittest.main()

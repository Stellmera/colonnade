#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v0.1.38 删房完整级联（接棒单/日志/唤醒锁/历史 key）+ 设置弹窗左栏改版 + 存储并入设置页测试。"""

import argparse
import contextlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from colonnade import cli, core  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


class DeleteIsolatedMixin:
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="colonnade-v0138-")
        self.home = Path(self._tmp.name)
        self.db_path = self.home / "colonnade.db"
        self._env = mock.patch.dict(os.environ, {"COLON_DB": str(self.db_path), "COLON_HOME": str(self.home)})
        self._home = mock.patch.object(core, "HOME", self.home)
        self._dbp = mock.patch.object(core, "DB_PATH", self.db_path)
        self._env.start(); self._home.start(); self._dbp.start()
        self.addCleanup(self._env.stop)
        self.addCleanup(self._home.stop)
        self.addCleanup(self._dbp.stop)
        self.addCleanup(self._tmp.cleanup)
        core.init_db()
        core.add_project("p1", "项目一")
        core.add_project("p2", "项目二")
        for who in ("@alice", "@bob"):
            core.join(who)
            core.join(who, project="p1")
            core.join(who, project="p2")

    def _task_in_room(self, project, title="任务A"):
        core.send("@alice", "@bob", "请处理：" + title, project=project, thread=title)
        return core.tasks(project=project)["tasks"][0]

    def _write(self, path, text="x"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path


class RoomDeleteCascadeTest(DeleteIsolatedMixin, unittest.TestCase):
    def test_delete_cleans_default_handoffs_logs_locks_and_keeps_other_rooms_and_root(self):
        t1 = self._task_in_room("p1")
        br = core.generate_brief(project="p1", ref="$%d" % t1["task_id"])
        hf = Path(br["path"])
        self.assertTrue(hf.is_file())
        self.assertEqual(hf.parent, self.home / "handoffs" / "p1")
        root = self.home / "work" / "p1-src"
        self._write(root / "README.md", "project source")
        core.update_project("p1", root=str(root))
        # 另一房间产物、全局 hub.log、项目目录、外部附件
        t2 = self._task_in_room("p2")
        br2 = core.generate_brief(project="p2", ref="$%d" % t2["task_id"])
        hf2 = Path(br2["path"])
        logs = self.home / "logs"
        log1 = self._write(logs / "watch-p1-2026-12-28.log")
        log2 = self._write(logs / "watch-p2-2026-12-28.log")
        hub = self._write(logs / "hub.log")
        lock1 = self._write(self.home / "wake-123-p1.lock")
        lock2 = self._write(self.home / "wake-123-p2.lock")
        ext = self._write(self.home / "external-docs" / "spec.txt", "keep")
        core.send("@alice", "@bob", "附件路径", project="p1", thread="任务A",
                  refs=[{"type": "file", "path": str(ext), "name": "spec.txt"}])
        core.archive_project("p1", actor="@human")
        res = core.delete_project("p1", confirm=True, actor="@human")
        self.assertTrue(res["deleted"])
        self.assertEqual(res["handoff_bytes"], hf.stat().st_size if hf.exists() else res["handoff_bytes"])
        self.assertGreaterEqual(res["handoffs"], 1)
        self.assertEqual(res["logs"], 1)
        self.assertEqual(res["locks"], 1)
        self.assertTrue(res["handoff_bytes"] > 0)
        self.assertFalse(hf.exists())
        self.assertFalse((self.home / "handoffs" / "p1").exists())
        self.assertFalse(log1.exists())
        self.assertFalse(lock1.exists())
        # 项目目录/源文件、外部附件、另一房间与全局日志都不动
        self.assertTrue((root / "README.md").is_file())
        self.assertTrue(ext.is_file())
        self.assertTrue(hf2.is_file())
        self.assertTrue((self.home / "handoffs" / "p2").is_dir())
        self.assertTrue(log2.is_file())
        self.assertTrue(lock2.is_file())
        self.assertTrue(hub.is_file())

    def test_delete_cleans_historical_renamed_key(self):
        t1 = self._task_in_room("p1")
        old_br = Path(core.generate_brief(project="p1", ref="$%d" % t1["task_id"])["path"])
        core.update_project("p1", new_key="p1-new")
        new_br = Path(core.generate_brief(project="p1-new", ref="$%d" % t1["task_id"])["path"])
        self.assertTrue(old_br.is_file() and new_br.is_file())
        self.assertNotEqual(old_br.parent, new_br.parent)
        log_old = self._write(self.home / "logs" / "watch-p1-2026-12-28.log")
        log_new = self._write(self.home / "logs" / "watch-p1-new-2026-12-28.log")
        lock_old = self._write(self.home / "wake-1-p1.lock")
        lock_new = self._write(self.home / "wake-1-p1-new.lock")
        core.archive_project("p1-new", actor="@human")
        res = core.delete_project("p1-new", confirm=True, actor="@human")
        self.assertEqual(res["handoffs"], 2)
        self.assertEqual(res["logs"], 2)
        self.assertEqual(res["locks"], 2)
        self.assertIn("p1", res["deleted_keys"])
        self.assertIn("p1-new", res["deleted_keys"])
        for p in (old_br, new_br, log_old, log_new, lock_old, lock_new):
            self.assertFalse(p.exists(), str(p))
        self.assertFalse((self.home / "handoffs" / "p1").exists())
        self.assertFalse((self.home / "handoffs" / "p1-new").exists())

    def test_delete_custom_root_and_wire_handoff_only_removes_this_rooms_briefs(self):
        root = self.home / "work" / "custom"
        core.add_project("p3", "项目三", root=str(root))
        core.join("@alice", project="p3")
        core.join("@bob", project="p3")
        t3 = self._task_in_room("p3", "自定义任务")
        tid = t3["task_id"]
        br = Path(core.generate_brief(project="p3", ref="$%d" % tid)["path"])
        self.assertEqual(br.parent, root / "handoffs")
        self.assertTrue(br.is_file())
        # 自定义 --out 路径 + wire 登记
        out = self.home / "outside-out" / ("task-%d-2026-12-28.md" % tid)
        out.parent.mkdir(parents=True, exist_ok=True)
        br_out = Path(core.generate_brief(project="p3", ref="$%d" % tid, out=str(out))["path"])
        core.wire_post("@bob", ["@human"], t3["thread"], "handoff", ref=str(br_out), project="p3")
        # root 里的普通文件/别的房间接棒单/无关目录不能动
        keep_src = self._write(root / "README.md", "source")
        keep_hf = self._write(root / "handoffs" / "notes.md", "普通笔记，不是接棒单")
        keep_other = self._write(root / "handoffs" / "task-99-2026-12-28.md",
                                 "# 接棒单 · $99 别的房间（2026-12-28）\n\n- 房间 key：`p2`\n")
        core.archive_project("p3", actor="@human")
        res = core.delete_project("p3", confirm=True, actor="@human")
        self.assertGreaterEqual(res["handoffs"], 2)
        self.assertFalse(br.exists())
        self.assertFalse(br_out.exists())
        self.assertTrue(keep_src.is_file())
        self.assertTrue(keep_hf.is_file())
        self.assertTrue(keep_other.is_file())
        self.assertTrue(root.is_dir())

    def test_delete_does_not_follow_symlinks_or_delete_outside_targets(self):
        t1 = self._task_in_room("p1")
        core.generate_brief(project="p1", ref="$%d" % t1["task_id"])
        outside_dir = self.home / "outside-dir"
        outside_file = self._write(outside_dir / "keep.txt", "safe")
        # 把默认 handoff 目录换成指向外部的符号链接
        hdir = self.home / "handoffs" / "p1"
        import shutil
        shutil.rmtree(str(hdir), ignore_errors=True)
        hdir.parent.mkdir(parents=True, exist_ok=True)
        hdir.symlink_to(outside_dir)
        # 日志文件也换成符号链接
        log_dir = self.home / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_link = log_dir / "watch-p1-2026-12-28.log"
        log_link.symlink_to(outside_file)
        core.archive_project("p1", actor="@human")
        res = core.delete_project("p1", confirm=True, actor="@human")
        self.assertEqual(res["handoffs"], 0)
        self.assertEqual(res["logs"], 0)
        self.assertTrue(outside_dir.is_dir())
        self.assertTrue(outside_file.is_file())
        self.assertTrue(hdir.is_symlink())
        self.assertTrue(log_link.is_symlink())

    def test_reused_old_key_does_not_inherit_alias(self):
        core.update_project("p1", new_key="p1-new")
        conn = core.connect()
        aliases = [r["alias"] for r in conn.execute("SELECT alias FROM project_aliases WHERE alias='p1'").fetchall()]
        conn.close()
        self.assertEqual(aliases, ["p1"])
        # 新房间占用旧 key 后，旧映射解除
        core.add_project("p1", "重新用 p1")
        conn = core.connect()
        aliases = [r["alias"] for r in conn.execute("SELECT alias FROM project_aliases WHERE alias='p1'").fetchall()]
        conn.close()
        self.assertEqual(aliases, [])
        old_other_marker = self._write(self.home / "handoffs" / "p1" / "marker.txt", "new room owns this key")
        core.archive_project("p1-new", actor="@human")
        res = core.delete_project("p1-new", confirm=True, actor="@human")
        self.assertEqual(res["deleted_keys"], ["p1-new"])
        self.assertTrue(old_other_marker.is_file())

    def test_human_only_and_need_confirm_and_cli_output(self):
        core.archive_project("p1", actor="@human")
        with self.assertRaises(core.RuleError) as cm:
            core.delete_project("p1", confirm=True, actor="@alice")
        self.assertEqual(cm.exception.code, "human_only")
        with self.assertRaises(core.RuleError) as cm:
            core.delete_project("p1", confirm=False, actor="@human")
        self.assertEqual(cm.exception.code, "need_confirm")
        fake_res = {"ok": True, "key": "p1", "deleted": True, "counts": {"uploads": 2},
                    "upload_bytes": 2048, "handoffs": 3, "handoff_bytes": 4096, "logs": 1, "locks": 1}
        args = argparse.Namespace(action="delete", key="p1", yes=True, as_="@human", project=None)
        with mock.patch.object(cli, "_http", return_value=fake_res) as m, \
             contextlib.redirect_stdout(io.StringIO()) as buf:
            cli.cmd_project(args)
        self.assertEqual(m.call_args[0][0], "POST")
        self.assertEqual(m.call_args[0][1], "/api/room/delete")
        self.assertIn("接棒单 3 个", buf.getvalue())
        self.assertIn("watcher 日志 1 个", buf.getvalue())
        self.assertIn("唤醒锁 1 个", buf.getvalue())


class SettingsRedesignStaticTest(unittest.TestCase):
    def setUp(self):
        self.html = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")

    def test_settings_left_nav_six_panes_and_instant_save(self):
        for token in (
            "settings-modal", "set-shell", "set-side", "set-nav", "set-main", "set-panes",
            "set-side-foot", "saveSettingsPatch", "settingsSetSaved", "settingsRowErr",
            "showSettingsPane", "settingsPane", "setSaved", "所有更改已自动保存",
            "data-setpane=", "['usage','使用习惯'", "['notify','通知'", "['look','外观'",
            "['storage','存储'", "['desktop','桌面'", "data-setpane=\"about\"",
            'id="pane-usage"', 'id="pane-notify"', 'id="pane-look"', 'id="pane-storage"',
            'id="pane-desktop"', 'id="pane-about"',
            "setHumanName", "setAutoExpand", "setNotifySeg", "setQuietOn", "setThemeSeg",
            "setFontSeg", "setStorageBody", "stAuto", "stDays", "stInterval", "stClean",
            "setShortcut", "colonnade.stellmera.com", "github.com/Stellmera/colonnade",
        ):
            self.assertIn(token, self.html, token)
        # 自动保存提示与完成按钮在左侧栏底部；右侧内容不再用 <main>，避免全局 main 内边距串入
        aside_start = self.html.index('<aside class="set-side">')
        aside = self.html[aside_start:self.html.index('</aside>', aside_start)]
        self.assertIn('id="setSaved"', aside)
        self.assertIn('id="setDone"', aside)
        self.assertIn('<div class="set-main"', self.html)
        self.assertNotIn('<main class="set-main">', self.html)
        self.assertNotIn('<footer class="set-foot">', self.html)
        # 不再有旧单栏长弹窗 / 嵌套存储弹窗 / 保存取消双按钮
        for old in ("openStorageModal", "loadStorageModal", "renderStorageModal",
                    "st-save", 'id="setStorage"', "保存设置"):
            self.assertNotIn(old, self.html, old)

    def test_storage_pane_keeps_preview_clean_and_archived_delete_entry(self):
        for token in (
            "/api/storage?older_than_days=", "/api/storage/clean", "/api/settings",
            "可安全清理", "房间占用", "永久删除…", "openDeleteRoomModal",
            "data-st-delroom", "data-st-delname", "set-scope-note", "set-st-cards",
            "再点一次确认清理",
        ):
            self.assertIn(token, self.html, token)

    def test_settings_responsive_and_dark_and_a11y(self):
        for token in (
            "@media(max-width:800px)", "role=\"switch\"", "aria-checked", "aria-current",
            'aria-label="设置页签"', ".set-close", "prefers-reduced-motion",
        ):
            self.assertIn(token, self.html, token)

    def test_delete_confirmation_copy_matches_cascade_scope(self):
        self.assertIn("接棒单、watcher 日志和唤醒锁", self.html)
        self.assertIn("项目目录和只记路径的外部附件不会被删", self.html)


if __name__ == "__main__":
    unittest.main()

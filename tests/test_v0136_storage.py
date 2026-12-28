#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v0.1.36 断代上传存储 + 存储管理回归测试。"""

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from colonnade import cli, core, storage  # noqa: E402

PNG = (b"\x89PNG\r\n\x1a\n" + b"\x00" * 16)
JPG = (b"\xff\xd8\xff\xe0" + b"\x00" * 16)
OLD_TS = "2026-01-01 00:00:00"


def _old_mtime(path, days=30):
    t = time.time() - days * 86400
    os.utime(str(path), (t, t))


class IsolatedHomeMixin:
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="colonnade-v0136-")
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


class UploadStorageTest(IsolatedHomeMixin, unittest.TestCase):
    def test_upload_isolated_by_project_id_not_room_key(self):
        p1 = core.create_upload("p1", PNG)
        self.assertTrue(core.UPLOAD_ID_RE.match(p1["id"]))
        self.assertEqual(p1["url"], "/uploads/" + p1["id"])
        pid = core._pid(core.connect(), "p1")
        path = self.home / "uploads" / "rooms" / str(pid) / (p1["id"] + ".png")
        self.assertTrue(path.is_file())
        self.assertEqual(path.read_bytes(), PNG)
        self.assertFalse((self.home / "uploads" / (p1["id"] + ".png")).exists())
        row = core.get_upload(p1["id"])
        self.assertEqual(row["project_id"], pid)
        self.assertEqual(row["status"], "draft")
        self.assertEqual(row["mime"], "image/png")
        self.assertIsNone(row["attached"])
        # 改房间 key 后仍按不可变 project_id 找到文件
        conn = core.connect()
        conn.execute("UPDATE projects SET key='p1-renamed' WHERE id=?", (pid,))
        conn.commit(); conn.close()
        row2 = core.get_upload(p1["id"])
        self.assertTrue(core.upload_file_for(row2).is_file())
        self.assertEqual(core.get_upload("../../etc/passwd"), None)

    def test_upload_validation_and_archived_room(self):
        with self.assertRaises(core.RuleError) as cm:
            core.create_upload("p1", b"not an image")
        self.assertEqual(cm.exception.code, "bad_image")
        with self.assertRaises(core.RuleError) as cm:
            core.create_upload("nope", PNG)
        self.assertEqual(cm.exception.code, "no_project")
        core.archive_project("p2", actor="@human")
        with self.assertRaises(core.RuleError) as cm:
            core.create_upload("p2", PNG)
        self.assertEqual(cm.exception.code, "room_archived")

    def test_send_accepts_same_room_and_marks_attached(self):
        up = core.create_upload("p1", JPG)
        r = core.send("@alice", "@bob", "看图", project="p1", refs=[up["url"]])
        self.assertTrue(r["ok"])
        row = core.get_upload(up["id"])
        self.assertEqual(row["status"], "attached")
        self.assertTrue(row["attached"])
        msg = core.read(r["id"], project="p1", agent="@bob")
        self.assertIn(up["url"], msg["refs"])
        # 再次引用已 attached 的图片保持可用
        r2 = core.send("@alice", "@bob", "再看", project="p1", refs=[{"url": up["url"]}])
        self.assertTrue(r2["ok"])

    def test_send_rejects_cross_room_old_and_missing_uploads(self):
        up = core.create_upload("p1", PNG)
        before = core.messages(project="p2", limit=100)
        with self.assertRaises(core.RuleError) as cm:
            core.send("@alice", "@bob", "跨房", project="p2", refs=[up["url"]])
        self.assertEqual(cm.exception.code, "upload_wrong_room")
        for bad in ("/uploads/20261223-180238-c406.png", "/uploads/0000000000000000", "/uploads/bad"):
            with self.assertRaises(core.RuleError) as cm:
                core.send("@alice", "@bob", "坏图", project="p1", refs=[bad])
            self.assertEqual(cm.exception.code, "upload_missing")
        # 失败发送不留消息
        self.assertEqual(core.messages(project="p2", limit=100), before)

    def test_delete_project_removes_only_its_uploads(self):
        up1 = core.create_upload("p1", PNG)
        up2 = core.create_upload("p2", PNG)
        pid1 = core.get_upload(up1["id"])["project_id"]
        p1_file = self.home / "uploads" / "rooms" / str(pid1) / (up1["id"] + ".png")
        self.assertTrue(p1_file.is_file())
        core.archive_project("p1", actor="@human")
        res = core.delete_project("p1", confirm=True, actor="@human")
        self.assertEqual(res["counts"]["uploads"], 1)
        self.assertEqual(res["upload_bytes"], len(PNG))
        self.assertIsNone(core.get_upload(up1["id"]))
        self.assertFalse(p1_file.exists())
        self.assertIsNotNone(core.get_upload(up2["id"]))
        self.assertTrue(core.upload_file_for(core.get_upload(up2["id"])).is_file())

    def test_upload_settings_validation(self):
        s = core.update_settings({"storage_auto_clean": True, "storage_retention_days": 14,
                                  "storage_clean_interval": "weekly"})
        self.assertTrue(s["storage_auto_clean"])
        self.assertEqual(s["storage_retention_days"], 14)
        self.assertEqual(s["storage_clean_interval"], "weekly")
        for bad in ({"storage_retention_days": 0}, {"storage_retention_days": 366},
                    {"storage_retention_days": "abc"}, {"storage_clean_interval": "hourly"}):
            with self.assertRaises(core.RuleError):
                core.update_settings(bad)


class StorageManagementTest(IsolatedHomeMixin, unittest.TestCase):
    def _make_old(self, path):
        _old_mtime(path, 30)
        return path

    def _seed(self):
        # p1：一张已发送图片 + 一张孤儿草稿；p2：一张孤儿草稿
        attached = core.create_upload("p1", PNG)
        r = core.send("@alice", "@bob", "已发送图", project="p1", refs=[attached["url"]])
        draft = core.create_upload("p1", JPG)
        draft2 = core.create_upload("p2", PNG)
        # 全部做旧，便于验证保留期逻辑
        for uid, ext in ((attached["id"], "png"), (draft["id"], "jpg"), (draft2["id"], "png")):
            row = core.get_upload(uid)
            self._make_old(core.upload_file_for(row))
        conn = core.connect()
        conn.execute("UPDATE uploads SET created=?, attached=CASE WHEN id=? THEN ? ELSE attached END",
                     (OLD_TS, attached["id"], OLD_TS))
        conn.execute("UPDATE uploads SET created=?", (OLD_TS,))
        conn.commit(); conn.close()
        # 旧版平铺遗留图
        legacy = self.home / "uploads" / "old-flat.png"
        legacy.write_bytes(PNG); self._make_old(legacy)
        # rooms 下未登记文件
        pid1 = core.get_upload(attached["id"])["project_id"]
        unreg = self.home / "uploads" / "rooms" / str(pid1) / "deadbeefdeadbeef.png"
        unreg.write_bytes(PNG); self._make_old(unreg)
        # 日志：当前 hub.log 不删；轮转日志/旧 watcher 日志可删
        logs = self.home / "logs"; logs.mkdir(parents=True, exist_ok=True)
        hub = logs / "hub.log"; hub.write_text("current", encoding="utf-8"); self._make_old(hub)
        rot = logs / "hub.log.20260101-000000"; rot.write_text("old", encoding="utf-8"); self._make_old(rot)
        watch = logs / "watch-p1-alice.log"; watch.write_text("old", encoding="utf-8"); self._make_old(watch)
        # 交接产物与外部文件不能动
        (self.home / "handoffs").mkdir(parents=True, exist_ok=True)
        handoff = self.home / "handoffs" / "card.md"; handoff.write_text("keep", encoding="utf-8"); self._make_old(handoff)
        self.external = self.home.parent / ("external-" + self.home.name + ".txt")
        self.external.write_text("external", encoding="utf-8"); self.addCleanup(lambda: self.external.unlink(missing_ok=True))
        return {"attached": attached, "draft": draft, "draft2": draft2, "legacy": legacy, "unreg": unreg,
                "hub": hub, "rot": rot, "watch": watch, "handoff": handoff, "pid1": pid1, "msg_id": r["id"]}

    def test_report_usage_rooms_and_cleanable_preview(self):
        x = self._seed()
        r = storage.report()
        self.assertTrue(r["ok"])
        self.assertIn("uploads", r["categories"])
        self.assertIn("db", r["categories"])
        keys = {room["key"] for room in r["rooms"]}
        self.assertEqual(keys, {"default", "p1", "p2"})
        p1 = [room for room in r["rooms"] if room["key"] == "p1"][0]
        self.assertEqual(p1["uploads"], 2)
        self.assertEqual(p1["orphan_uploads"], 1)
        self.assertGreaterEqual(r["orphans"]["count"], 3)
        self.assertGreaterEqual(r["orphans"]["cleanable_count"], 3)
        self.assertEqual(r["legacy"]["cleanable_count"], 1)
        self.assertEqual(r["logs"]["cleanable_count"], 2)
        self.assertGreater(r["cleanable_bytes"], 0)
        self.assertEqual(r["settings"]["auto_clean"], False)
        # 保留期 365 天 -> 老文件仍可清（30 天前）；保留 1 天同样；新建的未过期不算可清
        fresh = core.create_upload("p2", PNG)
        r2 = storage.report(older_than_days=7)
        # 新上传的草稿未过期，不应出现在 cleanable_count 里
        self.assertEqual(r2["orphans"]["cleanable_count"], r["orphans"]["cleanable_count"])
        self.assertGreaterEqual(r2["orphans"]["count"], r["orphans"]["cleanable_count"] + 1)
        self.assertTrue(storage.report()["orphans"]["count"] >= 1)
        self.assertIsNotNone(fresh)

    def test_clean_requires_human(self):
        with self.assertRaises(core.RuleError) as cm:
            storage.clean_safe(7, actor="@doubao")
        self.assertEqual(cm.exception.code, "human_only")
        with self.assertRaises(core.RuleError):
            storage.clean_safe(7, actor="@alice")
        # 不传 actor 等价于人（与归档/删房一致：CLI 未带 --as 时视为人）
        self.assertTrue(storage.clean_safe(7)["ok"])

    def test_clean_safe_removes_only_safe_items(self):
        x = self._seed()
        res = storage.clean_safe(7, actor="@human")
        self.assertTrue(res["ok"])
        self.assertGreater(res["freed_bytes"], 0)
        rm = res["removed"]
        self.assertEqual(rm["orphan_rows"], 2)          # p1 草稿 + p2 草稿
        self.assertEqual(rm["orphan_files"], 2)
        self.assertEqual(rm["legacy_files"], 1)
        self.assertEqual(rm["unregistered_files"], 1)
        self.assertEqual(rm["log_files"], 2)
        # 已引用图片与消息保留
        self.assertTrue(core.get_upload(x["attached"]["id"]))
        self.assertTrue(core.upload_file_for(core.get_upload(x["attached"]["id"])).is_file())
        self.assertEqual(core.read(x["msg_id"], project="p1", agent="@bob")["id"], x["msg_id"])
        # 孤儿记录/文件、遗留文件、未登记文件、旧日志已删
        self.assertIsNone(core.get_upload(x["draft"]["id"]))
        self.assertIsNone(core.get_upload(x["draft2"]["id"]))
        self.assertFalse(x["legacy"].exists())
        self.assertFalse(x["unreg"].exists())
        self.assertFalse(x["rot"].exists())
        self.assertFalse(x["watch"].exists())
        # 当前 hub.log / 交接产物 / 外部文件保留
        self.assertTrue(x["hub"].exists())
        self.assertTrue(x["handoff"].exists())
        self.assertTrue(self.external.exists())
        # last_clean 已记录，再次 report 可回收量归零
        self.assertTrue(core.get_settings()["storage_last_clean"])
        r = storage.report()
        self.assertEqual(r["orphans"]["cleanable_count"], 0)
        self.assertEqual(r["legacy"]["cleanable_count"], 0)
        self.assertEqual(r["logs"]["cleanable_count"], 0)
        self.assertEqual(r["cleanable_count"], 0)

    def test_fresh_orphan_respects_retention_days(self):
        up = core.create_upload("p1", PNG)
        r = storage.report(older_than_days=7)
        self.assertEqual(r["orphans"]["cleanable_count"], 0)
        res = storage.clean_safe(7, actor="@human")
        self.assertEqual(res["removed"]["orphan_rows"], 0)
        self.assertTrue(core.upload_file_for(core.get_upload(up["id"])).is_file())
        # 做旧后才会被清理
        row = core.get_upload(up["id"])
        self._make_old(core.upload_file_for(row))
        conn = core.connect(); conn.execute("UPDATE uploads SET created=? WHERE id=?", (OLD_TS, up["id"])); conn.commit(); conn.close()
        res2 = storage.clean_safe(7, actor="@human")
        self.assertEqual(res2["removed"]["orphan_rows"], 1)
        self.assertFalse(core.upload_file_for(row).exists())

    def test_auto_clean_if_due_and_schedule(self):
        # 默认关闭：不执行
        up = core.create_upload("p1", PNG)
        row = core.get_upload(up["id"])
        self._make_old(core.upload_file_for(row))
        conn = core.connect(); conn.execute("UPDATE uploads SET created=? WHERE id=?", (OLD_TS, up["id"])); conn.commit(); conn.close()
        self.assertIsNone(storage.auto_clean_if_due())
        self.assertTrue(core.upload_file_for(row).is_file())
        core.update_settings({"storage_auto_clean": True, "storage_clean_interval": "daily",
                              "storage_retention_days": 7})
        res = storage.auto_clean_if_due()
        self.assertTrue(res and res["ok"])
        self.assertIsNone(core.get_upload(up["id"]))
        # 周期内不重复执行
        self.assertIsNone(storage.auto_clean_if_due(now=time.time() + 60))
        # 超过周期后再次执行
        core.update_settings({"storage_auto_clean": True})
        old = time.time() - 2 * 86400
        conn = core.connect()
        conn.execute("UPDATE settings SET value=? WHERE key='storage_last_clean'",
                     (time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(old)),))
        conn.commit(); conn.close()
        res2 = storage.auto_clean_if_due()
        self.assertTrue(res2 and res2["ok"])

    def test_clean_never_deletes_outside_home(self):
        outside = self.home.parent / ("outside-" + self.home.name + ".txt")
        outside.write_text("keep", encoding="utf-8")
        self.addCleanup(lambda: outside.unlink(missing_ok=True))
        # 用符号链接尝试诱导删除（legacy 扫描应跳过符号链接）
        link = self.home / "uploads" / "link-outside.txt"
        link.parent.mkdir(parents=True, exist_ok=True)
        try:
            link.symlink_to(outside)
        except OSError:
            self.skipTest("symlink not supported")
        res = storage.clean_safe(1, actor="@human")
        self.assertTrue(res["ok"])
        self.assertTrue(outside.exists())
        self.assertTrue(link.is_symlink())


class WebUiAndCliV0136Test(unittest.TestCase):
    def test_webui_storage_management_hooks(self):
        html = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")
        for token in ("settings-modal", "setStorageBody", "loadStoragePane", "renderStoragePane",
                      "showSettingsPane", "data-setpane=", "['storage','存储'", "/api/storage",
                      "imgMissing", "att-img-missing", "storage_auto_clean", "storage_retention_days",
                      "storage_clean_interval"):
            self.assertIn(token, html)
        # 存储管理并入设置「存储」页签，不再从设置弹窗里嵌套打开旧存储弹窗
        for old in ("openStorageModal", "loadStorageModal", "renderStorageModal", 'id="setStorage"'):
            self.assertNotIn(old, html)
        # 两个上传入口都必须带 ?project=
        self.assertGreaterEqual(html.count("'/api/upload?project=' + encodeURIComponent(proj)"), 2)
        self.assertNotIn("fetch('/api/upload',", html)
        # 页面不能有 href="#" 空锚（沿用既有验收红线）
        self.assertNotIn('href="#"', html)

    def test_cli_storage_and_clean_commands(self):
        p = cli.build_parser()
        a = p.parse_args(["storage", "--json", "--days", "3"])
        self.assertEqual(a.cmd, "storage")
        self.assertTrue(a.json)
        self.assertEqual(a.days, 3)
        a2 = p.parse_args(["clean", "--apply", "--days", "5"])
        self.assertTrue(a2.apply)
        self.assertFalse(a2.dry_run)
        calls = []

        def fake_http(method, path, payload=None, **kw):
            calls.append((method, path, payload))
            if path.startswith("/api/storage/clean"):
                return {"ok": True, "older_than_days": 5, "freed_bytes": 2048, "vacuumed": True,
                        "removed": {"orphan_rows": 1, "orphan_files": 1, "unregistered_files": 0,
                                    "legacy_files": 0, "log_files": 0}}
            if path.startswith("/api/storage"):
                return {"ok": True, "older_than_days": 5, "cleanable_count": 1, "cleanable_bytes": 1024,
                        "orphans": {"cleanable_count": 1, "cleanable_bytes": 1024, "count": 1, "bytes": 1024},
                        "legacy": {"cleanable_count": 0, "cleanable_bytes": 0, "count": 0, "bytes": 0},
                        "logs": {"cleanable_count": 0, "cleanable_bytes": 0, "files": 0, "bytes": 0},
                        "rooms": [], "uploads": {"files": 0, "registered": 0}, "categories": {},
                        "total_bytes": 0, "home": "/tmp", "settings": {"auto_clean": False, "retention_days": 5,
                        "interval": "daily", "last_clean": ""}}
            raise AssertionError(method + " " + path)

        out = []
        import io, contextlib
        with mock.patch.object(cli, "_http", side_effect=fake_http), contextlib.redirect_stdout(io.StringIO()) as buf:
            cli.cmd_clean(argparse.Namespace(apply=False, dry_run=True, days=5, json=False, as_=None, project=None))
            out.append(buf.getvalue())
        self.assertIn("清理预览", out[0])
        with mock.patch.object(cli, "_http", side_effect=fake_http), contextlib.redirect_stdout(io.StringIO()) as buf2:
            cli.cmd_clean(argparse.Namespace(apply=True, dry_run=False, days=5, json=False, as_=None, project=None))
            out.append(buf2.getvalue())
        self.assertIn("已清理：释放 2.0 KB", out[1])
        self.assertEqual(calls[-1][0], "POST")
        self.assertEqual(calls[-1][1], "/api/storage/clean")
        self.assertEqual(calls[-1][2]["actor"], "@human")
        self.assertEqual(calls[-1][2]["older_than_days"], 5)

    def test_cli_clean_apply_as_agent_is_rejected_by_server_contract(self):
        # 用真实 core 验证服务端规则：--as @doubao 时 CLI 传 actor=@doubao，必须 human_only
        args = argparse.Namespace(apply=True, dry_run=False, days=5, json=False, as_="@doubao", project=None)
        self.assertEqual(cli._task_actor(args), "@doubao")
        with self.assertRaises(core.RuleError) as cm:
            storage.clean_safe(5, actor="@doubao")
        self.assertEqual(cm.exception.code, "human_only")


def _free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def _req(url, method="GET", data=None, headers=None, timeout=5):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class ServerHttpV0136Test(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="colonnade-v0136-srv-")
        self.home = Path(self._tmp.name)
        self.port = _free_port()
        env = dict(os.environ)
        env["COLON_HOME"] = str(self.home)
        env["COLON_DB"] = str(self.home / "colonnade.db")
        env["COLON_NOTIFY"] = "0"
        env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
        self.proc = subprocess.Popen(
            [sys.executable, "-c", "from colonnade import server; server.serve(port=%d, notify_on=False)" % self.port],
            cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.base = "http://127.0.0.1:%d" % self.port
        ok = False
        for _ in range(80):
            if self.proc.poll() is not None:
                break
            try:
                code, body = _req(self.base + "/api/health")
                if code == 200 and json.loads(body).get("ok"):
                    ok = True
                    break
            except Exception:
                pass
            time.sleep(0.1)
        if not ok:
            out = b""
            try:
                self.proc.terminate()
                out = self.proc.communicate(timeout=2)[0]
            except Exception:
                pass
            raise AssertionError("server failed to start: " + out.decode("utf-8", "ignore"))

    def tearDown(self):
        try:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill(); self.proc.wait(timeout=2)
        finally:
            self.proc.stdout and self.proc.stdout.close()
            self._tmp.cleanup()

    def _post(self, path, payload):
        return _req(self.base + path, "POST", json.dumps(payload).encode("utf-8"),
                    {"Content-Type": "application/json", "X-Colonnade": "1"})

    def _post_raw(self, path, raw):
        return _req(self.base + path, "POST", raw,
                    {"Content-Type": "application/octet-stream", "X-Colonnade": "1"})

    def test_http_upload_send_storage_and_clean(self):
        code, body = self._post("/api/projects", {"key": "p1", "name": "P1"})
        self.assertEqual(code, 200, body)
        for who in ("@alice", "@bob"):
            code, body = self._post("/api/join", {"name": who, "kind": "agent", "project": "p1"})
            self.assertEqual(code, 200, body)
        code, body = self._post("/api/projects", {"key": "p2", "name": "P2"})
        self.assertEqual(code, 200, body)
        code, body = self._post("/api/join", {"name": "@alice", "kind": "agent", "project": "p2"})
        self.assertEqual(code, 200, body)

        # 缺 project 的上传必须拒绝
        code, body = self._post_raw("/api/upload", PNG)
        self.assertEqual(code, 422, body)
        self.assertEqual(json.loads(body)["code"], "project_required")

        # p1 上传成功并按 project_id 目录落盘
        code, body = self._post_raw("/api/upload?project=p1", PNG)
        self.assertEqual(code, 200, body)
        up = json.loads(body)
        self.assertEqual(up["url"], "/uploads/" + up["id"])
        pid1 = self._sql("SELECT id FROM projects WHERE key='p1'")
        f = self.home / "uploads" / "rooms" / str(pid1) / (up["id"] + ".png")
        self.assertTrue(f.is_file())
        self.assertFalse((self.home / "uploads" / (up["id"] + ".png")).exists())

        # 访问新图 200；旧版平铺文件名 404 upload_missing
        code, data = _req(self.base + up["url"])
        self.assertEqual(code, 200); self.assertEqual(data, PNG)
        code, data = _req(self.base + "/uploads/20261223-180238-c406.png")
        self.assertEqual(code, 404)
        self.assertEqual(json.loads(data)["code"], "upload_missing")

        # 同房间可发送，跨房间引用被拒
        code, body = self._post("/api/send", {"sender": "@alice", "project": "p2", "to": ["@alice"],
                                              "body": "跨房", "refs": [up["url"]]})
        self.assertEqual(code, 422, body)
        self.assertEqual(json.loads(body)["code"], "upload_wrong_room")
        code, body = self._post("/api/send", {"sender": "@alice", "project": "p1", "to": ["@bob"],
                                              "body": "看图", "refs": [up["url"]]})
        self.assertEqual(code, 200, body)
        self.assertEqual(self._sql("SELECT status FROM uploads WHERE id='%s'" % up["id"]), "attached")

        # 本机图片路径 refs：自动登记到当前房间，不平铺到 uploads 顶层
        local_img = self.home.parent / ("local-" + self.home.name + ".png")
        local_img.write_bytes(JPG)
        self.addCleanup(lambda: local_img.unlink(missing_ok=True))
        code, body = self._post("/api/send", {"sender": "@alice", "project": "p1", "to": ["@bob"],
                                              "body": "本地图", "refs": [str(local_img)]})
        self.assertEqual(code, 200, body)
        mid = json.loads(body)["id"]
        msg = json.loads(_req(self.base + "/api/message?id=%d&project=p1&agent=@alice" % mid)[1])
        new_url = [r for r in msg["refs"] if isinstance(r, str) and r.startswith("/uploads/")][0]
        new_id = new_url.split("/")[-1]
        self.assertTrue((self.home / "uploads" / "rooms" / str(pid1) / (new_id + ".jpg")).is_file())
        self.assertFalse((self.home / "uploads" / (new_id + ".jpg")).exists())

        # 存储 API + 人类限制 + 安全清理
        code, body = _req(self.base + "/api/storage?older_than_days=7")
        self.assertEqual(code, 200, body)
        rep = json.loads(body)
        self.assertTrue(rep["ok"])
        self.assertIn("p1", {r["key"] for r in rep["rooms"]})
        code, body = self._post("/api/storage/clean", {"older_than_days": 7, "actor": "@doubao"})
        self.assertEqual(code, 422, body)
        self.assertEqual(json.loads(body)["code"], "human_only")
        code, body = self._post("/api/storage/clean", {"older_than_days": 7})
        self.assertEqual(code, 200, body)
        self.assertTrue(json.loads(body)["ok"])

    def _sql(self, q):
        import sqlite3
        conn = sqlite3.connect(str(self.home / "colonnade.db"))
        try:
            row = conn.execute(q).fetchone()
            return row[0] if row else None
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()

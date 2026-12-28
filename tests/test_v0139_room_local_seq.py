#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v0.1.39 房间内消息号 / 协作信号号：每个房间从 #1 起，游标按房间独立；含老库全库号迁移。"""

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from colonnade import core  # noqa: E402


class RoomLocalSeqTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="colonnade-v0139-")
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
        for key, name in (("p1", "项目一"), ("p2", "项目二")):
            core.add_project(key, name)
        for who in ("@alice", "@bob"):
            core.join(who)
            core.join(who, project="p1")
            core.join(who, project="p2")

    def test_message_ids_start_from_one_in_every_room(self):
        m11 = core.send("@alice", "@bob", "p1-1", project="p1")
        m12 = core.send("@alice", "@bob", "p1-2", project="p1")
        m21 = core.send("@alice", "@bob", "p2-1", project="p2")
        self.assertEqual((m11["id"], m12["id"], m21["id"]), (1, 2, 1))
        self.assertEqual([m["id"] for m in core.messages(project="p1")], [2, 1])
        self.assertEqual([m["id"] for m in core.messages(project="p2")], [1])
        self.assertEqual(core.read(1, project="p1")["body"], "p1-1")
        self.assertEqual(core.read(1, project="p2")["body"], "p2-1")
        with self.assertRaises(core.RuleError) as cm:
            core.read(1)
        self.assertEqual(cm.exception.code, "need_project")
        with self.assertRaises(core.RuleError) as cm:
            core.read(2, project="p2")
        self.assertEqual(cm.exception.code, "not_found")

    def test_message_cursors_are_room_scoped(self):
        core.send("@alice", "@bob", "p1-1", project="p1")
        core.send("@alice", "@bob", "p1-2", project="p1")
        core.send("@alice", "@bob", "p2-1", project="p2")
        d1 = core.poll("@bob", "p1")
        self.assertEqual((d1["cursor"], d1["next_seq"], d1["count"]), (0, 2, 2))
        self.assertEqual([m["id"] for m in d1["items"]], [1, 2])
        self.assertEqual(core.peek("@bob", "p1")["new"], 0)
        self.assertEqual(core.peek("@bob", "p2")["new"], 1)
        d2 = core.poll("@bob", "p2")
        self.assertEqual((d2["cursor"], d2["next_seq"], d2["count"]), (0, 1, 1))
        self.assertEqual(d2["items"][0]["summary"], "p2-1")
        # p1 的 done 游标仍独立：ack #1 不影响 p2
        a = core.ack("@bob", 1, project="p1", force=True)
        self.assertEqual(a["cursor"], 1)
        self.assertEqual(core.peek("@bob", "p1")["done_seq"], 1)
        self.assertEqual(core.peek("@bob", "p2")["done_seq"], 0)
        self.assertEqual([m["id"] for m in core.pending("@bob", "p1")["items"]], [2])
        self.assertEqual(core.read(1, project="p1")["body"], "p1-1")
        self.assertEqual(core.read(1, project="p2")["body"], "p2-1")
        core.claim("@bob", 1, project="p1")
        self.assertEqual(core.read(1, project="p1")["claimed_by"], "@bob")
        self.assertIsNone(core.read(1, project="p2").get("claimed_by"))
        core.resolve(1, agent="@bob", project="p1")
        self.assertEqual(core.read(1, project="p1")["state"], "answered")
        self.assertEqual(core.read(1, project="p2")["state"], "open")

    def test_wire_ids_and_ack_cursor_are_room_scoped(self):
        w11 = core.wire_post("@alice", "@bob", "t1", "sync", project="p1")
        w12 = core.wire_post("@alice", "@bob", "t1", "progress", project="p1")
        w21 = core.wire_post("@alice", "@bob", "t2", "sync", project="p2")
        self.assertEqual((w11["id"], w12["id"], w21["id"]), (1, 2, 1))
        d1 = core.wire_pull("@bob", "p1")
        self.assertEqual((d1["cursor"], d1["next_seq"], d1["count"]), (0, 2, 2))
        d2 = core.wire_pull("@bob", "p2")
        self.assertEqual((d2["cursor"], d2["next_seq"], d2["count"]), (0, 1, 1))
        self.assertEqual(core.wire_list("p1")[0]["id"], 2)
        self.assertEqual(core.wire_list("p2")[0]["id"], 1)
        self.assertEqual(core.wire_post("@alice", "@bob", "t1", "done", project="p1")["id"], 3)
        self.assertEqual(core.wire_post("@alice", "@bob", "t2", "done", project="p2")["id"], 2)
        self.assertEqual(core.wire_pull("@bob", "p1")["next_seq"], 3)
        self.assertEqual(core.wire_pull("@bob", "p2")["next_seq"], 2)

    def test_new_room_starts_from_one_even_with_other_rooms(self):
        core.send("@alice", "@bob", "p1-1", project="p1")
        core.send("@alice", "@bob", "p1-2", project="p1")
        core.add_project("p3", "项目三")
        core.join("@alice", project="p3")
        core.join("@bob", project="p3")
        self.assertEqual(core.send("@alice", "@bob", "p3-1", project="p3")["id"], 1)
        self.assertEqual(core.wire_post("@alice", "@bob", "t3", "sync", project="p3")["id"], 1)


class LegacyGlobalIdMigrationTest(unittest.TestCase):
    def test_legacy_global_ids_are_renumbered_and_cursors_remapped(self):
        tmp = tempfile.TemporaryDirectory(prefix="colonnade-v0139-mig-")
        home = Path(tmp.name)
        db = home / "colonnade.db"
        # 先建旧版无 seq 列的表，模拟线上 v0.1.38 数据库
        conn = sqlite3.connect(str(db))
        conn.executescript("""
        CREATE TABLE projects (id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
          root TEXT, created TEXT NOT NULL, watcher INTEGER NOT NULL DEFAULT 0, about TEXT, archived_at TEXT, archived_by TEXT);
        CREATE TABLE agents (name TEXT PRIMARY KEY, kind TEXT NOT NULL DEFAULT 'agent', label TEXT, created TEXT NOT NULL, last_seen TEXT);
        CREATE TABLE cursors (agent TEXT NOT NULL, project_id INTEGER NOT NULL, seen_seq INTEGER NOT NULL DEFAULT 0,
          done_seq INTEGER NOT NULL DEFAULT 0, last_offered INTEGER NOT NULL DEFAULT 0, updated TEXT, PRIMARY KEY (agent, project_id));
        CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, project_id INTEGER NOT NULL,
          sender TEXT NOT NULL, to_json TEXT NOT NULL, kind TEXT NOT NULL DEFAULT 'say', thread TEXT, body TEXT NOT NULL,
          summary TEXT, refs TEXT, needs_reply INTEGER NOT NULL DEFAULT 0, state TEXT NOT NULL DEFAULT 'open',
          claimed_by TEXT, claimed_at TEXT, meta TEXT);
        CREATE TABLE wire (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, project_id INTEGER NOT NULL,
          sender TEXT NOT NULL, to_json TEXT NOT NULL, thread TEXT NOT NULL, op TEXT NOT NULL, ref TEXT, digest TEXT, note TEXT, payload TEXT);
        CREATE TABLE wire_cursors (agent TEXT NOT NULL, project_id INTEGER NOT NULL, ack_seq INTEGER NOT NULL DEFAULT 0,
          updated TEXT, PRIMARY KEY (agent, project_id));
        INSERT INTO projects(id,key,name,created) VALUES (1,'p1','项目一','2026-12-01 00:00:00'),
                                                          (2,'p2','项目二','2026-12-01 00:00:00');
        INSERT INTO agents(name,kind,label,created) VALUES ('@human','human','human','2026-12-01 00:00:00'),
                                                            ('@bob','agent',NULL,'2026-12-01 00:00:00');
        -- 全局消息号交错：p1=1,3,5；p2=2,4
        INSERT INTO messages(id,ts,project_id,sender,to_json,kind,body) VALUES
          (1,'2026-12-01 00:00:01',1,'@alice','["@bob"]','say','p1-a'),
          (2,'2026-12-01 00:00:02',2,'@alice','["@bob"]','say','p2-a'),
          (3,'2026-12-01 00:00:03',1,'@alice','["@bob"]','say','p1-b'),
          (4,'2026-12-01 00:00:04',2,'@alice','["@bob"]','say','p2-b'),
          (5,'2026-12-01 00:00:05',1,'@alice','["@bob"]','say','p1-c');
        INSERT INTO cursors(agent,project_id,seen_seq,done_seq,last_offered) VALUES
          ('@bob',1,3,1,3), ('@bob',2,4,0,4);
        -- 全局 wire 号交错：p1=1,4,5；p2=2,3
        INSERT INTO wire(id,ts,project_id,sender,to_json,thread,op) VALUES
          (1,'2026-12-01 00:00:01',1,'@alice','["@bob"]','t1','sync'),
          (2,'2026-12-01 00:00:02',2,'@alice','["@bob"]','t2','sync'),
          (3,'2026-12-01 00:00:03',2,'@alice','["@bob"]','t2','progress'),
          (4,'2026-12-01 00:00:04',1,'@alice','["@bob"]','t1','progress'),
          (5,'2026-12-01 00:00:05',1,'@alice','["@bob"]','t1','sync');
        INSERT INTO wire_cursors(agent,project_id,ack_seq) VALUES ('@bob',1,4), ('@bob',2,2);
        """)
        conn.commit(); conn.close()

        with mock.patch.dict(os.environ, {"COLON_DB": str(db), "COLON_HOME": str(home)}), \
             mock.patch.object(core, "HOME", home), mock.patch.object(core, "DB_PATH", db):
            core.init_db()
            conn = sqlite3.connect(str(db)); conn.row_factory = sqlite3.Row
            try:
                seqs = {r["id"]: r["seq"] for r in conn.execute("SELECT id,seq FROM messages ORDER BY id")}
                self.assertEqual(seqs, {1: 1, 2: 1, 3: 2, 4: 2, 5: 3})
                wseqs = {r["id"]: r["seq"] for r in conn.execute("SELECT id,seq FROM wire ORDER BY id")}
                self.assertEqual(wseqs, {1: 1, 2: 1, 3: 2, 4: 2, 5: 3})
                c1 = conn.execute("SELECT * FROM cursors WHERE agent='@bob' AND project_id=1").fetchone()
                c2 = conn.execute("SELECT * FROM cursors WHERE agent='@bob' AND project_id=2").fetchone()
                self.assertEqual((c1["seen_seq"], c1["done_seq"], c1["last_offered"]), (2, 1, 2))
                self.assertEqual((c2["seen_seq"], c2["done_seq"], c2["last_offered"]), (2, 0, 2))
                wc1 = conn.execute("SELECT ack_seq FROM wire_cursors WHERE agent='@bob' AND project_id=1").fetchone()
                wc2 = conn.execute("SELECT ack_seq FROM wire_cursors WHERE agent='@bob' AND project_id=2").fetchone()
                self.assertEqual((wc1["ack_seq"], wc2["ack_seq"]), (2, 1))
                idx = {r["name"] for r in conn.execute("PRAGMA index_list(messages)")}
                self.assertIn("idx_msg_proj_seq", idx)
                widx = {r["name"] for r in conn.execute("PRAGMA index_list(wire)")}
                self.assertIn("idx_wire_proj_seq", widx)
            finally:
                conn.close()

            # 迁移后游标语义不变：p1 seen=2/done=1，待办只剩 p1 的 #2 -> #3
            self.assertEqual(core.pending("@bob", "p1")["count"], 1)
            self.assertEqual(core.pending("@bob", "p1")["items"][0]["id"], 2)
            self.assertEqual(core.poll("@bob", "p1")["items"][0]["id"], 3)
            self.assertEqual(core.poll("@bob", "p2")["count"], 0)
            self.assertEqual(core.read(1, project="p1")["body"], "p1-a")
            self.assertEqual(core.read(1, project="p2")["body"], "p2-a")
            # 迁移幂等：再跑一次 init_db 不会重复编号/改游标
            core.init_db()
            self.assertEqual(core.read(3, project="p1")["body"], "p1-c")
            # 新消息继续按房间续号
            for who in ("@alice", "@bob"):
                for key in ("p1", "p2"):
                    core.join(who, project=key)
            self.assertEqual(core.send("@alice", "@bob", "p1-new", project="p1")["id"], 4)
            self.assertEqual(core.send("@alice", "@bob", "p2-new", project="p2")["id"], 3)
            self.assertEqual(core.wire_post("@alice", "@bob", "t1", "done", project="p1")["id"], 4)
        tmp.cleanup()


if __name__ == "__main__":
    unittest.main()

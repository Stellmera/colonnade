#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2.3.0 侧栏改版：房间阶段状态、快捷切换、排序与信息折叠。"""

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from colonnade import core  # noqa: E402

HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")


class RoomPhasesV0230Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="colonnade-v0230-")
        cls.old_db = os.environ.get("COLON_DB")
        cls.old_home = os.environ.get("COLON_HOME")
        os.environ["COLON_DB"] = str(Path(cls.tmp) / "test.db")
        os.environ["COLON_HOME"] = cls.tmp
        cls.old_core_home = core.HOME
        core.HOME = Path(cls.tmp)
        core.init_db()

    @classmethod
    def tearDownClass(cls):
        if cls.old_db is None:
            os.environ.pop("COLON_DB", None)
        else:
            os.environ["COLON_DB"] = cls.old_db
        if cls.old_home is None:
            os.environ.pop("COLON_HOME", None)
        else:
            os.environ["COLON_HOME"] = cls.old_home
        core.HOME = cls.old_core_home

    def setUp(self):
        conn = core.connect()
        conn.execute("DELETE FROM projects WHERE key != 'default'")
        conn.execute("UPDATE projects SET sort_rank=0, phase='kickoff', phase_changed_at=NULL, archived_at=NULL WHERE key='default'")
        conn.commit()
        conn.close()

    def test_phase_names_and_sort_priority(self):
        self.assertEqual(core.ROOM_PHASE_ORDER, ("kickoff", "sprint", "wrap", "maintain", "rest", "sealed"))
        self.assertEqual({k: core.ROOM_PHASES[k]["label"] for k in core.ROOM_PHASE_ORDER},
                         {"kickoff": "开张", "sprint": "冲刺", "wrap": "收口",
                          "maintain": "值守", "rest": "歇灯", "sealed": "封板"})
        self.assertEqual([k for k in sorted(core.ROOM_PHASE_ORDER, key=lambda x: core.ROOM_PHASES[x]["rank"])],
                         ["sprint", "wrap", "kickoff", "maintain", "rest", "sealed"])
        # 每个状态都有可读说明，用于侧栏快捷菜单
        self.assertTrue(all(core.ROOM_PHASES[k]["desc"] for k in core.ROOM_PHASE_ORDER))

    def test_old_db_migration_backfills_six_rooms(self):
        conn = sqlite3.connect(":memory:")
        conn.row_factory = sqlite3.Row
        conn.execute("CREATE TABLE projects (id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT UNIQUE, phase TEXT DEFAULT 'kickoff', phase_changed_at TEXT, sort_rank INTEGER DEFAULT 0)")
        conn.execute("INSERT INTO projects(key) VALUES('default')")
        for k in ("colonnade", "sign", "docket", "website", "signet", "sp-english", "extra-room"):
            conn.execute("INSERT INTO projects(key) VALUES(?)", (k,))
        core._migrate_room_phases(conn)
        rows = {r["key"]: dict(r) for r in conn.execute("SELECT key, phase, phase_changed_at, sort_rank FROM projects")}
        self.assertEqual(rows["signet"]["phase"], "sprint")
        self.assertEqual(rows["sign"]["phase"], "wrap")
        self.assertEqual(rows["website"]["phase"], "maintain")
        self.assertEqual(rows["docket"]["phase"], "sealed")
        self.assertEqual(rows["colonnade"]["phase"], "rest")
        self.assertEqual(rows["sp-english"]["phase"], "rest")
        self.assertEqual(rows["extra-room"]["phase"], "kickoff")
        self.assertEqual([rows[k]["sort_rank"] for k in ("signet", "sign", "website", "docket", "colonnade", "sp-english")],
                         [10, 20, 30, 40, 50, 60])
        self.assertEqual(rows["extra-room"]["sort_rank"], 70)
        self.assertEqual(rows["default"]["sort_rank"], 0)
        self.assertTrue(rows["signet"]["phase_changed_at"])
        conn.close()

    def test_add_update_phase_and_validation(self):
        p = core.add_project("r1", "房间一")
        self.assertEqual(p["phase"], "kickoff")
        self.assertIsNotNone(p["phase_changed_at"])
        self.assertEqual(p["sort_rank"], 10)
        p2 = core.add_project("r2", "房间二", phase="sprint")
        self.assertEqual(p2["phase"], "sprint")
        self.assertEqual(p2["sort_rank"], 20)
        with self.assertRaises(core.RuleError):
            core.add_project("bad", "坏状态", phase="nope")
        upd = core.update_project("r1", phase="wrap")
        self.assertEqual(upd["phase"], "wrap")
        self.assertIsNotNone(upd["phase_changed_at"])
        # 不传 phase 保持原值
        self.assertEqual(core.update_project("r1", name="房间一改")["phase"], "wrap")
        with self.assertRaises(core.RuleError):
            core.update_project("r1", phase="unknown")
        # 新建房间自动排到末尾
        p3 = core.add_project("r3", "房间三")
        self.assertEqual(p3["sort_rank"], 30)

    def test_reorder_active_rooms_only(self):
        for k in ("a", "b", "c", "d"):
            core.add_project(k, k)
        res = core.reorder_projects(["c", "a"])
        self.assertTrue(res["ok"])
        self.assertEqual(res["order"], ["c", "a", "b", "d"])  # 未列出的按原顺序补齐
        keys = [r["key"] for r in core.list_projects() if r["key"] != "default"]
        self.assertEqual(keys, ["c", "a", "b", "d"])
        self.assertEqual([r["sort_rank"] for r in core.list_projects() if r["key"] != "default"], [10, 20, 30, 40])
        with self.assertRaises(core.RuleError):
            core.reorder_projects(["default", "a"])
        with self.assertRaises(core.RuleError):
            core.reorder_projects(["missing"])
        with self.assertRaises(core.RuleError):
            core.reorder_projects([])
        # 归档房间不参与排序，也不能被写入排序列表
        core.archive_project("b")
        with self.assertRaises(core.RuleError):
            core.reorder_projects(["b", "a"])
        res2 = core.reorder_projects(["d", "c", "a"])
        self.assertEqual(res2["order"], ["d", "c", "a"])

    def test_room_info_and_hall_include_phase_payload(self):
        core.add_project("alpha", "Alpha", phase="sprint")
        core.add_project("beta", "Beta", phase="sealed")
        info = core.room_info("alpha")
        for k in ("phase", "phase_label", "phase_desc", "phase_rank", "phase_changed_at", "sort_rank"):
            self.assertIn(k, info)
        self.assertEqual(info["phase_label"], "冲刺")
        h = core.hall()
        by_key = {r["key"]: r for r in h["rooms"]}
        self.assertEqual(by_key["alpha"]["phase"], "sprint")
        self.assertEqual(by_key["beta"]["phase_label"], "封板")
        self.assertTrue(all("phase" in r and "phase_label" in r for r in h["rooms"]))
        # 大厅中房间排在大厅之后，默认按 sort_rank
        keys = [r["key"] for r in h["rooms"]]
        self.assertEqual(keys[0], "default")
        # alpha 先建（rank 10），beta 后建（rank 20），大厅按 rank 排序
        self.assertLess(keys.index("alpha"), keys.index("beta"))

    def test_ui_quick_phase_switch_and_sort_controls(self):
        for label in ("开张", "冲刺", "收口", "值守", "歇灯", "封板"):
            self.assertIn(label, HTML)
        self.assertIn("const ROOM_PHASE_UI = {", HTML)
        self.assertIn("function openRoomPhasePop(el, key)", HTML)
        self.assertIn("async function setRoomPhase(room, phase)", HTML)
        self.assertIn("data-phase-btn", HTML)
        self.assertIn("/api/room/update", HTML)
        self.assertIn("toast('已将「' + room.name + '」设为 '", HTML)
        self.assertIn("function openRoomSortPop(el)", HTML)
        self.assertIn("localStorage.setItem('colon.roomSort'", HTML)
        self.assertIn("async function saveRoomOrder(keys)", HTML)
        self.assertIn("post('/api/room/order'", HTML)
        self.assertIn("function openRoomActionPop(el, key)", HTML)
        self.assertIn("data-room-menu", HTML)
        self.assertIn("data-ra=\"up\"", HTML)
        self.assertIn("data-ra=\"down\"", HTML)
        # 侧栏信息降噪：成员折叠、额度折叠、窄窗收起成员区
        self.assertIn("membersExpanded: false", HTML)
        self.assertIn("'展开全部 ' + members.length + ' 位'", HTML)
        self.assertIn('<details class="quota" id="quotaCard"', HTML)
        self.assertIn("colon.quotaOpen", HTML)
        self.assertIn("aside .asec + .asec{display:none}", HTML)
        # 大厅/房间页状态 chip 与房间设置下拉
        self.assertIn('class="chip phase-chip"', HTML)
        self.assertIn('id="rmPhase"', HTML)
        self.assertIn('id="roomSortBtn"', HTML)
        self.assertIn("拖拽房间或菜单上移/下移", HTML)

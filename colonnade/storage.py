#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""回廊自身目录（COLON_HOME）的存储统计与安全清理。

边界：
- 只扫描/清理 COLON_HOME 内部：uploads、logs、SQLite；不碰项目目录、外部文件路径、Agent 工作目录。
- 上传图片是唯一纳管的二进制内容；消息里的 {type:file, path} 只是指针，绝不清理。
- 安全清理只清理：
  1) 未被任何消息引用、且超过保留期的孤儿上传（草稿/失效上传）；
  2) uploads/rooms 下未登记且超过保留期的遗留文件；
  3) 旧版平铺在 uploads/ 顶层、新版本不再使用的遗留文件；
  4) logs/ 下超过保留期的旧日志（当前 hub.log 保留）；
  5) SQLite 删除后 VACUUM/checkpoint。
- 已归档房间与房间内已引用图片不在这里删除；只能由人走「归档 → 永久删除房间」明确确认。
"""

import json
import os
import re
import sqlite3
import time
from pathlib import Path

from . import core

INTERVAL_SECONDS = {"daily": 86400, "weekly": 7 * 86400, "monthly": 30 * 86400}
_UPLOAD_URL_RE = re.compile(r"/uploads/([0-9a-f]{16})(?:[?#/]|$)")


def fmt_bytes(n):
    n = float(n or 0)
    if n < 1024:
        return "%d B" % int(n)
    if n < 1024 * 1024:
        return "%.1f KB" % (n / 1024.0)
    if n < 1024 * 1024 * 1024:
        return "%.2f MB" % (n / 1024.0 / 1024.0)
    return "%.2f GB" % (n / 1024.0 / 1024.0 / 1024.0)


def _parse_ts(s):
    if not s:
        return None
    text = str(s).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return time.mktime(time.strptime(text[:19], fmt))
        except ValueError:
            continue
    return None


def _clamp_days(val):
    try:
        d = int(val)
    except (TypeError, ValueError):
        d = 7
    return max(1, min(365, d))


def _walk_files(root):
    """遍历普通文件（不跟随符号链接），返回 [(path, size, mtime)]。"""
    out = []
    root = Path(root)
    if not root.exists() or root.is_symlink():
        return out
    for dirpath, dirnames, filenames in os.walk(str(root), followlinks=False):
        base = Path(dirpath)
        dirnames[:] = [d for d in dirnames if not (base / d).is_symlink()]
        for fn in filenames:
            p = base / fn
            try:
                if p.is_symlink() or not p.is_file():
                    continue
                st = p.stat()
            except OSError:
                continue
            out.append((p, int(st.st_size), float(st.st_mtime)))
    return out


def _dir_bytes(root):
    return sum(sz for _, sz, _ in _walk_files(root))


def _safe_remove(path, allowed_root):
    """只删除 allowed_root 内的普通文件；符号链接/越界路径一律不动。"""
    try:
        path = Path(path)
        if path.is_symlink() or not path.is_file():
            return 0
        root = Path(allowed_root).resolve()
        rp = path.resolve()
        if rp == root or root not in rp.parents:
            return 0
        size = path.stat().st_size
        path.unlink()
        return size
    except OSError:
        return 0


def _referenced_ids(conn):
    ids = set()
    rows = conn.execute(
        "SELECT refs FROM messages WHERE refs IS NOT NULL AND refs LIKE '%/uploads/%'"
    ).fetchall()
    for r in rows:
        try:
            refs = json.loads(r["refs"])
        except Exception:
            continue
        if not isinstance(refs, list):
            continue
        for ref in refs:
            urls = []
            if isinstance(ref, str):
                urls.append(ref)
            elif isinstance(ref, dict) and isinstance(ref.get("url"), str):
                urls.append(ref["url"])
            for u in urls:
                for m in _UPLOAD_URL_RE.finditer(u):
                    ids.add(m.group(1))
    return ids


def _db_size():
    total = 0
    for p in (core.DB_PATH, Path(str(core.DB_PATH) + "-wal"), Path(str(core.DB_PATH) + "-shm")):
        try:
            if p.is_file():
                total += p.stat().st_size
        except OSError:
            pass
    return total


def _scan_assets(conn):
    """汇总上传表、引用、孤儿、旧遗留文件；返回内部统计。"""
    referenced = _referenced_ids(conn)
    uploads = [dict(r) for r in conn.execute("SELECT * FROM uploads ORDER BY created, id").fetchall()]
    by_id = {u["id"]: u for u in uploads}
    now = time.time()

    orphan_rows = []
    for u in uploads:
        if u["id"] in referenced:
            continue
        path = core.upload_file_path(u["id"], u["project_id"], u["ext"])
        exists = path.is_file()
        try:
            mtime = path.stat().st_mtime if exists else (_parse_ts(u.get("created")) or 0)
        except OSError:
            mtime = _parse_ts(u.get("created")) or 0
        orphan_rows.append({
            "id": u["id"], "project_id": u["project_id"], "size": int(u.get("size") or 0),
            "created": u.get("created") or "", "status": u.get("status") or "draft",
            "exists": exists, "mtime": mtime,
        })

    unregistered = []
    for p, size, mtime in _walk_files(core.upload_rooms_root()):
        stem = p.name.split(".", 1)[0] if "." in p.name else p.name
        if p.name.startswith(".upload-") or stem not in by_id:
            unregistered.append({"name": str(p.relative_to(core.upload_root())), "size": size,
                                 "mtime": mtime})
    orphans = []
    for o in orphan_rows:
        orphans.append({"kind": "row", "id": o["id"], "project_id": o["project_id"],
                        "size": o["size"], "created": o["created"], "status": o["status"],
                        "exists": o["exists"], "mtime": o["mtime"]})
    for u in unregistered:
        orphans.append({"kind": "file", "id": "", "project_id": None,
                        "size": u["size"], "created": "", "status": "unregistered",
                        "exists": True, "mtime": u["mtime"], "name": u["name"]})

    legacy = []
    upload_root = core.upload_root()
    if upload_root.exists():
        root_resolved = upload_root.resolve()
        for p, size, mtime in _walk_files(upload_root):
            try:
                rel = p.resolve().relative_to(root_resolved)
            except (ValueError, OSError):
                continue
            if rel.parts and rel.parts[0] == "rooms":
                continue
            legacy.append({"name": str(rel), "size": size, "mtime": mtime})

    return {
        "referenced": referenced,
        "uploads": uploads,
        "by_id": by_id,
        "orphans": orphans,
        "orphan_rows": orphan_rows,
        "unregistered": unregistered,
        "legacy": legacy,
        "now": now,
    }


def _scan_logs():
    logs_root = core.HOME / "logs"
    items = []
    for p, size, mtime in _walk_files(logs_root):
        items.append({"name": p.name, "size": size, "mtime": mtime})
    return items


def report(older_than_days=None):
    """只读汇总存储占用、房间明细、可安全清理预览。"""
    settings = core.get_settings()
    days = _clamp_days(older_than_days if older_than_days is not None else settings.get("storage_retention_days", 7))
    cutoff = time.time() - days * 86400
    conn = core.connect()
    try:
        projects = [dict(r) for r in conn.execute("SELECT * FROM projects ORDER BY id").fetchall()]
        scan = _scan_assets(conn)
        rooms = []
        per_project_orphans = {}
        for o in scan["orphan_rows"]:
            per_project_orphans[o["project_id"]] = per_project_orphans.get(o["project_id"], 0) + 1
        for p in projects:
            pid = p["id"]
            m = conn.execute(
                "SELECT COUNT(*) AS c, MAX(ts) AS last FROM messages WHERE project_id=?", (pid,)
            ).fetchone()
            u = conn.execute(
                "SELECT COUNT(*) AS c, COALESCE(SUM(size),0) AS b FROM uploads WHERE project_id=?", (pid,)
            ).fetchone()
            t = conn.execute("SELECT COUNT(*) AS c FROM task_meta WHERE project_id=?", (pid,)).fetchone()
            c = conn.execute(
                "SELECT COUNT(*) AS c FROM task_closed tc "
                "JOIN task_meta tm ON tm.project_id=tc.project_id AND tm.thread=tc.thread "
                "WHERE tc.project_id=?", (pid,)
            ).fetchone()
            rooms.append({
                "id": pid, "key": p["key"], "name": p["name"],
                "archived": bool(p.get("archived_at")), "archived_at": p.get("archived_at") or "",
                "messages": int(m["c"] or 0), "last_ts": m["last"] or "",
                "tasks": int(t["c"] or 0), "closed_tasks": int(c["c"] or 0),
                "uploads": int(u["c"] or 0), "upload_bytes": int(u["b"] or 0),
                "orphan_uploads": int(per_project_orphans.get(pid, 0)),
            })

        orphans_cleanable = [o for o in scan["orphans"] if (o["mtime"] or 0) <= cutoff]
        legacy_cleanable = [l for l in scan["legacy"] if l["mtime"] <= cutoff]
        logs = _scan_logs()
        logs_cleanable = [l for l in logs if l["name"] != "hub.log" and l["mtime"] <= cutoff]

        upload_total = _dir_bytes(core.upload_root())
        log_total = sum(l["size"] for l in logs)
        handoffs_total = _dir_bytes(core.HOME / "handoffs")
        backups_total = _dir_bytes(core.HOME / "backups")
        db_bytes = _db_size()
        total = _dir_bytes(core.HOME)
        other = max(0, total - upload_total - log_total - handoffs_total - backups_total - db_bytes)

        return {
            "ok": True,
            "home": str(core.HOME),
            "total_bytes": total,
            "categories": {
                "uploads": upload_total, "db": db_bytes, "logs": log_total,
                "handoffs": handoffs_total, "backups": backups_total, "other": other,
            },
            "uploads": {
                "files": len(_walk_files(core.upload_root())),
                "bytes": upload_total,
                "registered": len(scan["uploads"]),
                "registered_bytes": sum(int(u.get("size") or 0) for u in scan["uploads"]),
                "referenced": len(scan["referenced"]),
            },
            "rooms": rooms,
            "older_than_days": days,
            "orphans": {
                "count": len(scan["orphans"]),
                "bytes": sum(o["size"] for o in scan["orphans"]),
                "cleanable_count": len(orphans_cleanable),
                "cleanable_bytes": sum(o["size"] for o in orphans_cleanable),
                "items": sorted(scan["orphans"], key=lambda x: -x["size"])[:30],
            },
            "legacy": {
                "count": len(scan["legacy"]),
                "bytes": sum(l["size"] for l in scan["legacy"]),
                "cleanable_count": len(legacy_cleanable),
                "cleanable_bytes": sum(l["size"] for l in legacy_cleanable),
                "items": sorted(scan["legacy"], key=lambda x: -x["size"])[:30],
            },
            "logs": {
                "files": len(logs), "bytes": log_total,
                "cleanable_count": len(logs_cleanable),
                "cleanable_bytes": sum(l["size"] for l in logs_cleanable),
                "items": sorted(logs_cleanable, key=lambda x: -x["size"])[:20],
            },
            "cleanable_count": len(orphans_cleanable) + len(legacy_cleanable) + len(logs_cleanable),
            "cleanable_bytes": (sum(o["size"] for o in orphans_cleanable)
                                 + sum(l["size"] for l in legacy_cleanable)
                                 + sum(l["size"] for l in logs_cleanable)),
            "settings": {
                "auto_clean": bool(settings.get("storage_auto_clean")),
                "retention_days": int(settings.get("storage_retention_days") or 7),
                "interval": settings.get("storage_clean_interval") or "daily",
                "last_clean": settings.get("storage_last_clean") or "",
            },
        }
    finally:
        conn.close()


def clean_safe(older_than_days=None, actor=None):
    """安全清理孤儿上传、旧遗留文件、旧日志；只允许人触发；不删已引用图片与归档房间。"""
    actor = core._require_human(actor, "执行", "存储清理")
    settings = core.get_settings()
    days = _clamp_days(older_than_days if older_than_days is not None else settings.get("storage_retention_days", 7))
    cutoff = time.time() - days * 86400
    removed = {
        "orphan_rows": 0, "orphan_files": 0, "upload_bytes": 0,
        "unregistered_files": 0, "legacy_files": 0, "legacy_bytes": 0,
        "log_files": 0, "log_bytes": 0,
    }
    conn = core.connect()
    try:
        scan = _scan_assets(conn)
        # 1) 孤儿上传记录：未被引用且过保留期；删除记录和对应文件
        for o in scan["orphan_rows"]:
            if (o["mtime"] or 0) > cutoff:
                continue
            u = scan["by_id"].get(o["id"])
            if not u:
                continue
            p = core.upload_file_path(u["id"], u["project_id"], u["ext"])
            freed = _safe_remove(p, core.upload_root())
            if freed:
                removed["orphan_files"] += 1
                removed["upload_bytes"] += freed
            conn.execute("DELETE FROM uploads WHERE id=?", (u["id"],))
            removed["orphan_rows"] += 1

        # 2) rooms 下未登记/失效临时文件
        for f in scan["unregistered"]:
            if f["mtime"] > cutoff:
                continue
            p = core.upload_root() / f["name"]
            freed = _safe_remove(p, core.upload_root())
            if freed:
                removed["unregistered_files"] += 1
                removed["upload_bytes"] += freed

        # 3) 旧版平铺在 uploads/ 顶层或非 rooms 目录的遗留文件
        for f in scan["legacy"]:
            if f["mtime"] > cutoff:
                continue
            p = core.upload_root() / f["name"]
            freed = _safe_remove(p, core.upload_root())
            if freed:
                removed["legacy_files"] += 1
                removed["legacy_bytes"] += freed

        # 4) 旧日志（保留当前 hub.log）
        logs_root = core.HOME / "logs"
        for f in _scan_logs():
            if f["name"] == "hub.log" or f["mtime"] > cutoff:
                continue
            freed = _safe_remove(logs_root / f["name"], logs_root)
            if freed:
                removed["log_files"] += 1
                removed["log_bytes"] += freed

        ts = core.now_str()
        conn.execute(
            "INSERT INTO settings(key, value) VALUES('storage_last_clean', ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (ts,)
        )
        conn.commit()
        vacuumed = False
        if removed["orphan_rows"] or removed["orphan_files"]:
            try:
                conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                conn.execute("VACUUM")
                vacuumed = True
            except sqlite3.OperationalError:
                vacuumed = False
        freed_total = removed["upload_bytes"] + removed["legacy_bytes"] + removed["log_bytes"]
        return {"ok": True, "older_than_days": days, "actor": actor, "at": ts,
                "removed": removed, "freed_bytes": freed_total, "vacuumed": vacuumed}
    finally:
        conn.close()


def auto_clean_if_due(now=None):
    """后台调度入口：设置开启且到达周期才执行；错过启动会自然补跑。"""
    settings = core.get_settings()
    if not settings.get("storage_auto_clean"):
        return None
    interval = settings.get("storage_clean_interval") or "daily"
    seconds = INTERVAL_SECONDS.get(interval, 86400)
    last = _parse_ts(settings.get("storage_last_clean") or "")
    now = time.time() if now is None else float(now)
    if last and (now - last) < seconds:
        return None
    return clean_safe(settings.get("storage_retention_days") or 7, actor=core.RESERVED_HUMAN)

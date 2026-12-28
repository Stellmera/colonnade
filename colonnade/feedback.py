#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""回廊 · 反馈代理

回廊本地页面不直接跨域请求反馈服务，而是提交到本机 /api/feedback，
由服务端统一校验并转发到西窗反馈收集接口，同时写入 source=回廊。
"""

import json
import os
import socket
import urllib.error
import urllib.request
from datetime import datetime, timezone

from . import __version__

FEEDBACK_URL = os.environ.get("COLON_FEEDBACK_URL", "https://docket.stellmera.com/api/feedback")
FEEDBACK_SOURCE = "回廊"
FEEDBACK_TYPES = ("feature", "experience", "bug", "other")
MAX_CONTENT = 2000
MAX_CONTACT = 200
MAX_VERSION = 40
MAX_OS = 120
TIMEOUT = 12


def _err(msg, code):
    return {"ok": False, "error": msg, "code": code}


def _trim(value, limit):
    if value is None:
        return ""
    return " ".join(str(value).split()).strip()[:limit]


def _now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _post_json(url, payload, timeout):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": "Colonnade/" + __version__,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", "replace")
    return json.loads(raw) if raw.strip() else {}


def submit(payload, post=None, url=None):
    """校验并提交一条反馈；返回前端可直接消费的 dict。"""
    if not isinstance(payload, dict):
        return _err("反馈内容格式不正确", "bad_request")
    content = str(payload.get("content") or "").strip()
    if not content:
        return _err("先写点内容再发送", "empty_content")
    if len(content) > MAX_CONTENT:
        return _err("反馈内容最多 %d 字" % MAX_CONTENT, "too_long")

    ftype = str(payload.get("type") or "other").strip().lower()
    if ftype not in FEEDBACK_TYPES:
        ftype = "other"

    contact = _trim(payload.get("contact"), MAX_CONTACT) or None
    # 产品名与版本、系统 / 浏览器信息始终随反馈附带，不提供关闭选项。
    app_version = _trim(__version__, MAX_VERSION)
    os_version = _trim(payload.get("os_version"), MAX_OS) or None

    data = {
        "type": ftype,
        "content": content,
        "contact": contact,
        "app_version": app_version,
        "os_version": os_version,
        "source": FEEDBACK_SOURCE,
        "ts": _now_iso(),
    }
    sender = post or _post_json
    try:
        res = sender(url or FEEDBACK_URL, data, TIMEOUT)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            return _err("发送太频繁了，稍后再试。", "rate_limited")
        return _err("反馈服务暂时不可用（HTTP %d）" % e.code, "upstream_error")
    except (socket.timeout, TimeoutError):
        return _err("连接反馈服务超时，请稍后再试或改用邮件。", "timeout")
    except urllib.error.URLError as e:
        if isinstance(e.reason, (socket.timeout, TimeoutError)):
            return _err("连接反馈服务超时，请稍后再试或改用邮件。", "timeout")
        return _err("连不上反馈服务，请稍后再试或改用邮件。", "network_error")
    except ValueError:
        return _err("反馈服务返回异常，请稍后再试或改用邮件。", "bad_response")

    if not isinstance(res, dict) or not res.get("ok"):
        if isinstance(res, dict) and res.get("error") == "rate_limited":
            return _err("发送太频繁了，稍后再试。", "rate_limited")
        return _err("反馈服务没有受理，请稍后再试或改用邮件。", "upstream_error")

    fb_id = str(res.get("id") or "").strip()[:40]
    return {"ok": True, "id": fb_id, "source": FEEDBACK_SOURCE}
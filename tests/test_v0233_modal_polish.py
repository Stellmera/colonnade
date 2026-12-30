import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from colonnade import server  # noqa: E402

HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")
SERVER = (ROOT / "colonnade" / "server.py").read_text(encoding="utf-8")


class ModalPolishV0233Test(unittest.TestCase):
    def test_tabs_are_card_like_options_with_icons(self):
        self.assertIn(".rs-tabs{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:8px;width:100%}", HTML)
        self.assertIn(".rs-tab{height:38px;padding:0 12px;border:1px solid var(--line);border-radius:10px;", HTML)
        self.assertIn("font-size:13px;font-weight:500", HTML)
        self.assertIn(".rs-tab.on{border-color:var(--accent);background:var(--accent-soft);color:var(--accent-2);font-weight:600;", HTML)
        self.assertIn("const TAB_ICONS = {", HTML)
        self.assertIn('<span class="rs-tab-ico" aria-hidden="true">${TAB_ICONS[t[0]]}</span><span>${t[1]}</span>', HTML)

    def test_name_hint_and_length_validation(self):
        self.assertIn('id="rmName" maxlength="24"', HTML)
        self.assertIn('<div class="rs-hint rs-name-hint">房间总名称，2-24 个字之间。</div>', HTML)
        self.assertIn("if (name.length < 2 || name.length > 24)", HTML)
        self.assertIn("房间名称要在 2-24 个字之间", HTML)

    def test_key_hint_shortened_and_command_box_removed(self):
        self.assertIn('<div class="rs-hint rs-key-hint">Key（英文 / 拼音 / 中文）是房间唯一标识，用在命令里。</div>', HTML)
        self.assertNotIn("之后可以来这里改", HTML)
        self.assertNotIn("rs-code", HTML)
        self.assertNotIn("--as @你的名字 --project key send</code>", HTML)

    def test_directory_picker_button_and_hint(self):
        self.assertIn('id="rmPickDir"', HTML)
        self.assertIn('class="rs-pick-label">选择目录</span>', HTML)
        self.assertIn('id="rmRootHint">选择或者填写路径，只作备注与提示，告诉 Agent 这个房间对应本地哪个目录内的文件资料。', HTML)
        self.assertIn("const FOLDER_SVG = '<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"currentColor\" stroke-width=\"1.8\"", HTML)
        self.assertIn("post('/api/system/pick-folder', {})", HTML)
        self.assertIn('if u.path == "/api/system/pick-folder":', SERVER)
        self.assertIn('/usr/bin/osascript', SERVER)

    def test_pick_folder_darwin_success_strips_trailing_slash(self):
        proc = subprocess.CompletedProcess([], 0, stdout="/Users/me/项目/\n", stderr="")
        with mock.patch("sys.platform", "darwin"), mock.patch("subprocess.run", return_value=proc) as run:
            r = server.pick_folder()
        self.assertEqual(r, {"ok": True, "path": "/Users/me/项目"})
        self.assertEqual(run.call_args.args[0][0], "/usr/bin/osascript")

    def test_pick_folder_cancel_and_error(self):
        canceled = subprocess.CompletedProcess([], 1, stdout="", stderr="0:1: execution error: User canceled. (-128)")
        with mock.patch("sys.platform", "darwin"), mock.patch("subprocess.run", return_value=canceled):
            self.assertEqual(server.pick_folder(), {"ok": True, "canceled": True})
        failed = subprocess.CompletedProcess([], 1, stdout="", stderr="osascript: not allowed")
        with mock.patch("sys.platform", "darwin"), mock.patch("subprocess.run", return_value=failed):
            r = server.pick_folder()
        self.assertIn("error", r)
        self.assertIn("not allowed", r["hint"])

    def test_pick_folder_timeout_and_unsupported(self):
        with mock.patch("sys.platform", "darwin"), mock.patch("subprocess.run", side_effect=subprocess.TimeoutExpired([], 300)):
            r = server.pick_folder()
        self.assertIn("超时", r["error"])
        with mock.patch("sys.platform", "linux"), mock.patch("shutil.which", return_value=None):
            r = server.pick_folder()
        self.assertIn("不支持", r["error"])


if __name__ == "__main__":
    unittest.main()

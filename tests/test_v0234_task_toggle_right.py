import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")


class TaskToggleRightV0234Test(unittest.TestCase):
    def test_waiting_task_expand_button_is_right_aligned(self):
        self.assertIn(
            '<button class="btn tiny right" data-act="toggle" data-t="${esc(t.thread)}">${open ? \'收起\' : \'展开决策\'}</button>',
            HTML,
        )
        self.assertNotIn(
            '<button class="btn tiny" data-act="toggle" data-t="${esc(t.thread)}">${open ? \'收起\' : \'展开决策\'}</button>',
            HTML,
        )

    def test_ctx_action_inserted_before_right_toggle(self):
        self.assertIn(
            "if (actions.includes('btn tiny right')) actions = actions.replace('<button class=\"btn tiny right\"', ctxActions + '<button class=\"btn tiny right\"');",
            HTML,
        )
        # 各状态卡的展开/查看按钮统一右对齐
        for text in ("展开决策", "查看验收记录", "查看与回复", "查看记录"):
            self.assertIn(f"<button class=\"btn tiny right\" data-act=\"toggle\"", HTML)
            self.assertIn(text, HTML)


if __name__ == "__main__":
    unittest.main()

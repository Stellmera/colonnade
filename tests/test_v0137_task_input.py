#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v0.1.37 任务回复输入框：有内容切出不收起、自动增高 20vh、手动拖拽 50vh。"""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "colonnade" / "webui.html").read_text(encoding="utf-8")
WORKFLOW = (ROOT / "docs" / "workflow.md").read_text(encoding="utf-8")


class TaskInputV0137Test(unittest.TestCase):
    def test_reply_textarea_css_allows_manual_50vh(self):
        self.assertIn(".reply textarea{flex:1;min-height:40px;max-height:50vh;resize:vertical;overflow-y:auto}", HTML)
        self.assertIn('<textarea rows="1" data-draft=', HTML)

    def test_auto_grow_and_manual_cap_ratios(self):
        self.assertIn("const TASK_AUTO_RATIO = 0.20;", HTML)
        self.assertIn("const TASK_MANUAL_RATIO = 0.50;", HTML)
        self.assertIn("function taskAutoMaxH()", HTML)
        self.assertIn("function taskManualMaxH()", HTML)
        self.assertIn("function autoGrowTask(ta)", HTML)
        self.assertIn("function initTaskDraftInputs()", HTML)
        self.assertIn("initTaskDraftInputs();", HTML)
        self.assertIn("autoGrowTask(ta);", HTML)
        self.assertIn("else if (ta.dataset.draft) autoGrowTask(ta);", HTML)

    def test_manual_resize_tracked_and_reset(self):
        self.assertIn("state.draftHeights[ta.dataset.draft] = clamped;", HTML)
        self.assertIn("delete state.draftHeights[th];", HTML)
        self.assertIn("delete state.draftHeights[thread];", HTML)
        self.assertIn("pointerdown", HTML)
        self.assertIn("pointerup", HTML)
        self.assertIn("window.addEventListener('resize'", HTML)

    def test_blur_collapses_only_empty_task_inputs(self):
        self.assertIn("function taskDraftHasContent(thread){", HTML)
        self.assertIn("((state.taskRefs[thread] || []).length > 0)", HTML)
        self.assertIn("if (!taskDraftHasContent(th)) { state.expanded.delete(th); changed = true; }", HTML)
        self.assertIn("window.addEventListener('blur', collapseExpanded);", HTML)
        self.assertIn("if (document.hidden) collapseExpanded();", HTML)
        self.assertNotIn("切出窗口再回来默认全部收起", HTML)

    def test_workflow_docs_updated(self):
        self.assertIn("输入框有草稿或已附图片的任务保持展开，输入框为空的任务自动收起", WORKFLOW)
        self.assertIn("自动上限约为屏幕高度的 20%", WORKFLOW)
        self.assertIn("最高到屏幕高度的 50%", WORKFLOW)


if __name__ == "__main__":
    unittest.main()

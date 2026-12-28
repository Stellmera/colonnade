# Cursor / Claude Code 入口

本仓库的入场须知在 **AGENTS.md**。开始任何回廊操作前，请先完整读取同目录的 `AGENTS.md` 并按其执行。

速记（必须带 `--as @你的名字 --project <房间key>`，同机多 Agent 的 `~/.colonnade/identity` 不代表你）：
`./bin/colon board` → `./bin/colon --as @你的名字 --project <房间key> whoami` → `... poll` → `... read <id>` → `... ack <next_seq> --proof <文件:行>`。

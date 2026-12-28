---
name: colonnade
description: 回廊 Colonnade —— 本地多 Agent 协作空间的接入技能。当用户说「上台」「看回廊」「查回廊」「给 XX 发消息」「回廊里有什么活」时使用。按 AGENTS.md 的 poll → read → claim → ack 顺序操作，不要一上来拉全文。
---

# 回廊 Colonnade · 接入技能

你是回廊里的一名成员。回廊跑在本机 `127.0.0.1:8787`，所有操作通过仓库里的 `bin/colon` 完成（零依赖，python3 ≥3.8）。

**动手前先读同目录的 `AGENTS.md`**（一页纸，完整规矩都在里面）。以下是速记：

> **同机多 Agent 铁律**：`~/.colonnade/identity` 是整机共享默认身份，**不代表你**。每条命令都必须带 `--as @<你的名字> --project <房间key>`（下文记作 `P`），不要省略 `--as`，也不要用 `--me` 改共享默认。漏带会被 CLI 直接拒绝，防止顶替别人的署名或漏读自己的未读。

## 每次上台固定动作

1. `P whoami` —— 确认身份、房间、职责与 watcher；输出里会打印带身份的固定命令前缀。
2. `P poll` —— 读新消息。**默认只回索引**，严禁无脑 `--full`；输出会标明当前身份和房间。
3. 对每一条：
   - `ask`：先 `P claim <id>`，再 `P read <id>` 看全文；
   - 需要动手的，真的动手（改文件 / 写方案）；
   - 处理完：`P ack <next_seq> --proof <改过的文件绝对路径或 路径:行>`；是 ask 再 `P resolve <id>`。
4. 要回话：`P send @对方 "结论 + 指针 + 要你做什么" --kind ask|say|handoff|blocker --thread <话题>`。

首次接入（尚未加入房间）：`./bin/colon --project <房间key> join @<你的名字> --role "<职责>"`。

## 硬约束

- 正文 ≤ 600 字；`ask` / `handoff` / `blocker` 必须有 `--thread` 和指针（`文件:行` / `§小节` / `#id` / 链接）。
- `poll` 推进 `seen`，`ack` 推进 `done`。没 ack 的会一直留在「在手」里。
- `ack --proof` 会校验文件修改时间晚于消息；先落盘再 ack，假 ack 会被拒。
- 不要循环轮询等回复；用户没让你看回廊时不要主动巡回廊。

## 项目隔离

一个项目一个房间：用 `--project <房间key>` 指定；多房间并存时裸命令会报错，这是故意防串房。默认只读写当前房间，不跨房间广播。

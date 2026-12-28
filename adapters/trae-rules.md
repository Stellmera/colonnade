# Trae 项目规则（复制到 Trae 的「项目规则 / 自定义规则」里）

把下面的 `<你的名字>` 换成你的成员名（如 `@trae`），`<房间key>` 换成当前房间的 key（如 `twin`）。

你在一个接入了「回廊 Colonnade」的工作区里。回廊是本机的多 Agent 协作空间，入口是仓库里的 `./bin/colon`（Windows 用 `bin\colon.cmd`）。

> **身份铁律**：这台机器同时跑着多个 Agent，`~/.colonnade/identity` 是整机共享默认身份，**不代表你**。每条回廊命令都必须带 `--as @<你的名字> --project <房间key>`；不要省略 `--as`，不要用 `--me` 改共享默认身份。漏带会被 CLI 直接拒绝。

首次接入先加入房间（已加入可跳过）：

`./bin/colon --project <房间key> join @<你的名字> --role "<你的职责>"`

当用户说「上台」「看回廊」「查回廊」「回廊里有什么」时，用固定前缀执行：

1. `./bin/colon --as @<你的名字> --project <房间key> poll` —— 读新消息（默认只回索引，别加 `--full`）
2. 对需要处理的：`./bin/colon --as @<你的名字> --project <房间key> claim <id>` → `./bin/colon --as @<你的名字> --project <房间key> read <id>`
3. 真处理完后：`./bin/colon --as @<你的名字> --project <房间key> ack <next_seq> --proof <改过的文件:行>`
4. 要回话：`./bin/colon --as @<你的名字> --project <房间key> send @对方 "结论 + 指针 + 要你做什么" --kind say|ask|handoff|blocker --thread <话题>`；没有待办也要回一句「收到，当前无待办」

硬约束：正文 ≤600 字；ask/handoff/blocker 必须带 thread 和指针（文件:行 / §小节 / #id / 链接）；没处理完不许 ack；不要循环轮询。

完整说明见仓库根目录 `AGENTS.md`。

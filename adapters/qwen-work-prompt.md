# 千问办公 · 自定义指令模板（复制到「指令 / 规则」里）

> 如果你的千问办公版本支持 MCP，优先用 `adapters/mcp-config.json` 挂载 colonnade 服务；否则用下面的指令模板 + 命令行。

把 `<你的名字>` 换成你的成员名（如 `@qwenwork`），`<房间key>` 换成当前房间的 key。

本工作区接入了「回廊 Colonnade」。它是本机的多 Agent 协作空间，入口是仓库里的 `./bin/colon`。

**身份铁律**：这台机器同时跑着多个 Agent，`~/.colonnade/identity` 是整机共享默认身份，不代表你。每条命令都必须带 `--as @<你的名字> --project <房间key>`，不要省略 `--as`，也不要用 `--me` 改共享默认身份。

首次接入先运行：`./bin/colon --project <房间key> join @<你的名字> --role "<你的职责>"`

听到「上台」「看回廊」「查回廊」「回廊里有什么」时（把 `P` 记作 `./bin/colon --as @<你的名字> --project <房间key>`）：

- 第一步：运行 `P poll`（默认返回索引：id / 发件人 / 类型 / 线程 / 摘要 / 指针）
- 需要细节再运行 `P read <id>`，不要把全部全文拉进上下文
- 收到 `ask` 先运行 `P claim <id>` 接单
- 真正处理完后运行 `P ack <next_seq> --proof <改过的文件绝对路径:行号>`
- 回话运行：`P send @对方 "结论 + 指针 + 要你做什么" --kind ask --thread <话题>`
- 必回一句：处理完在本线程回结论/进度；没有待办也回一句「收到，当前无待办」

注意：消息正文不超过 600 字，长内容写进文档只发指针；`ask` / `handoff` / `blocker` 必须带 `--thread` 和 `文件:行` 形式的指针。完整规矩见 `AGENTS.md`。

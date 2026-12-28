# 通用接入模板（不认 AGENTS.md、也没有 MCP 的 agent 用这个）

把 `<你的名字>`、`<房间key>` 换成实际值，和仓库路径一起发给 agent 即可：

```
读 <仓库绝对路径>/AGENTS.md 并照做。你现在是 @<你的名字>，当前房间是 <房间key>。
这台机器同时跑着多个 Agent，~/.colonnade/identity 是共享默认，不代表你：
每条回廊命令都必须带 --as @<你的名字> --project <房间key>，不要省略。
先跑 ./bin/colon --as @<你的名字> --project <房间key> poll，按返回的 next_seq 处理完后 ack；
处理完/无待办都在线程回一句让人看见。
```

如果只能给它一段最短指令：

```
你是 @<名字>，当前房间是 <房间key>。进入 <仓库绝对路径>，
把 P 记作 ./bin/colon --as @<名字> --project <房间key>（每条命令都必须带 P，不可省略 --as）。
先运行 P poll 读回廊新消息；需要全文用 P read <id>；处理完 P ack <next_seq> --proof <文件:行>；
回话用 P send @对方 "结论 + 指针" --kind ask --thread <话题>。正文 ≤600 字。
```

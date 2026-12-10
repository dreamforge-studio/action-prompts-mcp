# 测试账号方案（供 Muse 审核用）

## 结论先行：不需要测试账号

本服务**没有任何账号体系**：无注册、无登录、无 API Key、无付费墙。
Muse 的审核方无需任何凭证即可直接调用全部 4 个工具。

## 审核方如何验证（写进表单“测试账号”栏的文字）

> No test account is required. The service has no accounts, no login, and no API key.
> The MCP endpoint is public HTTPS; reviewers can call all four tools directly.
> To verify end-to-end in under a minute:
>
> 1. `tools/list` — expect 4 tools, all annotated Read-only.
> 2. `call generate_action_prompts` with:
>    `{"text": "沈砚侧脸冷笑，抬手抚额。", "mode": "daily"}`
>    — expect 3 shots back, each with a Chinese video prompt, an English generation
>    prompt, a still-frame prompt, and a self-check list.
> 3. `call list_modes` — expect 6 modes and the verb-lexicon counts.
> 4. `call get_sample` — returns the built-in sample script.
>
> Full verified outputs (byte-identical to the local CLI generator) are in the
> service repository under `tests/TRANSCRIPT.md` and `tests/fixtures/`.

中文对照（给 REN 看）：
> 不需要测试账号。本服务没有账号、没有登录、没有 API Key。
> MCP 端点是公开 HTTPS，审核方直接调 4 个工具即可。
> 最快验证路径：`list_modes` 看 6 种模式 → `generate_action_prompts` 用
> “沈砚侧脸冷笑，抬手抚额。”（daily 模式）应返回 3 镜 → `get_sample` 取内置小样。
> 完整实测记录在仓库 `tests/TRANSCRIPT.md` 与 `tests/fixtures/`。

## 若审核方坚持要一个“测试账号”字段

- 填 `N/A — no accounts exist for this service`，并附上面那段验证步骤。
- 不要为应付表单现编一个账号密码——服务根本不校验任何凭证，编了反而误导审核。

## 注意事项

- 免费档托管（Render）首次调用有约 1 分钟冷启动：15 分钟无流量后休眠，
  下一次请求约 60 秒唤醒。请审核方首次调用时放宽超时，或先调一次 `list_modes` 预热。
- 服务是只读的：不写任何外部系统、不存用户数据（内存 run 存储，进程重启即丢弃）。
  审核方可以反复调用，不会产生副作用。

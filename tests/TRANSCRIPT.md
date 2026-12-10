# 测试记录（TRANSCRIPT）

服务：action-prompt-generator MCP 服务（`~/workspace/tools/mcp-action-prompts/`）
日期：2026-12-10（CST）
环境：本机 Linux VM；Python 3；官方 MCP Python SDK `mcp==2.3.0`（`~/workspace/tools/mcp-action-prompts/.venv/`）
服务端：`server.py`，Streamable HTTP，默认 `127.0.0.1:8000/mcp`
测试客户端：`tests/test_client.py`（SDK 客户端，对服务端子进程发起真实 MCP 调用）

## 1. 服务启动与协议握手（curl 实测）

`POST /mcp` 发送 `initialize`，返回 HTTP 200，SSE 流，`serverInfo.name = "action-prompts"`，
`protocolVersion = 2025-06-18`。握手通过。

## 2. 工具清单（tools/list）

返回 4 个工具，全部标注 Read-only（`ToolAnnotations(read_only_hint=True)`）：

| 工具 | 用途 |
|---|---|
| `generate_action_prompts` | 文本 → 动作提示词（中文视频版＋英文生成版＋静帧版＋自检表） |
| `list_modes` | 列出全部模式、动词库规模、自检表 |
| `get_sample` | 返回内置小样原文（《数据入道》冷开场） |
| `edit_shot` | 对已生成的一镜做单字段改稿 |

## 3. 与 CLI 生成器逐字一致性（核心验收）

对照基准：直接跑 CLI 生成器（`scripts/action_prompt_gen.py`）同一输入产出的 `out.json` / `out.md`。

| # | 检查 | 结果 |
|---|---|---|
| 1 | `get_sample` 返回小样原文，与 `samples/input-coldopen.txt` 一致 | ✅ PASS |
| 2 | `generate_action_prompts`（duanju 模式，小样全文）→ JSON 与 CLI `out.json` 对象相等 | ✅ PASS |
| 3 | 同上 → JSON 序列化字符串与 CLI `out.json` 逐字相等 | ✅ PASS |
| 4 | 同上 → Markdown 与 CLI `out.md` 逐字相等（8 镜 / 22 秒 / 自检 0 项告警） | ✅ PASS |
| 5 | `generate_action_prompts`（fight 模式）→ JSON 与 Markdown 均与 CLI 逐字相等（8 镜 / 21 秒 / 0 项告警） | ✅ PASS |
| 6 | `generate_action_prompts`（daily 模式，单句“沈砚侧脸冷笑，抬手抚额。”）→ 3 镜，结构正常 | ✅ PASS |
| 7 | `list_modes` → 6 种模式 / 137 个动词 / 9 类动作 / 14 种情绪 / 自检表 14 项 | ✅ PASS |
| 8 | `edit_shot`（run_id 有效，shot 5，`movement=推镜`）→ JSON 与 Markdown 均与 CLI `--edit` 输出逐字相等，其余 7 镜字节级未变 | ✅ PASS |
| 9 | 错误输入 → 全部返回 `is_error`：非法 mode、空文本、不存在的 run_id、不存在的 shot_id | ✅ PASS（4 项） |

**合计：19 项检查全部通过（0 失败）。**

## 4. 产物（fixtures）

`tests/fixtures/`：`tools-list.json`、`mcp-duanju.json`、`mcp-fight.json`、`mcp-edit.json`
（均为本次实测真实返回，可与 CLI 输出逐字比对）。

## 5. 已知差异 / 注意事项（非服务端 bug）

- CLI `--edit` 不带 `--input` 会崩（`KeyError: 'auto'`，era 未解析）；实测均按 SKILL.md 带 `--input` 调用。
- CLI `--edit` 重组被改一镜时不带 era 后缀、承接链与英文版对白/era，且不更新 `prompt_still`；
  `edit_shot` 为保证与 CLI 逐字一致，原样复现了该行为。
- 代码自检表为 14 项；SKILL.md v1.1.0 正文写 16 项，以代码实际返回的 14 项为准。
- `edit_shot` 的 `character` 参数默认 `shenyan`，与 CLI `--edit` 默认一致。
- 服务端运行态为内存存储（run_id → 生成结果），进程重启后 run 消失；无任何落盘、无外部调用。

## 6. 崩溃输入韧性验证（2026-12-10 补充；同日已修，见下）

- 输入 `他站在雨里，抬头望着城楼，一动不动。`（duanju 模式）曾让 CLI 生成器本身崩溃
  （`UnboundLocalError: sent_subject`，生成器 bug）。
- 经 MCP 调用同一输入：工具曾返回 `is_error = True`，内容 `Error executing tool generate_action_prompts`；
  服务进程不死，随后 `list_modes` 调用正常返回。结论：坏输入只影响当次调用，不拖垮服务。
- 进程信号：SIGTERM 正常退出，退出码 143（128+15，uvicorn 常规行为）；部署方按常规启停即可。

## 7. 修复验证（2026-12-10，REN 已点头修）

- 根因：`split_units` 首遍动词循环里 `sent_subject` 只在“动词前片段含已知名词”时才赋值；
  首句首动词前无已知名词（如“他站在雨里”里的“他”）时变量未绑定即被引用。
  实际六模式全崩（不只 duanju/suspense），因崩溃点在模式无关的拆分层。
- 修复：`scripts/action_prompt_gen.py` 的 `split_units` 开头加一行 `sent_subject = subject`
  （默认人物兜底；有已知名词时仍按原规则覆盖；跨句沿用上一镜主语的行为不变）。
  只改这一处，未改其他行为、文案与输出格式。
- 验证：崩溃输入六模式全部正常出结果（duanju 1 镜/3 秒、suspense 1 镜/4 秒，主体回落默认人物
  沈砚，自检 0 项告警）；既有小样（冷开场 duanju/fight、daily 单句）与修前输出逐字一致；
  19 项比对重跑 19/19 全部通过（本文件 §3–§4 结论不变，对照基准为修后 CLI）；
  MCP 调用崩溃输入（duanju/suspense）现正常返回，与 CLI 逐字一致（一次性验证脚本 /tmp/verify-crash-fix-mcp.py）。
- 本节原“生成器 bug”条目已修，README 已知问题第 1 条同步标为已修。

## 8. 仓库自包含改造验证（2026-12-10，GitHub 推送前）

- 改造：生成器 `action_prompt_gen.py`（v1.1.1 已修版）与 `verb_lexicon.json`、
  小样 `input-coldopen.txt` 从技能目录逐字复制进仓库 `vendor/`（md5 与原件一致，
  见 vendor/README.md）；`server.py` 的 import 与小样路径改指 `vendor/`，
  `Dockerfile` 的 COPY 改为仓库根上下文，`render.yaml` 的 `dockerfilePath` 改为
  `./Dockerfile`。生成器逻辑未改。
- 验证：
  - 内联 CLI 与技能 CLI 输出逐字一致：冷开场 duanju/fight、daily 单句「沈砚侧脸冷笑，抬手抚额。」
    三组 `diff -r` 完全一致。
  - 崩溃输入「他站在雨里，抬头望着城楼，一动不动。」六模式：内联 CLI 全部正常出结果；
    走 MCP 六模式全部正常返回，且与 CLI `out.json` 对象相等（一次性验证脚本
    /tmp/verify-crash-mcp.py，6/6 PASS）。
  - 19 项比对重跑（`tests/test_client.py`，对照基准为技能 CLI）：19/19 全部通过，
    退出码 0；本文件 §3–§4 结论不变。
- 仓库：https://github.com/dreamforge-studio/action-prompts-mcp（公开，个人账号
  dreamforge-studio 名下；该账号不属于任何组织，所谓 dreamforge-studio“组织”
  不存在，gh api user/orgs 为空、orgs/dreamforge-studio 404）。

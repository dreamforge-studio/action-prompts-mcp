# Action Prompts MCP 服务

把 `action-prompt-generator` 技能（确定性规则引擎，纯 Python 标准库，零外部 API）
包成远程 MCP 服务（Streamable HTTP），为提交到 **Meta Muse 连接器平台** 做准备。

仓库：https://github.com/dreamforge-studio/action-prompts-mcp

- 服务端：`server.py`，官方 MCP Python SDK `mcp==2.3.0`
- 生成器：`vendor/` 内联副本（从技能 v1.1.1 逐字复制，逻辑未改，md5 见 `vendor/README.md`），
  本仓库自包含，仓库根就是构建上下文，不依赖本机技能目录
- 工具：4 个，**全部 Read-only**（只算文本，不写文件、不调外部服务）

## 工具

| 工具 | 作用 |
|---|---|
| `generate_action_prompts(text, mode, era, character)` | 剧情文本 → 逐镜提示词：每镜中文视频版＋英文生成版＋静帧版＋14 项自检表；返回 `run_id` 供改稿 |
| `list_modes()` | 6 种模式（duanju / fight / daily / voiceover / daihuo / suspense）、时代锚、词库规模 |
| `get_sample()` | 内置小样《数据入道》冷开场原文＋预期结果（duanju 8 镜/22 秒、fight 8 镜/21 秒） |
| `edit_shot(run_id, shot_id, set, character="shenyan")` | 对某次出稿单镜改稿，其余镜逐字不动 |

## 快速启动（本地）

```bash
cd ~/workspace/tools/mcp-action-prompts
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python server.py            # http://127.0.0.1:8000/mcp
# 对外绑：.venv/bin/python server.py --host 0.0.0.0 --port 8000
# 环境变量 MCP_HOST / MCP_PORT 同样有效
```

验证握手：

```bash
curl -s -X POST http://127.0.0.1:8000/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"curl","version":"0"}}}'
# 应返回 HTTP 200，SSE 流，serverInfo.name = "action-prompts"
```

## 测试

```bash
cd ~/workspace/tools/mcp-action-prompts
.venv/bin/python tests/test_client.py
```

实测记录：`tests/TRANSCRIPT.md`——**19 项检查全部通过**：
MCP 输出与 CLI 生成器 `out.json` / `out.md` 逐字一致
（duanju 8 镜/22 秒、fight 8 镜/21 秒、自检 0 告警；edit_shot 其余 7 镜字节级未变；
4 类错误输入均返回 `is_error`）。
fixtures 在 `tests/fixtures/`。

## 部署（未部署，只备料）

仓库已在 GitHub：https://github.com/dreamforge-studio/action-prompts-mcp（公开）。
Render 部署仍待 REN 的 Render 账号（注册账号 → 连本仓库 → 按 `render.yaml` 部署），
不在本次做。

托管对比结论见 `docs/hosting-comparison.md`：

- **首选 Render 免费档**（$0，不用绑卡）：`Dockerfile` 与 `render.yaml` 已备好；
  部署步骤与要 REN 做的事见对比文档。15 分钟无流量休眠、唤醒约 1 分钟，
  提交材料里已注明冷启动。
- 备选 A：Tailscale Funnel（$0、零新账号，但本沙箱 CLI 不支持 funnel 操作，
  须在真实 tailscaled 主机上开，且要 REN 在管理端开权限）。
- 备选 B：Cloudflare Named Tunnel（$0，但要动官网 DNS）。
- 出局：Fly.io（$5/月额度要绑卡，超额自动转 PAYG）、Hugging Face Spaces
  （Docker Space 须 PRO $9/月）、Cloudflare Quick Tunnel（不支持 SSE，MCP 跑不通）。

Docker 构建（构建上下文就是本仓库根）：

```bash
docker build -t action-prompts .
```

> 注意：Dockerfile 尚未实测构建（本机磁盘配额紧张，未拉取基础镜像）；
> 部署时先在部署方构建一次，构建失败先看 COPY 路径与构建上下文。

## 提交材料包（`submission/`，只备料，不提交）

| 文件 | 内容 |
|---|---|
| `examples.md` | 示例提示词 4 条＋改稿 1 条（中英对照，全部实测过） |
| `privacy-policy-draft.md` | 隐私政策草稿（中英，待填 3 处占位符后发布到官网） |
| `terms-of-service-draft.md` | 服务条款草稿（中英，同上） |
| `icon-requirements.md` | 512×512 图标要求说明（成品待制作） |
| `test-account-plan.md` | 测试账号方案：不需要测试账号（无账号体系）＋审核方 4 步验证法 |
| `muse-form-draft.md` | Muse 提交表单逐项填写稿＋提交前检查清单 |

提交须 REN 本人真人操作（platform.muse.ai）。

## 已知问题

1. **生成器 bug（在技能代码里，不在本服务）——已修（2026-12-10）**：输入 `他站在雨里，抬头望着城楼，一动不动。`
   曾让生成器崩溃（`UnboundLocalError: sent_subject`，实测六模式全崩）。根因：`split_units` 首遍动词循环里
   `sent_subject` 只在动词前片段含已知名词时才赋值，首句首动词前无已知名词时未绑定即被引用。
   修复：在 `split_units` 开头加一行 `sent_subject = subject` 兜底（有已知词时仍按原规则覆盖）。
   验证：崩溃输入六模式均正常出结果，既有小样与修前逐字一致，19 项比对重跑 19/19 通过，MCP 调用亦正常返回。
   详见 TRANSCRIPT.md §7。
2. CLI `--edit` 不带 `--input` 会崩（`KeyError: 'auto'`）；`edit_shot` 原样复现了 CLI
   `--edit` 的重组行为（被改一镜不带 era 后缀、承接链与英文版对白/era，`prompt_still` 不更新），
   为保逐字一致而有意为之，非本服务 bug。
3. 代码自检表 14 项；SKILL.md v1.1.0 正文称 16 项，代码未同步——服务返回代码实际的 14 项。
4. 服务端 run 存储只在内存：进程重启后旧 `run_id` 失效；无落盘、无外部调用。
5. SIGTERM 正常退出，退出码 143（uvicorn 常规行为）。

## 目录结构

```
action-prompts-mcp/           # 仓库根 = 构建上下文，自包含
├── server.py            # MCP 服务（237 行）
├── requirements.txt     # 仅 mcp==2.3.0
├── Dockerfile           # 部署镜像（构建上下文为仓库根）
├── render.yaml          # Render 免费档部署配置
├── LICENSE              # MIT（Dreamforge Studio）
├── README.md            # 本文件
├── vendor/              # 生成器内联副本（技能 v1.1.1 逐字复制，见 vendor/README.md）
│   ├── action_prompt_gen.py
│   ├── verb_lexicon.json
│   └── samples/input-coldopen.txt
├── docs/
│   └── hosting-comparison.md
├── submission/          # 提交材料包（见上表）
└── tests/
    ├── test_client.py   # SDK 客户端全量比对测试
    ├── TRANSCRIPT.md    # 测试记录（19 项全过＋韧性验证）
    └── fixtures/        # 实测返回产物
```

# Muse 连接器平台提交表单 · 逐项填写稿（草稿，不提交）

> 表单地址：platform.muse.ai（2026-12-10 核实）。提交须真人操作（REN 本人）。
> 本稿只备料；方括号 `[ ]` 内为待填/待定项，填实之前不要提交。

## 1. 基本信息

| 表单项 | 填写稿 |
|---|---|
| Connector / Integration 名称 | Action Prompts — 动作提示词生成器 |
| 一句话描述（英文） | Turns a short story text into shot-by-shot video-generation prompts (Chinese video prompt + English generation prompt + still-frame prompt + self-check list), deterministically, with no AI API calls. |
| 一句话描述（中文对照） | 把一段剧情文本拆成逐镜视频生成提示词（中文视频版＋英文生成版＋静帧版＋自检表），确定性规则引擎，零外部 API 调用。 |
| 类别 | Creativity / Video production（以表单实际下拉选项为准） |
| 开发者 / 工作室 | Dreamforge Studio |
| 官网 | https://dreamforgestudio.xyz |
| 工作邮箱 | a13259605262@gmail.com（REN 主邮箱，2026-12-10 已填实） |
| 图标 | 512×512 PNG 草稿：`submission/icon-512-draft.png`（128 KB，目验通过）；REN 2026-12-10“帮我填好”，即用此稿，不重出 |

## 2. MCP 端点

| 表单项 | 填写稿 |
|---|---|
| MCP server URL（Streamable HTTP） | [待填：部署后的公开 HTTPS 端点，形如 `https://<服务名>.onrender.com/mcp`；部署见 `docs/hosting-comparison.md` 首选 Render] |
| 传输方式 | Streamable HTTP（`POST /mcp`，SSE 回推） |
| 认证方式 | 无（公开端点，无 API Key、无登录） |
| 测试账号 | 不需要——见 `test-account-plan.md`（无账号体系；审核方直接调工具验证） |

## 3. 工具清单（全部 Read-only）

| 工具名 | 作用 | 标注 |
|---|---|---|
| `generate_action_prompts` | 文本 → 逐镜提示词（中文视频版＋英文生成版＋静帧版＋自检表），并返回 run_id 供改稿 | Read |
| `list_modes` | 列出 6 种模式（duanju / fight / daily / voiceover / daihuo / suspense）与词库规模 | Read |
| `get_sample` | 返回内置小样原文（《数据入道》冷开场） | Read |
| `edit_shot` | 对已生成的一镜做单字段改稿（其余镜不动） | Read |

注：4 个工具全部是只读——不写任何外部系统、不改任何用户数据、不发任何请求到第三方。
改稿（`edit_shot`）只改本次会话内存里的生成结果，不触碰用户在任何平台的真实数据。

## 4. 示例提示词（3–5 条，见 `examples.md` 全文）

1. 短剧冷开场（duanju）：沈砚背影万军列阵五句 → 8 镜 / 22 秒 / 0 告警。
2. 打斗场面（fight）：同一段开场改打斗模式 → 8 镜 / 21 秒 / 0 告警。
3. 日常单句（daily）：「沈砚侧脸冷笑，抬手抚额。」→ 3 镜。
4. 带货口播（daihuo）：精华按压两下 → 1 镜 / 3 秒 / 1 项提醒。
5. 改稿（edit_shot）：第 5 镜运镜改推镜，其余 7 镜字节级未变。

## 5. 政策链接

| 表单项 | 填写稿 |
|---|---|
| Privacy Policy URL | https://dreamforgestudio.xyz/privacy-action-prompts.html（已发布，2026-12-10 实测 200） |
| Terms of Service URL | https://dreamforgestudio.xyz/terms-action-prompts.html（已发布，2026-12-10 实测 200） |

## 6. “为什么比 Muse 自带浏览器更好用”（审核关注点，须如实写）

- Muse 自带浏览器能打开网页、读文章，但**不能**把一段剧情文本按固定规则拆成逐镜、
  带运镜/景别/时长/承接链/自检表的视频生成提示词；每次现想现写，格式不稳、数字不准、
  镜与镜之间没有承接关系。
- 本服务是确定性规则引擎：同一输入永远同一输出（已用 CLI 逐字比对验证，见
  `tests/TRANSCRIPT.md`，19 项检查全过）；内置 137 词动词库、6 种模式、14 项自检表，
  输出直接可用、可复核、可逐镜改稿。
- 全程零外部 API、零费用、零账号；一次调用即完成端到端任务（输入剧情 → 输出成套提示词），
  不需要用户再到别处拼凑格式。

## 7. 审核时间 / 分成

- 2026-12-10 核实：官方未公布审核时长与分成比例；提交后等通知，不做承诺。
- 若表单问 monetization：当前免费、无收费计划；将来如收费，走站外订阅，不在 Muse 内直接收费
  （Grok 侧的规则是禁站内直接收费；Muse 侧以表单实际条款为准，提交前再核）。

## 8. 提交前检查清单（逐项打勾才能点提交）

- [ ] MCP 端点已部署、公网可达、HTTPS 有效；用 `test-account-plan.md` 的 4 步验证过一遍
- [x] 隐私政策与服务条款已发布到 dreamforgestudio.xyz，链接可打开（2026-12-10 实测 200）
- [x] 512×512 图标已做好并上传/附上（用 icon-512-draft.png 草稿）
- [x] 工作邮箱已填且能收验证邮件（a13259605262@gmail.com）
- [ ] 示例提示词已按 `examples.md` 填入
- [ ] 工具全部标 Read（无 Write / Sensitive write）
- [ ] REN 本人点提交（须真人操作）

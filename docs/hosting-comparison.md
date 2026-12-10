# 托管方案对比（调研日期：2026-12-10）

目标：把 `action-prompt-generator` MCP 服务（Python、Streamable HTTP、`/mcp`、
纯标准库生成器＋`mcp==2.3.0`、无数据库、无外部 API、无密钥）长期跑在一个公开 HTTPS 端点上，
供 Meta Muse 连接器平台审核与用户调用。约束：零花费、零新账号优先；不部署、不花钱，只调研。

> 关键前提：MCP 的 Streamable HTTP 传输用 SSE（Server-Sent Events）回推消息，
> 托管方必须支持 SSE 长流。凡是不支持 SSE 的方案直接出局。

## 结论先行

| 排名 | 方案 | 月费 | 新账号 | 是否推荐 |
|---|---|---|---|---|
| **首选** | **Render 免费档** | $0 | 要 1 个（Render 账号，邮箱注册，不用绑卡） | ✅ 推荐：唯一真正 $0、稳定公网 URL、支持 Python + SSE 的现成方案 |
| 备选 A | Tailscale Funnel | $0 | 零（已在 REN 的 Tailscale 网络，设备名 muse） | ⚠️ 长期最省，但本沙箱 CLI 不支持 funnel 操作，需在真实 tailscaled 所在主机上开，且要 REN 在管理端开权限；本机须一直开机 |
| 备选 B | Cloudflare Named Tunnel | $0 | 要 1 个（Cloudflare 账号）＋域名 DNS 迁入 Cloudflare | ⚠️ 可行，但要动 dreamforgestudio.xyz 的 DNS，风险高于收益，排 Render 之后 |
| 出局 | Fly.io | 名义 $0，实际要绑卡 | 要 1 个 | ❌ 新 Free 计划（2026-11-23 上线）：无卡只有一次性 $1 额度（7 天）；$5/月要绑卡，超额自动转 PAYG 且整月按首分计费——有扣费风险 |
| 出局 | Hugging Face Spaces | Docker 须 $9/月 | 要 1 个 | ❌ 免费账号只能建静态 Space 与 2 个 ZeroGPU Gradio Space；Docker Space 须 PRO $9/月，本服务是 Docker/Python HTTP 服务，不免费 |
| 出局 | Cloudflare Quick Tunnel | $0 | 零 | ❌ 演示用：URL 每次随机、进程一停即失效，且明确不支持 SSE——MCP 直接跑不通 |

## 各方案细则

### 首选：Render 免费档

- 免费内容（2026-12-10 核实，来源 Render 官方文档与 2026-11/12 月多篇实测）：
  免费 Web Service，512MB 内存、不足 1 核 CPU；每个 workspace 每月 750 免费实例小时；
  31 天的月份共 744 小时，所以一个服务 24 小时开着也在额度内。
- 行为：15 分钟无入站流量后休眠，下一次请求约 1 分钟唤醒（冷启动）。无持久磁盘（本服务不需要）、
  单实例、SMTP 出站端口被封（本服务不需要）。
- 对本服务的影响：Muse 审核方首次调用可能遇到约 1 分钟冷启动；MCP 客户端一般能等，
  但须在提交材料里注明“首次调用约 60 秒唤醒”。可用每 14 分钟 ping 一次保活，
  但那样约烧掉 730/750 小时，基本占满额度、再无余量开第二个服务——建议不保活，接受冷启动。
- 部署方式：连 GitHub 仓库自动部署（或 Docker 镜像）。本包已备好 `Dockerfile` 与 `render.yaml`，
  只需把代码推到 GitHub 仓库再在 Render 点几下。
- **要 REN 做的事（停下等他定）**：
  1. 在 render.com 用邮箱注册一个 Render 账号（免费档不用绑卡）；
  2. 把本服务代码推到 GitHub（dreamforge-studio 组织下新建一个公开或私有仓库均可）；
  3. 在 Render 里新建 Web Service、连上该仓库、按 `render.yaml` 部署，拿到 `https://xxx.onrender.com`；
  4. 把该 URL 填进 Muse 提交表单的 MCP 端点栏。

### 备选 A：Tailscale Funnel（零新账号，但有前置条件）

- 原理：`tailscale funnel --bg --https=443 localhost:8000` 把本机 8000 端口经 Tailscale 中继
  发布到公网，得到固定 URL `https://muse.<tailnet>.ts.net`，Let's Encrypt 证书由本机持有，
  Tailscale 中继不做 TLS 终结、不看报文内容。公开给全网（知道 URL 就能访问——本服务是只读、
  无账号、无数据，可接受）；公网端口只允许 443/8443/10000。
- 优点：零新账号、零费用、URL 固定、永不休眠、支持 SSE。
- 前置条件（缺一不可，全是 REN/管理员侧的动作）：
  1. 在 Tailscale 管理端 DNS 页开启 MagicDNS 与 HTTPS Certificates；
  2. 在 Access Controls（tailnet policy）里给本机加 `funnel` 节点属性（双重 opt-in，默认关闭）；
  3. funnel 须在真正跑着 tailscaled 的主机上执行。
- **本沙箱实测限制（2026-12-10）**：本机的 `tailscale` 是运行时的受限封装，
  `tailscale funnel` 子命令不支持，且隧道不接受入站连接——funnel 不能从本容器里直接开。
  所以 Funnel 要落地，得在 tailscaled 真正运行的那台主机上操作，或由 REN 在他那边开。
  在没核实主机侧可行之前，Funnel 只能当备选，不能当首选。
- 另：本机须长期开机；重启后须重起 MCP 服务与 funnel（可写成开机自启脚本，部署时再定）。

### 备选 B：Cloudflare Named Tunnel（免费，但要动域名 DNS）

- 原理：本机跑 `cloudflared` 守护进程，出站连到 Cloudflare 边缘，
  `mcp.dreamforgestudio.xyz` 这类自选子域名经隧道回到本机 8000 端口；HTTPS 由 Cloudflare 终结；
  支持 SSE、无 200 并发上限、可跑成系统服务自动重连。
- 优点：$0、URL 固定且是自己的域名、稳定。
- 代价：要 1 个 Cloudflare 账号（免费档够用）＋域名 `dreamforgestudio.xyz` 的 DNS 须迁到 Cloudflare
  （改 nameserver）——动的是官网正在用的 DNS，操作有风险，且本机同样须长期开机。
- **要 REN 做的事**：注册 Cloudflare 账号、把域名 DNS 迁入、建隧道、装 cloudflared 并设开机自启。
  步骤比 Render 多，且动 DNS，所以排在 Render 之后。

### 出局：Fly.io（2026-11-23 新 Free 计划，绑卡才有月额度）

- 新 Free 计划：无卡只有一次性 $1 额度，7 天过期；绑卡后每月 $5 用量。
  一台最小 256MB Machine 24 小时开着约 $2.19/月，额度内装得下。
- 出局原因：$5 月额度要绑卡；一旦超 $5，整个组织自动转 PAYG，且**整月从第一分钱起全额计费**，
  没有消费上限/提醒。绑卡＋自动转付费的组合违反“不花钱、REN 不点头不动支付手段”的红线，
  不建议。

### 出局：Hugging Face Spaces（Docker 要 PRO $9/月）

- 免费 CPU Basic 硬件（2 vCPU / 16GB）本身 $0、48 小时无访问才休眠，看着很美，
  但 2026 年改规则后：免费账号只能建静态 Space 与最多 2 个 ZeroGPU Gradio Space；
  Gradio/Docker Space 须 PRO $9/月。本服务是 Docker 打包的 Python HTTP 服务，走不通免费路。
- 出局原因：要 $9/月，不符合零成本。

### 出局：Cloudflare Quick Tunnel（演示工具，MCP 跑不通）

- `cloudflared tunnel --url http://localhost:8000`，零账号、秒出公网 URL。
- 出局原因：URL 每次随机、进程一停即失效；官方明确**不支持 SSE**，
  而 MCP Streamable HTTP 依赖 SSE——服务根本跑不通；且无可用性保证。只适合临时演示。

## 部署前置清单（不管选哪个方案都要先有）

- [ ] 代码进 GitHub 仓库（Render/Cloudflare 部署用；Funnel 不需要）
- [ ] 公开 HTTPS 端点 URL（提交表单必填）
- [ ] 隐私政策与服务条款 URL（挂 dreamforgestudio.xyz，草稿见 `submission/`）
- [ ] 512×512 图标 PNG（要求见 `submission/icon-requirements.md`）
- [ ] 示例提示词 3–5 条（见 `submission/examples.md`）
- [ ] 测试账号方案：本服务无账号体系，审核方无需登录即可调用（见 `submission/test-account-plan.md`）

> 来源备注：Render / Fly.io / Hugging Face / Tailscale / Cloudflare 各档数据为 2026-12-10
> 网页检索核实（多为 2026-10 至 12 月的官方文档与实测文章）；各家免费档常变，
> 部署前须以官网 pricing/docs 页为准再核一次。

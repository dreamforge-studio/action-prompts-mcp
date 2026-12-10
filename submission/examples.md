# 示例提示词（供 Muse 连接器平台提交表单用）

服务：Action Prompts 动作提示词生成器（MCP）
说明：以下 4 条均为真实跑通过的输入与实测输出；前 3 条经 MCP 与 CLI 逐字比对验证，
第 4 条经 CLI 实测（MCP 与 CLI 同代码路径）。英文为表单填写用的对照翻译。

---

## 示例 1：短剧冷开场（duanju 模式）

**用户在 Muse 里说（中文）：**
> 用动作提示词生成器把这段短剧开场拆成可直接出图的镜头：
> 沈砚背影，拉远，万军列阵，脚下阵纹发光。
> 长老背影对万军，阵纹全景。
> 沈砚侧脸说：「我算过了。你们今天，赢不了。」
> 沈砚拔剑突刺，蓝色能量横贯万军。
> 黑场，片名「数据入道 / 十年前」。

**调 `generate_action_prompts` 的参数：**
`text` = 上面五句原文；`mode` = `duanju`；`era` = `auto`

**实测返回：** 8 镜 / 总时长 22 秒 / 自检 0 项须处理。
每镜含：中文视频版提示词、English generation prompt、静帧版提示词，
外加 14 项自检表（含动作幅度、承接链、字幕台词等核对项）。

**English version (for the form):**
> Turn this short-drama cold open into shot-by-shot image prompts I can generate directly:
> Shen Yan from behind, pulling back, ten thousand troops in formation, glowing array patterns underfoot.
> The elder from behind facing the army, full view of the array.
> Shen Yan in profile says: "I've calculated it. You won't win today."
> Shen Yan draws his sword and thrusts; blue energy cuts across the army.
> Black screen, title: "Data Enters the Dao / Ten Years Ago".
>
> Expected result: 8 shots, 22 seconds total, 0 checklist flags.

---

## 示例 2：打斗场面（fight 模式）

**用户在 Muse 里说（中文）：**
> 同样一段开场，改按打斗模式出提示词，要短镜、快切、命中写清接触点和身体反应。

**调 `generate_action_prompts` 的参数：**
`text` = 与示例 1 相同的五句原文；`mode` = `fight`；`era` = `auto`

**实测返回：** 8 镜 / 总时长 21 秒 / 自检 0 项须处理。
fight 模式强制单镜 2–3 秒、单秒主动作不超过 3 个、命中写接触点＋身体反应＋落点。

**English version (for the form):**
> Same opening, but as a fight scene: short shots, fast cuts, and every hit must state
> the contact point, the body's reaction, and where the impact lands.
>
> Expected result: 8 shots, 21 seconds total, 0 checklist flags.

---

## 示例 3：日常单句（daily 模式）

**用户在 Muse 里说（中文）：**
> 这句日常剧情怎么拆镜？「沈砚侧脸冷笑，抬手抚额。」

**调 `generate_action_prompts` 的参数：**
`text` = `沈砚侧脸冷笑，抬手抚额。`；`mode` = `daily`；`era` = `auto`

**实测返回：** 3 镜（固定机位为主、中景起、生活细节写具体）。

**English version (for the form):**
> How do I split this everyday beat into shots? "Shen Yan smirks in profile, raising a hand to his forehead."
>
> Expected result: 3 shots.

---

## 示例 4：带货口播（daihuo 模式）

**用户在 Muse 里说（中文）：**
> 这句带货口播出个产品特写镜：「拿起这瓶精华，轻轻按压两下，质地清爽不粘腻，涂在手背上瞬间吸收。」

**调 `generate_action_prompts` 的参数：**
`text` = 上面一句原文；`mode` = `daihuo`；`era` = `modern`

**实测返回（CLI 实测）：** 1 镜 / 3 秒 / 自检 1 项提醒（无动作动词，为环境/状态镜，确认是否需补主体动作）。
daihuo 模式强制产品特写先行、人物为辅、开场第一帧亮产品差异点。

**English version (for the form):**
> Turn this product line into a product close-up shot: "Pick up the serum, press the pump twice — light, non-sticky texture that absorbs instantly on the back of the hand."
>
> Expected result: 1 shot, 3 seconds, 1 checklist note (no action verb — confirm whether to add a subject action).

---

## 补充：改稿示例（edit_shot）

**用户在 Muse 里说（中文）：**
> 第 5 镜的运镜改成推镜，其他镜别动。

**调 `edit_shot` 的参数：**
`run_id` = 生成时返回的 run id；`shot_id` = `5`；`set` = `movement=推镜`

**实测返回：** 仅第 5 镜重组，其余 7 镜字节级未变；JSON 与 Markdown 均与 CLI `--edit` 输出逐字相等。

**English version (for the form):**
> Change shot 5's camera movement to a push-in; leave the other shots untouched.
>
> Expected result: only shot 5 is recomposed; the other 7 shots are byte-identical.

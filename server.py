#!/usr/bin/env python3
"""动作提示词生成器 MCP 服务（action-prompts）v1.0.0。

把 `action-prompt-generator` 技能的确定性规则引擎包成远程 MCP 服务
（Streamable HTTP），为提交到 Meta Muse 连接器平台做准备。

设计原则：
- 生成器内联在仓库内（vendor/，从技能 v1.1.1 逐字复制，逻辑未改，
  md5 见 vendor/README.md），server.py 直接 import，不依赖本机技能目录；
  调用与 CLI 完全相同的 Generator.split_units / build_prompts / self_check /
  render_md，因此 MCP 输出与 CLI 的 out.json / out.md 逐字一致（确定性）。
- 零外部 API、零花费、纯本地计算；工具全部标注 Read-only（只算文本，
  不写文件、不调外部服务；edit_shot 只改内存中的当次出稿，不落盘）。
- 不存任何密钥/凭证；无须登录；无测试账号概念（服务本身无需账号，
  测试账号方案见提交材料包）。

启动：
  .venv/bin/python server.py                 # 127.0.0.1:8000/mcp
  .venv/bin/python server.py --host 0.0.0.0 --port 8000
  MCP_HOST / MCP_PORT 环境变量同样有效。

工具（4 个，全部 Read-only）：
  generate_action_prompts  剧本/剧情文本 -> 每镜三版提示词 + 自检
  list_modes               6 种场景模式 / 时代锚 / 词库规模 / 自检表
  get_sample               内置《数据入道》冷开场小样原文 + 预期结果
  edit_shot                对某次出稿单镜改稿（其余镜逐字不动）

已知 CLI 行为（原样复现，非本服务 bug）：
- CLI --edit 重组装指定镜时，prompt_zh 不带时代锚后缀与承接链，
  prompt_en 不带台词与时代锚，prompt_still 不更新；edit_shot 与之一致。
- 代码内自检表为 14 项（SKILL.md v1.1.0 正文称 16 项，代码未同步），
  服务返回代码实际的 14 项，与 CLI 输出一致。
"""
import argparse
import copy
import json
import os
import sys
import uuid

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "vendor"))
import action_prompt_gen as apg  # noqa: E402

from typing import Literal  # noqa: E402

from mcp.server.mcpserver import MCPServer  # noqa: E402
from mcp.types import ToolAnnotations  # noqa: E402

VENDOR_DIR = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "vendor")
SAMPLE_PATH = os.path.join(VENDOR_DIR, "samples", "input-coldopen.txt")

MAX_TEXT_CHARS = 20000
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False,
                            idempotent_hint=True, open_world_hint=False)

LEX = apg.load_lexicon()
# 当次出稿内存库：run_id -> 与 CLI out.json 结构完全相同的 dict。
# 只存本进程内；服务重启即清空。edit_shot 须用同一进程内 generate 得到的 run_id。
RUNS: dict = {}

mcp = MCPServer(
    name="action-prompts",
    instructions=(
        "动作提示词生成器：输入小说剧本或一段剧情，按剧情拆出每一个动作，"
        "各自生成一条可直接用的视频生成提示词（中文视频版＋英文生成版＋静帧版），"
        "附拆解六槽与自检表。本地确定性规则引擎，零外部 API、零花费。"
        "所有工具只读：只计算文本，不写文件、不调用外部服务。"
    ),
)


def _new_run_id() -> str:
    return uuid.uuid4().hex[:12]


def _validate_mode_era_character(mode, era, character):
    if mode not in apg.MODES:
        raise ValueError(f"未知 mode：{mode}，可选 {sorted(apg.MODES)}")
    if era not in ("auto",) and era not in apg.ERAS:
        raise ValueError(f"未知 era：{era}，可选 auto/{sorted(apg.ERAS)}")
    if character not in apg.CHARACTERS:
        raise ValueError(f"未知 character：{character}，可选 {sorted(apg.CHARACTERS)}")


def _generate(text, mode, era, character):
    """与 CLI main() 相同的生成路径（除文件落盘外）。"""
    _validate_mode_era_character(mode, era, character)
    if not text or not text.strip():
        raise ValueError("text 不能为空。")
    if len(text) > MAX_TEXT_CHARS:
        raise ValueError(f"text 过长（{len(text)} 字），上限 {MAX_TEXT_CHARS} 字。")
    era_key = apg.detect_era(text) if era == "auto" else era
    gen = apg.Generator(LEX, mode, character, None, era_key)
    units = gen.split_units(text)
    shots, total = gen.build_prompts(units)
    check = gen.self_check(shots, total)
    data = {"mode": mode, "mode_label": apg.MODES[mode]["label"],
            "era": era_key, "total_seconds": total, "shots": shots, "check": check}
    md = apg.render_md(shots, total, apg.MODES[mode]["label"], check)
    return data, md


@mcp.tool(
    description="把剧本/剧情文本按动作拆镜，生成每镜三版提示词（中文视频版＋英文生成版＋静帧版）与自检表。与 CLI 生成器逐字一致（确定性规则引擎，零外部 API）。",
    annotations=READ_ONLY,
)
def generate_action_prompts(
    text: str,
    mode: Literal["duanju", "fight", "daily", "voiceover", "daihuo", "suspense"] = "duanju",
    era: Literal["auto", "xianxia", "modern", "urban", "scifi", "republic", "none"] = "auto",
    character: Literal["shenyan", "generic"] = "shenyan",
) -> str:
    data, md = _generate(text, mode, era, character)
    run_id = _new_run_id()
    RUNS[run_id] = copy.deepcopy(data)
    summary = (f"模式：{data['mode_label']}｜{len(data['shots'])} 镜｜"
               f"总时长 {data['total_seconds']:.0f} 秒｜"
               f"时代锚：{apg.ERAS[data['era']]['zh'] or '未定（无时代关键词）'}｜"
               f"须处理项：{len(data['check']['flags'])} 项")
    payload = {"run_id": run_id, "summary": summary, "result": data,
               "markdown": md}
    return json.dumps(payload, ensure_ascii=False, indent=2)


@mcp.tool(
    description="列出 6 种场景模式（质感默认与改写要点）、时代锚选项、人物选项、动词词库规模与自检表。生成前不知道选什么模式时先调这个。",
    annotations=READ_ONLY,
)
def list_modes() -> str:
    modes = {}
    for key, m in apg.MODES.items():
        modes[key] = {"label": m["label"], "texture": m["texture"],
                      "notes": m["notes"], "overrides": m["overrides"]}
    payload = {
        "modes": modes,
        "eras": {k: v["zh"] for k, v in apg.ERAS.items()},
        "characters": {k: v["name"] for k, v in apg.CHARACTERS.items()},
        "lexicon": {"verbs": len(LEX["verbs"]), "verb_classes": len(LEX["classes"]),
                    "emotions": len(LEX["emotions"]),
                    "en_terms": {k: len(v) for k, v in LEX["en_terms"].items()}},
        "checklist": apg.CHECKLIST,
        "checklist_note": "代码内自检表为 14 项（SKILL.md 称 16 项，代码未同步），以代码实际为准。",
        "input_limits": {"text_max_chars": MAX_TEXT_CHARS},
        "defaults": {"mode": "duanju", "era": "auto", "character": "shenyan"},
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


@mcp.tool(
    description="取内置小样《数据入道》冷开场 5 拍的原文与预期结果。把返回的 text 原样传给 generate_action_prompts 可复现小样（短剧模式 8 镜/22 秒、打斗模式 8 镜/21 秒、零须处理项）。",
    annotations=READ_ONLY,
)
def get_sample() -> str:
    with open(SAMPLE_PATH, encoding="utf-8") as f:
        text = f.read()
    payload = {
        "name": "《数据入道》冷开场 5 拍",
        "source": "vendor/samples/input-coldopen.txt",
        "text": text,
        "expected": {
            "duanju": {"shots": 8, "total_seconds": 22, "flags": 0},
            "fight": {"shots": 8, "total_seconds": 21, "flags": 0},
        },
        "usage": "把 text 原样传给 generate_action_prompts（mode=duanju 或 fight）即可复现。",
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _apply_cli_edit(shots, shot_id, set_pairs, gen):
    """逐字复现 CLI --edit 分支的改稿逻辑（含其已知取舍，见文件头注释）。"""
    target = next((s for s in shots if s["id"] == shot_id), None)
    if target is None:
        raise ValueError(f"镜 {shot_id} 不存在（本次出稿共 {len(shots)} 镜）。")
    for kv in set_pairs:
        k, _, v = kv.partition("=")
        if k not in ("shot", "camera", "movement", "lighting", "duration"):
            raise ValueError(f"不可改字段：{k}，可改 shot/camera/movement/lighting/duration。")
        target[k] = int(v) if k == "duration" else v
    s = target
    dur = s["duration"]
    start = float(s["time"].split("-")[0])
    end = start + dur
    action = (s["verb"] or "") + (s["object"] or "")
    emo = f"，{s['emotion']}神情" if s.get("emotion") else ""
    dlg = f"，台词「{s['dialogue']}」" if s.get("dialogue") else ""
    s["time"] = f"{start:.0f}-{end:.0f}秒"
    s["prompt_zh"] = (f"【{s['time']}｜{dur}秒】{s['shot']}｜{s['camera']}｜{s['movement']}｜"
                      f"{s['subject']}{action}{emo}｜{s['lighting']}｜{gen.mode['texture']}｜"
                      f"标准普通话{dlg}｜立体声宽声场")
    s["prompt_en"] = (f"[{start:.0f}-{end:.0f}s, {dur}s] "
                      f"{gen.en_terms['shot'].get(s['shot'], s['shot'])}, {gen.en_terms['camera'].get(s['camera'], s['camera'])}, "
                      f"{gen.en_terms['movement'].get(s['movement'], s['movement'])}, {gen.char['en']} {s.get('verb_en', '')}, "
                      f"{gen.en_terms['lighting'].get(s['lighting'], s['lighting'])}, cinematic 3D animation, film-grade rendering, 8K")
    return s


@mcp.tool(
    description="对某次出稿单镜改稿（只改指定镜的指定字段，其余镜逐字不动）。run_id 取自 generate_action_prompts 的返回；set 形如 [\"movement=推镜\"]，可改字段 shot/camera/movement/lighting/duration。注意：与 CLI --edit 一致，改后该镜的中文版不带时代锚后缀与承接链、英文版不带台词与时代锚、静帧版不更新。",
    annotations=READ_ONLY,
)
def edit_shot(run_id: str, shot_id: int, set: list[str],
              character: Literal["shenyan", "generic"] = "shenyan") -> str:
    data = RUNS.get(run_id)
    if data is None:
        raise ValueError(f"run_id {run_id} 不存在（须用同一服务进程内 generate 得到的有效 run_id）。")
    if not set:
        raise ValueError("set 不能为空，如 [\"movement=推镜\"]。")
    gen = apg.Generator(LEX, data["mode"], character, None, data["era"])
    shots = copy.deepcopy(data["shots"])
    target = _apply_cli_edit(shots, shot_id, set, gen)
    total = data["total_seconds"]
    check = gen.self_check(shots, total)
    data = dict(data)
    data["shots"] = shots
    data["check"] = check
    RUNS[run_id] = copy.deepcopy(data)
    md = apg.render_md(shots, total, data["mode_label"], check)
    payload = {"run_id": run_id,
               "summary": f"已改镜{shot_id}，其余 {len(shots) - 1} 镜未动｜须处理项：{len(check['flags'])} 项",
               "edited_shot": target, "result": data, "markdown": md}
    return json.dumps(payload, ensure_ascii=False, indent=2)


def main():
    ap = argparse.ArgumentParser(description="动作提示词生成器 MCP 服务")
    ap.add_argument("--host", default=os.environ.get("MCP_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("MCP_PORT", "8000")))
    args = ap.parse_args()
    print(f"action-prompts MCP 服务：http://{args.host}:{args.port}/mcp", flush=True)
    mcp.run(transport="streamable-http", host=args.host, port=args.port)


if __name__ == "__main__":
    main()

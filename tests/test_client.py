#!/usr/bin/env python3
"""动作提示词生成器 MCP 服务端到端测试。

启动 server.py（Streamable HTTP，127.0.0.1:8123），用官方 MCP SDK 客户端
调每个工具，并与 CLI 生成器输出逐字比对（JSON 对象相等 + md 文本相等）。
用法：.venv/bin/python tests/test_client.py
退出码 0 = 全部通过；非 0 = 有失败项（见输出与 tests/TRANSCRIPT.md）。
"""
import asyncio
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKILL = os.path.expanduser("~/workspace/custom-skills/action-prompt-generator")
CLI = os.path.join(SKILL, "scripts", "action_prompt_gen.py")
SAMPLE = os.path.join(SKILL, "samples", "input-coldopen.txt")
REF = "/tmp/cli-ref"
FIX = os.path.join(HERE, "fixtures")
PORT = 8123
URL = f"http://127.0.0.1:{PORT}/mcp"

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def cli(*args):
    r = subprocess.run([sys.executable, CLI, *args], capture_output=True,
                       text=True, timeout=60)
    assert r.returncode == 0, f"CLI 失败：{r.stderr}"
    return r.stdout


async def main():
    # 1. CLI 参考输出
    os.makedirs(REF, exist_ok=True)
    cli("--input", SAMPLE, "--mode", "duanju", "--out", f"{REF}/duanju")
    cli("--input", SAMPLE, "--mode", "fight", "--out", f"{REF}/fight")
    subprocess.run(["cp", "-r", f"{REF}/duanju", f"{REF}/duanju-edit"], check=True)
    # 注意：CLI --edit 不带 --input 会在时代锚处 KeyError('auto')（须 --input 才能解析 era），
    # 故按 SKILL.md 记录的已验证用法带 --input 调用。
    cli("--input", SAMPLE, "--mode", "duanju", "--edit", "5",
        "--set", "movement=推镜", "--out", f"{REF}/duanju-edit")
    with open(f"{REF}/duanju/out.json", encoding="utf-8") as f:
        ref_duanju = json.load(f)
    with open(f"{REF}/duanju/out.md", encoding="utf-8") as f:
        ref_duanju_md = f.read()
    with open(f"{REF}/fight/out.json", encoding="utf-8") as f:
        ref_fight = json.load(f)
    with open(f"{REF}/fight/out.md", encoding="utf-8") as f:
        ref_fight_md = f.read()
    with open(f"{REF}/duanju-edit/out.json", encoding="utf-8") as f:
        ref_edit = json.load(f)
    with open(f"{REF}/duanju-edit/out.md", encoding="utf-8") as f:
        ref_edit_md = f.read()
    with open(SAMPLE, encoding="utf-8") as f:
        sample_text = f.read()

    # 2. 启动 MCP 服务
    srv = subprocess.Popen(
        [os.path.join(ROOT, ".venv", "bin", "python"), "server.py",
         "--port", str(PORT)],
        cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        from mcp.client.streamable_http import streamable_http_client
        from mcp import ClientSession

        last_err = None
        for _ in range(15):
            try:
                async with streamable_http_client(URL) as (rd, wr):
                    async with ClientSession(rd, wr) as s:
                        await s.initialize()
                        break
            except Exception as e:  # noqa: BLE001 - 就绪轮询
                last_err = e
                time.sleep(1)
        else:
            raise RuntimeError(f"服务 15 秒内未就绪：{last_err}")

        async with streamable_http_client(URL) as (rd, wr):
            async with ClientSession(rd, wr) as s:
                await s.initialize()

                # 3. tools/list
                tools = await s.list_tools()
                names = sorted(t.name for t in tools.tools)
                check("tools/list 返回 4 个工具",
                      names == ["edit_shot", "generate_action_prompts",
                                "get_sample", "list_modes"], str(names))
                ro = {t.name: (t.annotations.read_only_hint if t.annotations else None)
                      for t in tools.tools}
                check("4 个工具全部标注 Read-only",
                      all(v is True for v in ro.values()), str(ro))
                with open(f"{FIX}/tools-list.json", "w", encoding="utf-8") as f:
                    json.dump([{"name": t.name, "description": t.description,
                                "inputSchema": t.input_schema,
                                "annotations": t.annotations.model_dump()
                                if t.annotations else None}
                               for t in tools.tools], f, ensure_ascii=False, indent=2)

                async def call(name, args):
                    r = await s.call_tool(name, args)
                    txt = r.content[0].text if r.content else ""
                    return r, txt

                # 4. get_sample
                r, txt = await call("get_sample", {})
                gs = json.loads(txt)
                check("get_sample 返回小样原文与预期",
                      gs["text"] == sample_text
                      and gs["expected"]["duanju"] == {"shots": 8, "total_seconds": 22, "flags": 0},
                      f"预期 duanju={gs['expected']['duanju']}")

                # 5. generate duanju：与 CLI 逐字比对
                r, txt = await call("generate_action_prompts",
                                    {"text": sample_text, "mode": "duanju"})
                assert not r.is_error, txt
                g_duanju = json.loads(txt)
                with open(f"{FIX}/mcp-duanju.json", "w", encoding="utf-8") as f:
                    f.write(txt)
                check("generate duanju：JSON 与 CLI out.json 对象相等",
                      g_duanju["result"] == ref_duanju)
                check("generate duanju：JSON 序列化后与 CLI 逐字相等",
                      json.dumps(g_duanju["result"], ensure_ascii=False, indent=2)
                      == json.dumps(ref_duanju, ensure_ascii=False, indent=2))
                check("generate duanju：markdown 与 CLI out.md 逐字相等",
                      g_duanju["markdown"] == ref_duanju_md)
                check("generate duanju：8 镜 / 22 秒 / 0 须处理项",
                      len(g_duanju["result"]["shots"]) == 8
                      and g_duanju["result"]["total_seconds"] == 22
                      and g_duanju["result"]["check"]["flags"] == [],
                      g_duanju["summary"])

                # 6. generate fight：与 CLI 逐字比对
                r, txt = await call("generate_action_prompts",
                                    {"text": sample_text, "mode": "fight"})
                assert not r.is_error, txt
                g_fight = json.loads(txt)
                with open(f"{FIX}/mcp-fight.json", "w", encoding="utf-8") as f:
                    f.write(txt)
                check("generate fight：JSON 与 CLI out.json 对象相等",
                      g_fight["result"] == ref_fight)
                check("generate fight：markdown 与 CLI out.md 逐字相等",
                      g_fight["markdown"] == ref_fight_md)
                check("generate fight：8 镜 / 21 秒 / 0 须处理项",
                      len(g_fight["result"]["shots"]) == 8
                      and g_fight["result"]["total_seconds"] == 21
                      and g_fight["result"]["check"]["flags"] == [],
                      g_fight["summary"])

                # 7. 快测 daily 单句
                r, txt = await call("generate_action_prompts",
                                    {"text": "沈砚侧脸冷笑，抬手抚额。",
                                     "mode": "daily"})
                assert not r.is_error, txt
                g_daily = json.loads(txt)
                check("generate daily 单句：3 镜（与 SKILL.md 快测一致）",
                      len(g_daily["result"]["shots"]) == 3,
                      g_daily["summary"])

                # 8. list_modes
                r, txt = await call("list_modes", {})
                lm = json.loads(txt)
                check("list_modes：6 模式 / 137 动词 / 9 类 / 14 情绪 / 自检表 14 项",
                      len(lm["modes"]) == 6 and lm["lexicon"]["verbs"] == 137
                      and lm["lexicon"]["verb_classes"] == 9
                      and lm["lexicon"]["emotions"] == 14
                      and len(lm["checklist"]) == 14,
                      str(lm["lexicon"]))

                # 9. edit_shot：与 CLI --edit 逐字比对（run_id 来自第 5 步）
                r, txt = await call("edit_shot",
                                    {"run_id": g_duanju["run_id"], "shot_id": 5,
                                     "set": ["movement=推镜"]})
                assert not r.is_error, txt
                g_edit = json.loads(txt)
                with open(f"{FIX}/mcp-edit.json", "w", encoding="utf-8") as f:
                    f.write(txt)
                check("edit_shot 镜5：JSON 与 CLI --edit 后 out.json 对象相等",
                      g_edit["result"] == ref_edit)
                check("edit_shot 镜5：markdown 与 CLI --edit 后 out.md 逐字相等",
                      g_edit["markdown"] == ref_edit_md)
                others = [sh for sh in g_edit["result"]["shots"] if sh["id"] != 5]
                ref_others = [sh for sh in ref_duanju["shots"] if sh["id"] != 5]
                check("edit_shot：其余 7 镜逐字未动",
                      others == ref_others)

                # 10. 错误处理
                r, _ = await call("generate_action_prompts",
                                  {"text": sample_text, "mode": "nope"})
                check("非法 mode 返回错误（isError）", bool(r.is_error))
                r, _ = await call("generate_action_prompts",
                                  {"text": "   ", "mode": "duanju"})
                check("空 text 返回错误（isError）", bool(r.is_error))
                r, _ = await call("edit_shot",
                                  {"run_id": "不存在的runid", "shot_id": 1,
                                   "set": ["movement=推镜"]})
                check("非法 run_id 返回错误（isError）", bool(r.is_error))
                r, _ = await call("edit_shot",
                                  {"run_id": g_duanju["run_id"], "shot_id": 99,
                                   "set": ["movement=推镜"]})
                check("不存在的镜号返回错误（isError）", bool(r.is_error))
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()

    failed = [n for n, ok, _ in RESULTS if not ok]
    print(f"\n共 {len(RESULTS)} 项，通过 {len(RESULTS) - len(failed)} 项，"
          f"失败 {len(failed)} 项：{failed or '无'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))

#!/usr/bin/env python3
"""动作提示词生成器 action-prompt-generator v1.0.0 —— 确定性规则引擎。

输入：小说剧本段落（文本文件或 --text）。
输出：按剧情拆出的每一个动作，各自一条可直接用的生成提示词
（中文视频版 + 英文生成版 + 静帧版），附拆解六槽与自检表。

本地运行，不调任何外部 API，不花钱。只用 Python 标准库。
用法：
  python3 action_prompt_gen.py --input sample.txt --mode duanju --out out/
  python3 action_prompt_gen.py --text "沈砚拔剑突刺。" --mode fight
  python3 action_prompt_gen.py --input sample.txt --mode daihuo --character-file chars.json
  python3 action_prompt_gen.py --input sample.txt --edit 3 --set movement=推镜 --out out/
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LEX_PATH = os.path.join(HERE, "verb_lexicon.json")

# ---------------- 模式矩阵：同一动作切换场景类型的改写规则 ----------------
MODES = {
    "duanju": {
        "label": "短剧", "texture": "3D写实国漫CG，电影级渲染质感，真实皮肤布料质感，电影级光影，8K",
        "notes": "对话走正反打；情绪驱动选镜；景别跨度≤两级；独白第一人称、画外音、无口型",
        "overrides": {},
    },
    "fight": {
        "label": "打斗", "texture": "3D写实国漫CG，电影级渲染质感，高速动态模糊，冲击帧质感，8K",
        "notes": "单镜2-3秒短镜；单秒主动作≤3个；命中写接触点＋身体反应＋落点；慢动作只点缀关键一击一处；无血腥断面描写",
        "overrides": {"duration": 2, "movement": "跟拍"},
    },
    "daily": {
        "label": "日常", "texture": "写实生活质感，自然光，柔和暖调，真实布料与皮肤质感，8K",
        "notes": "固定机位为主；中景起；生活细节写具体；不堆特效",
        "overrides": {"duration": 4, "movement": "固定", "shot": "中景"},
    },
    "voiceover": {
        "label": "口播", "texture": "写实，影棚柔光，面部清晰，背景虚化，8K",
        "notes": "人物近景/特写固定机位；台词即口播内容，标准普通话；字幕为台词原文第一人称；不写背景音乐",
        "overrides": {"duration": 4, "movement": "固定", "shot": "近景"},
    },
    "daihuo": {
        "label": "带货", "texture": "产品实拍质感，明亮高调光，产品纹理清晰，8K",
        "notes": "开场第一帧亮产品差异点；产品特写先行，人物为辅；动作服务于产品展示；不写夸大功效",
        "overrides": {"duration": 3, "movement": "推镜", "shot": "特写"},
    },
    "suspense": {
        "label": "悬疑", "texture": "低照度写实，冷调，雾气与阴影层次，8K",
        "notes": "慢推为主；低照度包围光；悬念留白，不提前揭底；音效留白处标注",
        "overrides": {"duration": 4, "movement": "慢推", "lighting": "体积光"},
    },
}

# 时代标记：视频版提示词必须带时代/题材锚，否则生成端默认西式中世纪（小样实证）
ERAS = {
    "xianxia": {"zh": "东方仙侠古风", "en": "Chinese xianxia fantasy, ancient Chinese costumes and architecture"},
    "modern": {"zh": "现代都市写实", "en": "modern urban realism"},
    "urban": {"zh": "都市言情", "en": "modern urban romance"},
    "scifi": {"zh": "科幻未来", "en": "science fiction futurism"},
    "republic": {"zh": "民国风", "en": "Republican-era China"},
    "none": {"zh": "", "en": ""},
}
XIANXIA_KEYS = ["阵纹", "法阵", "仙", "剑", "长老", "宗主", "灵力", "御剑", "符", "丹炉"]
MODERN_KEYS = ["手机", "公司", "地铁", "办公室", "直播", "汽车"]


def detect_era(text):
    if any(k in text for k in XIANXIA_KEYS):
        return "xianxia"
    if any(k in text for k in MODERN_KEYS):
        return "modern"
    return "none"


# 人物简档（指针＋锁定行；完整固定卡在 shuju-rudao-characters，本处不复制卡文）
CHARACTERS = {
    "shenyan": {
        "name": "沈砚", "en": "Shen Yan",
        "lock": "青年男子，深色古风劲装，束发，持铁剑（定妆锚图见 shuju-rudao-characters card-01，服装规格以卡内原文块为准）",
        "voice": "云舟（声线ID见人物卡，配音先行）",
    },
    "generic": {
        "name": "主角", "en": "the protagonist",
        "lock": "人物未定版：出场前先按 shuju-rudao-characters 立卡，缺卡不开工",
        "voice": "未定版",
    },
}

# 自检表（14 项，出稿前逐项核对）
CHECKLIST = [
    "动作写具体，无「激烈打斗」「很生气」类空词概括",
    "上一镜收尾动作接上下一镜起手，无跳动作、无自相矛盾",
    "台词字数合上限（2秒镜≤6字、独白≤18字；4秒镜≤12字、独白≤16字），超长已拆镜",
    "内心独白第一人称、无口型、走画外音，嘴部不动",
    "景别跨度≤两级；对话走正反打，不一镜到底",
    "一场一光：主光只定一条，其余只作叠加/事件光",
    "人物锁定行已写（定妆锚图＋服装原文块＋禁漂移清单指针）",
    "台词标准普通话；字幕为台词原文第一人称",
    "无血腥暴力色情低俗描写；违规情节已用镜头语言/光影/氛围替代",
    "运镜/速度/节奏项全为正面表述，无「不要乱晃」式负面表述",
    "单秒主动作≤3个；打斗段无慢速运镜词与慢速动词",
    "音效有画面出处，分层写（环境/动作/对白），无全映射堆叠",
    "时长总和与段长对得上，每镜标注准确时间区间",
    "英文版无中文解释句混入；未译词汇已标注待人工补译，不冒充已译",
]

KNOWN_NOUNS = ["万军", "长老", "阵纹", "能量", "铁剑", "片名", "沈砚", "主角"]
# 镜头动词：不占动作槽，只改运镜/景别
CAMERA_VERBS = {"拉远": ("拉", "远景"), "推近": ("推", "特写"), "摇": ("摇", None),
                "升起": ("升降", None), "上升": ("升降", None), "拉开": ("拉", "全景")}
# 位置修饰：背影/侧脸改机位与景别
POSITION_MODS = {"背影": ("背面", None), "侧脸": ("侧面", "特写"), "正面": (None, "近景")}
TITLE_MARKERS = ("片名", "标题", "字幕卡")
SUBJECTS_EN = {"沈砚": "Shen Yan", "万军": "a vast army", "阵纹": "formation runes",
               "能量": "blue energy", "长老": "an elder", "片名": "the title card",
               "主角": "the protagonist", "铁剑": "an iron sword"}
SHOT_WORDS = ["远景", "全景", "中全景", "中近景", "中景", "近景", "特写"]
PLURAL_SUBJECTS = {"万军", "阵纹"}  # 英文版动词去单三 -s

QUOTE_RE = re.compile(r"[「『“]([^」』”]+)[」』”]")
SENT_SPLIT_RE = re.compile(r"[。！？；\n]+")
SPEAKER_RE = re.compile(r"^(.{1,8})[：:]\s*")
SAY_VERB_RE = re.compile(r"(.{1,6})(说|道|问|答|喊|喝|低语|叹道|冷笑说)")


def load_lexicon():
    with open(LEX_PATH, encoding="utf-8") as f:
        return json.load(f)


class Generator:
    def __init__(self, lex, mode="duanju", character="shenyan", char_file=None, era="auto"):
        self.era_key = era
        self.lex = lex
        self.verbs = lex["verbs"]
        self.classes = lex["classes"]
        self.en_terms = lex["en_terms"]
        self.nouns_en = lex.get("nouns_en", {})
        self.mode = MODES[mode]
        self.mode_key = mode
        self.char = dict(CHARACTERS.get(character, CHARACTERS["generic"]))
        if char_file:
            with open(char_file, encoding="utf-8") as f:
                extra = json.load(f)
            self.char.update(extra.get(character, extra))
        # 动词按长度降序，最长匹配优先
        self.verb_list = sorted(self.verbs.keys(), key=len, reverse=True)

    # ---- 拆分 ----
    def split_units(self, text):
        """文本 -> 动作单元列表。每单元六槽：主体/动作/对象/情绪/台词/时长。"""
        units = []
        subject = self.char["name"]
        # 2026-12-10 v1.1.1：首句首动词前无已知名词时 sent_subject 未赋值即被引用
        # （如“他站在雨里……”），先以当前主语兜底；有已知名词时仍按原规则覆盖。
        sent_subject = subject
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("【"):
                continue  # 段落标题只作场景备注，不生成镜
            m = SPEAKER_RE.match(line)
            if m and "。" not in m.group(1):
                cand = re.sub(r"(冷笑说|叹道|低语|说|道|问|答|喊|喝)$", "", m.group(1))
                cand = re.sub(r"(侧脸|背影|正面|侧面)$", "", cand)
                known = next((n for n in KNOWN_NOUNS if n in cand), None)
                if known:
                    subject = known
                    line = line[m.end():].strip()
                elif len(cand) <= 3:
                    subject = cand
                    line = line[m.end():].strip()
                # 否则不是说话人（如“沈砚侧脸说”误判已在上两步洗净），不消费本行
            # 抽台词（引号内），其余为动作叙述；片名/标题引号不作台词
            is_title = any(t in line for t in TITLE_MARKERS)
            quotes = QUOTE_RE.findall(line)
            dialogues = [] if is_title else quotes
            title_text = quotes[0] if is_title and quotes else None
            narration = QUOTE_RE.sub(" ", line)
            # 说话动词里的人名也作主体（只认已知人名）
            sm = SAY_VERB_RE.search(narration)
            if sm:
                known = next((n for n in KNOWN_NOUNS if n in sm.group(1)), None)
                if known:
                    subject = known
            # “X背影对Y”即对峙：补动词再拆
            narration = narration.replace("背影对", "背影对峙")
            # 镜头动词预处理：改运镜/景别后从句中剔除，不占动作槽
            cam_move, cam_shot = None, None
            for cv, (mv, sh) in CAMERA_VERBS.items():
                if cv in narration:
                    cam_move, cam_shot = mv, sh
                    narration = narration.replace(cv, " ")
            for sent in SENT_SPLIT_RE.split(narration):
                sent = sent.strip(" ，、")
                if not sent:
                    continue
                # 一句含多动词时按动词切链
                found = self._find_verbs(sent)
                if not found:
                    # 无动词句：环境/状态句，记为环境单元；主语取句中最左已知名词
                    sent_subject = subject
                    _left = min(
                        ((sent.find(n), n) for n in KNOWN_NOUNS if n in sent),
                        default=None)
                    if _left:
                        sent_subject = _left[1]
                    _pc = _ps = None
                    for pm, (pc, ps) in POSITION_MODS.items():
                        if pm in sent:
                            _pc, _ps = pc, ps
                    units.append(self._make_unit(sent_subject, None, sent, None, dialogues, sent,
                                                 cam_move, cam_shot, _pc, _ps, title_text))
                    dialogues = []
                    title_text = None
                    continue
                # 第一遍：逐动词定主语/位置/景别（主语取动词前片段里最后一个已知名词）
                infos = []
                prev_vend = 0
                for (verb, vstart, vend) in found:
                    seg = sent[prev_vend:vstart]
                    _cands = [(seg.rfind(n), n) for n in KNOWN_NOUNS if n in seg]
                    if _cands:
                        sent_subject = max(_cands)[1]
                    _pc, _ps = None, None
                    for pm, (pc, ps) in POSITION_MODS.items():
                        if pm in seg:
                            _pc, _ps = pc, ps
                    infos.append({"verb": verb, "vstart": vstart, "vend": vend,
                                  "subject": sent_subject, "pc": _pc, "ps": _ps})
                    prev_vend = vend
                # 第二遍：逐动词定对象（逗号后若是下一镜主语，截掉不作对象）并成镜
                for i, info in enumerate(infos):
                    verb, vstart, vend = info["verb"], info["vstart"], info["vend"]
                    obj_end = found[i + 1][1] if i + 1 < len(found) else len(sent)
                    span = sent[prev_vend:obj_end] if False else sent[infos[0]["vstart"] if i == 0 else found[i - 1][2]:obj_end]
                    _shot = next((w for w in SHOT_WORDS if w in span), None)
                    _raw_obj = sent[vend:obj_end]
                    if "，" in _raw_obj:
                        _head, _tail = _raw_obj.split("，", 1)
                        _next_subj = infos[i + 1]["subject"] if i + 1 < len(infos) else None
                        if (_next_subj and _next_subj in _tail) or any(w in _tail for w in SHOT_WORDS):
                            _raw_obj = _head
                    obj = _raw_obj.strip(" ，、")
                    # 情绪词：句内情绪词典命中
                    emotion = next(
                        (e for e in self.lex["emotions"] if e in sent), None
                    )
                    dlg = dialogues if i == len(found) - 1 else []
                    units.append(
                        self._make_unit(info["subject"], verb, obj, emotion, dlg, sent,
                                        cam_move, _shot or cam_shot, info["pc"], info["ps"], title_text)
                    )
                    dialogues = []
                    title_text = None
            # 纯台词行（叙述为空、只有引号）：单独成镜，不丢台词
            if dialogues:
                _pc = _ps = None
                for pm, (pc, ps) in POSITION_MODS.items():
                    if pm in line:
                        _pc, _ps = pc, ps
                units.append(self._make_unit(subject, "说", "", None, dialogues, line,
                                             cam_move, cam_shot, _pc, _ps, None))
                dialogues = []
        # 连续性：上一镜收尾接下一镜起手
        prev_end = None
        for u in units:
            u["link_from"] = prev_end
            if u.get("verb"):
                prev_end = (u["verb"] or "") + (u.get("object") or "")
                if u.get("dialogue"):
                    prev_end += "「" + u["dialogue"][:6] + "…」"
        return units

    def _find_verbs(self, sent):
        found = []
        i = 0
        while i < len(sent):
            hit = None
            for v in self.verb_list:
                if sent.startswith(v, i):
                    hit = v
                    break
            if hit:
                found.append((hit, i, i + len(hit)))
                i += len(hit)
            else:
                i += 1
        return found

    def _make_unit(self, subject, verb, obj, emotion, dialogues, raw,
                   cam_move=None, cam_shot=None, pos_camera=None, pos_shot=None,
                   title_text=None):
        cls = self.verbs[verb]["c"] if verb else "env"
        base = dict(self.classes[cls])
        # 模式覆盖只限动作类（move/hand/head/fight/spell/stance），环境与对话镜不套用
        if cls in ("move", "hand", "head", "fight", "spell", "stance"):
            base.update(self.mode["overrides"])
        if cam_move:
            base["movement"] = cam_move
        if cam_shot:
            base["shot"] = cam_shot
        if pos_camera:
            base["camera"] = pos_camera
        if pos_shot:
            base["shot"] = pos_shot
        duration = base["duration"]
        dialogue = dialogues[0] if dialogues else None
        if title_text:
            obj = ""
            base["movement"] = "固定"
        if dialogue:
            n = len(re.sub(r"[。！？；，、：；\s]", "", dialogue))
            duration = 2 if n <= 6 else 4
            # 超长台词（>12字）：自检项标拆镜，时长仍按4秒单镜上限
        return {
            "subject": subject,
            "verb": verb,
            "verb_en": self.verbs[verb]["en"] if verb else "is shown",
            "verb_class": cls,
            "object": obj or "",
            "emotion": emotion,
            "dialogue": dialogue,
            "title_text": title_text,
            "duration": duration,
            "shot": base["shot"],
            "camera": base["camera"],
            "movement": base["movement"],
            "lighting": base["lighting"],
            "raw": raw,
        }

    # ---- 组装：九槽公式 ----
    def build_prompts(self, units):
        t = 0.0
        out = []
        for idx, u in enumerate(units, 1):
            dur = u["duration"]
            start, end = t, t + dur
            t = end
            link = ""
            if u.get("link_from"):
                link = f"承接上一镜收尾「{u['link_from']}」"
            emo = f"，{u['emotion']}神情" if u.get("emotion") else ""
            dlg = f"，台词「{u['dialogue']}」" if u.get("dialogue") else ""
            if u.get("title_text"):
                dlg = f"，黑场片名「{u['title_text']}」"
            if u.get("dialogue") and "独白" in (u.get("raw") or ""):
                dlg += "（内心独白，第一人称，画外音，无口型，嘴部不动）"
            action = (u["verb"] or "") + (u["object"] or "")
            if u.get("title_text"):
                action = "黑场"
            era_zh = ERAS[self.era_key]["zh"]
            texture_zh = self.mode["texture"] + ("，" + era_zh if era_zh else "")
            zh = (
                f"【{start:.0f}-{end:.0f}秒｜{dur}秒】{u['shot']}｜{u['camera']}｜{u['movement']}｜"
                f"{u['subject']}{action}{emo}｜{u['lighting']}｜{texture_zh}｜"
                f"标准普通话{dlg}｜{link}｜立体声宽声场"
            )
            # 英文版：术语查表；未译对象标注
            obj_en, untranslated = self._translate_object(u["object"])
            subj_en = SUBJECTS_EN.get(u["subject"], self.char["en"])
            verb_en = u["verb_en"]
            if u["subject"] in PLURAL_SUBJECTS:
                _w = verb_en.split(" ", 1)
                if _w[0].endswith("s"):
                    _w[0] = _w[0][:-1]
                verb_en = " ".join(_w)
            if u.get("title_text"):
                en_action = "black screen title card"
            else:
                en_action = f"{subj_en} {verb_en}" + (
                    f" {obj_en}" if obj_en else ""
                )
            era_en = ERAS[self.era_key]["en"]
            en = (
                f"[{start:.0f}-{end:.0f}s, {dur}s] "
                f"{self.en_terms['shot'].get(u['shot'], u['shot'])}, {self.en_terms['camera'].get(u['camera'], u['camera'])}, "
                f"{self.en_terms['movement'].get(u['movement'], u['movement'])}, {en_action}, "
                f"{self.en_terms['lighting'].get(u['lighting'], u['lighting'])}, cinematic 3D animation, film-grade rendering, "
                f"realistic skin and fabric texture, 8K, stereo wide soundscape"
                + (f", {era_en}" if era_en else "")
            )
            if u.get("dialogue"):
                en += f", dialogue in Mandarin: \"{u['dialogue']}\""
            if u.get("title_text"):
                en += f", black screen title card: \"{u['title_text']}\""
            if untranslated:
                en += f" [待人工补译: {untranslated}]"
            # 静帧版：去运镜与时长，锁景别/构图/光影
            still = (
                f"{u['shot']}｜{u['camera']}｜{u['subject']}{action}{emo}｜"
                f"{u['lighting']}｜{texture_zh}｜人物锁定：{self.char['lock']}"
            )
            out.append({
                "id": idx,
                "time": f"{start:.0f}-{end:.0f}秒",
                "duration": dur,
                "subject": u["subject"],
                "verb": u.get("verb"),
                "verb_en": u.get("verb_en"),
                "verb_class": u["verb_class"],
                "object": u.get("object"),
                "emotion": u.get("emotion"),
                "dialogue": u.get("dialogue"),
                "title_text": u.get("title_text"),
                "shot": u["shot"], "camera": u["camera"],
                "movement": u["movement"], "lighting": u["lighting"],
                "link_from": u.get("link_from"),
                "prompt_zh": zh,
                "prompt_en": en,
                "prompt_still": still,
                "character_lock": self.char["lock"],
                "voice": self.char["voice"],
                "mode": self.mode_key,
            })
        return out, t

    def _translate_object(self, obj):
        if not obj:
            return "", None
        out = obj
        for zh, en in self.nouns_en.items():
            if zh in out:
                out = out.replace(zh, " " + en + " ")
        out = re.sub(r"\s+", " ", out).strip()
        # 替换后仍残留中文即标注待人工补译，不冒充已译
        if re.search(r"[\u4e00-\u9fff]", out):
            return out, out
        return out, None

    # ---- 自检 ----
    def self_check(self, shots, total):
        flags = []
        for s in shots:
            _dn = len(re.sub(r"[。！？；，、：；\s]", "", s["dialogue"])) if s["dialogue"] else 0
            if _dn > 12:
                flags.append(f"镜{s['id']}：台词 {_dn} 字超 4 秒镜上限 12 字，须拆成多个连续镜头并换景别")
            if s["verb_class"] == "fight" and s["duration"] > 3:
                flags.append(f"镜{s['id']}：打斗镜 {s['duration']} 秒偏长，建议拆成 2-3 秒短镜")
            if not s["verb"] and not s["dialogue"] and not s.get("title_text"):
                flags.append(f"镜{s['id']}：无动作动词，为环境/状态镜，确认是否需补主体动作")
        return {"checklist": CHECKLIST, "flags": flags, "total_seconds": total}


def render_md(shots, total, mode_label, check):
    lines = [f"# 动作提示词 · {mode_label}模式（action-prompt-generator v1.0.0）",
             "", f"共 {len(shots)} 镜，总时长 {total:.0f} 秒。", ""]
    for s in shots:
        lines += [f"## 镜{s['id']} · {s['time']}（{s['verb_class']}）",
                  f"- 拆解：主体 {s['subject']}｜动作 {s['verb'] or '—'}｜对象 {s['object'] or '—'}"
                  f"｜情绪 {s['emotion'] or '—'}｜台词 {s['dialogue'] or '—'}",
                  f"- 承接：{s['link_from'] or '开场'}",
                  f"- 中文视频版：{s['prompt_zh']}",
                  f"- 英文生成版：{s['prompt_en']}",
                  f"- 静帧版：{s['prompt_still']}",
                  f"- 人物锁定：{s['character_lock']}｜声线：{s['voice']}", ""]
    lines += ["## 自检", ""]
    for i, c in enumerate(check["checklist"], 1):
        lines.append(f"- [ ] {i}. {c}")
    lines.append("")
    if check["flags"]:
        lines.append("### 须处理项")
        for f in check["flags"]:
            lines.append(f"- ⚠ {f}")
    else:
        lines.append("须处理项：无（14 项逐项核对通过后打勾）。")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description="动作提示词生成器")
    ap.add_argument("--input", help="剧本段落文本文件")
    ap.add_argument("--text", help="直接给一段剧本文字")
    ap.add_argument("--mode", default="duanju",
                    choices=list(MODES), help="场景模式")
    ap.add_argument("--era", default="auto",
                    choices=["auto", "xianxia", "modern", "urban", "scifi", "republic", "none"],
                    help="时代锚（auto 按关键词自动检测）")
    ap.add_argument("--character", default="shenyan")
    ap.add_argument("--character-file", help="自定义人物简档 JSON")
    ap.add_argument("--out", default="out", help="输出目录")
    ap.add_argument("--edit", type=int, help="只改指定镜号（须配合 --set 与已有的 out.json）")
    ap.add_argument("--set", action="append", default=[],
                    help="改稿字段，如 movement=推镜，可多次")
    args = ap.parse_args()

    lex = load_lexicon()
    _era = args.era
    if args.input:
        with open(args.input, encoding="utf-8") as _f:
            _era = detect_era(_f.read()) if _era == "auto" else _era
    elif args.text and _era == "auto":
        _era = detect_era(args.text)
    gen = Generator(lex, args.mode, args.character, args.character_file, _era)
    print(f"时代锚：{ERAS[_era]['zh'] or '未定（无时代关键词）'}")

    if args.edit:
        prev = os.path.join(args.out, "out.json")
        if not os.path.exists(prev):
            print(f"改稿失败：{prev} 不存在。--edit 须对已有出稿目录用（先跑一次不带 --edit 生成 out.json，再对同一 --out 目录改稿）。")
            return 1
        with open(prev, encoding="utf-8") as f:
            data = json.load(f)
        shots = data["shots"]
        target = next(s for s in shots if s["id"] == args.edit)
        for kv in args.set:
            k, _, v = kv.partition("=")
            if k in ("shot", "camera", "movement", "lighting", "duration"):
                target[k] = int(v) if k == "duration" else v
        # 只重组装该镜，其余不动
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
        total = data["total_seconds"]
        check = gen.self_check(shots, total)
        data["shots"] = shots
        data["check"] = check
        os.makedirs(args.out, exist_ok=True)
        with open(os.path.join(args.out, "out.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        with open(os.path.join(args.out, "out.md"), "w", encoding="utf-8") as f:
            f.write(render_md(shots, total, MODES[args.mode]["label"], check))
        print(f"已改镜{args.edit}，其余 {len(shots)-1} 镜未动。见 {args.out}/out.md")
        return

    if args.input:
        with open(args.input, encoding="utf-8") as f:
            text = f.read()
    elif args.text:
        text = args.text
    else:
        ap.error("须给 --input 或 --text")

    units = gen.split_units(text)
    shots, total = gen.build_prompts(units)
    check = gen.self_check(shots, total)
    os.makedirs(args.out, exist_ok=True)
    data = {"mode": args.mode, "mode_label": MODES[args.mode]["label"],
            "era": _era, "total_seconds": total, "shots": shots, "check": check}
    with open(os.path.join(args.out, "out.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, "out.md"), "w", encoding="utf-8") as f:
        f.write(render_md(shots, total, MODES[args.mode]["label"], check))
    print(f"模式：{MODES[args.mode]['label']}｜{len(shots)} 镜｜总时长 {total:.0f} 秒｜输出 {args.out}/out.md + out.json")
    for s in shots:
        print(f"  镜{s['id']} {s['time']} {s['verb'] or '环境'}（{s['verb_class']}）{s['shot']}/{s['movement']}")
    if check["flags"]:
        print("须处理项：")
        for fl in check["flags"]:
            print(f"  ⚠ {fl}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Story Lab 确定性校验器（硬闸门）。

模型生成 → 本脚本把关 → 人裁决。脚本是唯一闸门，模型自查不算数。

用法:
    validate.py <slug> [--stage <阶段>] [--episode N]

退出码: 0 = 无 BLOCKER（可有 WARN）；1 = 存在 BLOCKER 或用法错误。
阶段: premise / characters / relations / structure / cards / script / shots / scene / upstream / review / all(默认)
规则编号见 references/continuity-rules.md（C*=阻断, W*=警告）。
"""
import argparse
import json
import re
import sys
from pathlib import Path

import yaml

import upstream_qc

# 仓库根目录：本脚本位于 .opencode/skill/story-workbench/scripts/
ROOT = Path(__file__).resolve().parents[4]
SKILL_DIR = Path(__file__).resolve().parents[1]

issues: list[dict] = []  # 统一收集


def blocker(rule: str, msg: str, loc: str = "") -> None:
    issues.append({"level": "BLOCKER", "rule": rule, "msg": msg, "loc": loc})


def warn(rule: str, msg: str, loc: str = "") -> None:
    issues.append({"level": "WARN", "rule": rule, "msg": msg, "loc": loc})


def load_yaml(path: Path):
    """读 YAML，失败时记 blocker 并返回 None。"""
    if not path.exists():
        return None
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001 — 解析错误本身就是问题
        blocker("YAML-PARSE", f"{path.name} 解析失败: {e}", str(path))
        return None


def load_text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def cjk_len(text: str) -> int:
    """中文按字、英文按词估算长度。"""
    cjk = len(re.findall(r"[一-鿿]", text))
    words = len(re.findall(r"[A-Za-z]+", text))
    return cjk + words


# 指令块：【场景】标签行及其后的描述段（到下一个节拍/场次为止）、【人物】标签行，
# 以及场景标题后紧跟的在场行（谁在场）。这些是给摄影、美术、演员看的**说明**，
# 不占表演时长，估算台词时长时必须扣除。
_DIRECTIVE_RE = re.compile(
    r"^【场景】.*?(?=^【节拍|^## |\Z)"   # 【场景】块
    r"|^【人物】[^\n]*\n?",               # 【人物】行
    flags=re.S | re.M,
)
# 在场行：紧跟「## 场景」标题的全角括号行（保留标题，只扣这行）
_CAST_LINE_RE = re.compile(r"(?m)^(## 场景 [^\n]*)\n（[^\n]*）\n?")


def performance_text(text: str) -> str:
    """去掉场景/人物/在场行说明块后的表演正文（用于时长估算与桥段扫描）。"""
    t = _DIRECTIVE_RE.sub("", text or "")
    return _CAST_LINE_RE.sub(r"\1\n", t)


# 台词行：角色名（≤12 字无标点）[（括号提示）]+ 冒号；全角括号开头的是动作/镜头行
_DIALOGUE_RE = re.compile(r"^[^\s：:（(【]{1,12}(（[^）]*）)?[：:]")


# 非台词的镜头/说明前缀（这些行不是角色说话）
_NON_DLG_PREFIX = ("特写", "镜头", "字幕", "屏显", "画外", "字卡", "空镜", "闪回")


def is_dialogue_line(s: str) -> bool:
    """台词行判定（角色名：台词）。括号行、镜头/说明行返回 False。"""
    if not s or s.startswith(_NON_DLG_PREFIX):
        return False
    return bool(_DIALOGUE_RE.match(s)) and not s.startswith("（")


def beat_blocks(text: str) -> list[tuple[str, list[str]]]:
    """按【节拍 / 【末 5 秒切块，返回 [(标题, 正文行)]；
    标题同行内联正文也算正文，标题上的「约 X 秒」时长标注不计入正文。"""
    blocks: list[tuple[str, list[str]]] = []
    cur: list | None = None
    for ln in (text or "").splitlines():
        s = ln.strip()
        if s.startswith("【节拍") or s.startswith("【末"):
            rest = s.split("】", 1)[1].strip() if "】" in s else ""
            rest = re.sub(r"约\s*\d+\s*秒", "", rest).strip()
            cur = [s, []]
            blocks.append(cur)
            if rest:
                cur[1].append(rest)
        elif cur is not None and s:
            cur[1].append(s)
    return [(t, ls) for t, ls in blocks]


def action_lines(lines: list[str]) -> list[str]:
    """块内非台词的正文行 = 动作/环境/镜头行（可拍动作行）。"""
    return [l for l in lines if not is_dialogue_line(l)]


def estimate_seconds(text: str) -> float:
    """业界短剧剧本全要素表演时长测算模型（基于视听切片与画音分离）：
    1. 台词纯汉字（扣除提示括号）：按 4.2 字/秒（短剧黄金语速，250 字/分）；
    2. 标点微停顿：叹号/问号/破折号/省略号，每个注入 0.3 秒交锋呼吸；
    3. 括号微动作/表情：角色副语言提示（Parenthetical Action），每个按 1.0 秒肢体留白折算；
    4. 独立动作镜头行：按 3.5 秒/行折算（竖屏独立动作/反应镜头 2.5~4 秒）；
    说明块（【场景】【人物】/在场行）与场景标题行不计入表演。"""
    dlg_chars = pauses = parentheticals = act_lines = 0
    for _title, lines in beat_blocks(performance_text(text)):
        for s in lines:
            s_str = s.strip()
            if s_str.startswith("## ") or not s_str:
                continue
            if is_dialogue_line(s_str):
                body = re.sub(r"^[^：:]{1,12}[：:]", "", s_str).strip()
                pars = re.findall(r"（[^）]*）|\([^)]*\)", body)
                parentheticals += len(pars)
                body_clean = re.sub(r"（[^）]*）|\([^)]*\)", "", body).strip()
                dlg_chars += cjk_len(body_clean)
                pauses += len(re.findall(r"[！？!?……——]", body))
            else:
                act_lines += 1
    return (dlg_chars / 4.2) + (pauses * 0.3) + (parentheticals * 1.0) + (act_lines * 3.5)


def annotated_seconds(text: str) -> float | None:
    """节拍标题「约 X 秒」标注的总时长（事实源）；任一节拍缺标注或无节拍返回 None。"""
    total = 0.0
    found = False
    for ln in (text or "").splitlines():
        s = ln.strip()
        if s.startswith("【节拍") or s.startswith("【末"):
            m = re.search(r"约\s*(\d+)\s*秒", s)
            if not m:
                return None
            total += int(m.group(1))
            found = True
    return total if found else None


def beat_duration(title: str) -> int | None:
    """节拍标题行上的「约 X 秒」；缺标注返回 None。"""
    m = re.search(r"约\s*(\d+)\s*秒", title or "")
    return int(m.group(1)) if m else None


def beat_marker(title: str) -> str:
    """节拍标题的名称段：【节拍 2 · 冲突升级 ← 转折】约 20 秒 → 冲突升级 ← 转折。"""
    inner = title.split("【", 1)[1].rsplit("】", 1)[0] if "】" in title else title
    return inner.split("·", 1)[1].strip() if "·" in inner else inner.strip()


_DLG_PARSE_RE = re.compile(r"^([^\s：:（(【]{1,12})(（[^）]*）)?[：:]\s*(.*)$")


def parse_dialogue(s: str) -> tuple[str, str, str] | None:
    """台词行 → (说话人基名, 括号提示, 文本)；非台词行返回 None。"""
    if not is_dialogue_line(s):
        return None
    m = _DLG_PARSE_RE.match(s)
    if not m:
        return None
    base, paren, body = m.group(1), (m.group(2) or "").strip("（）"), m.group(3)
    # 冒号后紧跟的（表演提示）从文本剥离，剩余才是台词本体
    lead = re.match(r"^（[^）]*）\s*", body)
    if lead:
        paren = paren or lead.group(0).strip("（）")
        body = body[lead.end():]
    return base, paren, body.strip()


# ---------------- C10 v2 / 交付规范 v2：结构化视觉字段与提示词级检查 ----------------
SHOT_SIZES = ("远景", "全景", "中景", "中近景", "近景", "特写", "大特写")
CAMERAS = ("固定", "推", "拉", "摇", "移", "跟", "环绕", "手持")
ANGLES = ("平视", "俯拍", "仰拍", "过肩", "主观")
TRANSITIONS = ("硬切", "叠化", "黑场", "跳切", "划像")
# 软硬词：光线必须能区分质感，"很亮"这类不算描述
_SOFT_HARD = ("柔", "硬", "直射", "漫射", "散射", "透")
_FUZZY_DEFAULT = ["氛围感", "高级感", "唯美", "仿佛", "宛如", "不禁",
                  "很有感觉", "意境", "电影感", "如梦似幻"]


def load_fuzzy_words() -> list[str]:
    """C10-fuzzy 模糊词黑名单（config/fuzzy-words.json，缺失时用内置默认）。"""
    p = SKILL_DIR / "config/fuzzy-words.json"
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            words = data.get("fuzzy_words")
            if isinstance(words, list) and words:
                return [str(w) for w in words]
        except Exception:  # noqa: BLE001 — 配置坏掉退回默认，不阻断
            pass
    return _FUZZY_DEFAULT


def load_scenes(proj: Path) -> dict[str, dict]:
    """场景锚点库 bible/scenes.yaml；缺失或为空时返回 {}（不启用锚点检查）。"""
    data = load_yaml(proj / "bible/scenes.yaml")
    out: dict[str, dict] = {}
    if isinstance(data, dict):
        for s in data.get("scenes") or []:
            if isinstance(s, dict) and s.get("id"):
                out[str(s["id"])] = s
    return out


def match_scene(location: str, scenes: dict[str, dict]) -> dict | None:
    """location → 锚点：任一 alias 与 location 互为子串即匹配（取 alias 最长者）。"""
    loc = (location or "").strip()
    if not loc or not scenes:
        return None
    best, best_len = None, 0
    for s in scenes.values():
        for a in [s.get("name", ""), *(s.get("aliases") or [])]:
            a = str(a).strip()
            if a and (a in loc or loc in a):
                if len(a) > best_len:
                    best, best_len = s, len(a)
    return best


def norm_camera(v: str) -> str:
    """机位值归一：去掉「机位/镜头/运动」等后缀再比枚举。"""
    return re.sub(r"(机位|镜头|运动)$", "", (v or "").strip())


def find_fuzzy(text: str) -> str | None:
    """返回文本命中的第一个模糊词，无命中返回 None。"""
    for w in load_fuzzy_words():
        if w in (text or ""):
            return w
    return None


# ---------------------------------------------------------------- S1 立意
def check_premise(proj: Path) -> None:
    p = proj / "bible/premise.md"
    text = load_text(p)
    if not text:
        blocker("C0-missing", "bible/premise.md 不存在（S1 未完成）", str(p))
        return
    for key, label in [("Logline", "logline"), ("引擎", "设定引擎")]:
        if key not in text:
            blocker("C7-missing", f"premise.md 缺少「{key}」章节", str(p))
    # 五要素粗查：主角/欲望/阻碍至少出现
    for kw in ["主角", "欲望", "阻碍"]:
        if kw not in text:
            warn("C7-missing", f"premise.md 未提及「{kw}」，确认五要素齐全", str(p))
    check_cliches(text, str(p))


# ---------------------------------------------------------------- S2 人物
REQUIRED_CHAR_FIELDS = ["want", "fear", "secret", "lie", "wound", "arc"]
# 可拍的形象四件套：个性/外表/穿着/特征（剧本首次出场的【人物】行要与它一致）
REQUIRED_CHAR_DESC_FIELDS = ["persona", "appearance", "wardrobe", "signature"]
MIN_CHAR_DESC = 6  # 每项至少 6 个汉字，太短等于没写


def load_characters(proj: Path) -> dict[str, dict]:
    chars = {}
    cdir = proj / "bible/characters"
    if not cdir.exists():
        return chars
    for f in sorted(cdir.glob("*.yaml")):
        c = load_yaml(f)
        if isinstance(c, dict) and c.get("id"):
            chars[c["id"]] = c
        else:
            blocker("YAML-PARSE", f"{f.name} 缺 id 或格式错误", str(f))
    return chars


def check_characters(proj: Path) -> dict[str, dict]:
    chars = load_characters(proj)
    if len(chars) < 3:
        blocker("C0-missing", f"人物卡不足 3 份（当前 {len(chars)}），S2 未完成",
                str(proj / "bible/characters"))
    for cid, c in chars.items():
        loc = f"bible/characters/{cid}.yaml"
        for f in REQUIRED_CHAR_FIELDS:
            if not c.get(f):
                blocker("C7-missing", f"人物 {cid} 缺字段 {f}", loc)
        vs = c.get("voice_samples") or []
        if len(vs) < 3:
            blocker("C7-missing", f"人物 {cid} voice_samples 少于 3 句（当前 {len(vs)}）", loc)
        ns = c.get("never_say") or []
        if len(ns) < 2:
            blocker("C7-missing", f"人物 {cid} never_say 少于 2 句（当前 {len(ns)}）", loc)
        if not c.get("voice_rules"):
            warn("C7-missing", f"人物 {cid} 缺 voice_rules（声音规则）", loc)
        # C11 形象四件套：个性/外表/穿着/特征（QC 硬闸门）
        for f in REQUIRED_CHAR_DESC_FIELDS:
            v = str(c.get(f) or "").strip()
            if not v:
                blocker("C11-card-persona", f"人物 {cid} 缺「{f}」描述", loc)
            elif cjk_len(v) < MIN_CHAR_DESC:
                blocker("C11-card-persona",
                        f"人物 {cid} 的「{f}」仅 {cjk_len(v)} 字（至少 {MIN_CHAR_DESC} 字）", loc)
    return chars


# ---------------------------------------------------------------- S3 关系
def check_relations(proj: Path, chars: dict[str, dict]) -> list[dict]:
    rels = load_yaml(proj / "bible/relations.yaml")
    if rels is None:
        blocker("C0-missing", "bible/relations.yaml 不存在（S3 未完成）", str(proj))
        return []
    if not isinstance(rels, list) or not rels:
        blocker("C0-missing", "relations.yaml 为空", str(proj / "bible/relations.yaml"))
        return []
    loc = "bible/relations.yaml"
    # 两两有边（C8 附带：三角基本盘）
    ids = set(chars)
    touched = set()
    for i, r in enumerate(rels):
        for f in ["from", "to", "power_diff", "dependency", "unsaid", "tension"]:
            if not r.get(f):
                blocker("C8-missing", f"关系 #{i} 缺字段 {f}", loc)
        a, b = r.get("from"), r.get("to")
        if a in ids:
            touched.add(a)
        else:
            blocker("C8", f"关系 #{i} from={a} 不是已存在的人物 id", loc)
        if b in ids:
            touched.add(b)
        else:
            blocker("C8", f"关系 #{i} to={b} 不是已存在的人物 id", loc)
        pd = str(r.get("power_diff", ""))
        if any(x in pd for x in ["均等", "对称", "势均力敌"]):
            blocker("C8", f"关系 #{i} power_diff 必须不对称（当前: {pd}）", loc)
    missing = ids - touched
    if missing:
        blocker("C8", f"人物 {sorted(missing)} 与任何人无关系边", loc)
    return rels if isinstance(rels, list) else []


# ---------------------------------------------------------------- S4 结构
CLIFF_TYPES = {"揭露", "反转", "倒计时", "闯入"}


def check_structure(proj: Path, n_episodes: int) -> tuple[list[dict], dict[int, dict]]:
    hooks = load_yaml(proj / "structure/hooks.yaml")
    threads = load_yaml(proj / "structure/threads.yaml")
    movements = load_yaml(proj / "structure/movements.yaml")
    loc_h = "structure/hooks.yaml"

    if hooks is None or threads is None or movements is None:
        blocker("C0-missing", "structure/ 下 movements/hooks/threads 缺失（S4 未完成）",
                str(proj / "structure"))
        return [], {}

    if not isinstance(hooks, list) or len(hooks) < n_episodes:
        blocker("C0-missing", f"钩子表集数不足（{len(hooks) if isinstance(hooks, list) else 0}/{n_episodes}）",
                loc_h)
        return [], {}

    by_ep: dict[int, dict] = {}
    for h in hooks:
        ep = h.get("episode")
        if ep is None:
            blocker("C6", "钩子缺 episode 字段", loc_h)
            continue
        by_ep[ep] = h
        if not h.get("question_left_open"):
            blocker("C6", f"第 {ep} 集 question_left_open 为空（结尾无悬念=废集）", loc_h)
        if h.get("cliffhanger_type") not in CLIFF_TYPES:
            blocker("C6", f"第 {ep} 集 cliffhanger_type 非法: {h.get('cliffhanger_type')}", loc_h)
        if h.get("value_before") == h.get("value_after"):
            blocker("C3", f"第 {ep} 集 value_before == value_after（集级无价值翻转）", loc_h)

    # 相邻集悬念类型不得重复（C6）；最近 3 集相同给 W2
    eps = sorted(by_ep)
    for a, b in zip(eps, eps[1:]):
        if b == a + 1 and by_ep[a].get("cliffhanger_type") == by_ep[b].get("cliffhanger_type"):
            blocker("C6", f"第 {a}/{b} 集悬念类型重复: {by_ep[a].get('cliffhanger_type')}", loc_h)
    for i in range(len(eps) - 2):
        trio = [by_ep[e].get("cliffhanger_type") for e in eps[i:i + 3]]
        if len(set(trio)) == 1:
            warn("W2", f"第 {eps[i]}-{eps[i + 2]} 集悬念类型连续 3 集相同: {trio[0]}", loc_h)
    # 四类都要出现（季级）
    used = {by_ep[e].get("cliffhanger_type") for e in eps}
    if len(CLIFF_TYPES - used) > 0 and len(eps) >= 4:
        warn("W2", f"本季未使用的悬念类型: {sorted(CLIFF_TYPES - used)}", loc_h)

    # 伏笔时序（C2）+ 超期（W1）
    loc_t = "structure/threads.yaml"
    # W1 以"已写到第几集"为基准：规划阶段没有剧本则不报超期
    latest_ep = 0
    for i in range(1, n_episodes + 1):
        if (proj / f"episodes/e{i:02d}/script.md").exists():
            latest_ep = i
    if not isinstance(threads, list):
        blocker("YAML-PARSE", "threads.yaml 应为数组", loc_t)
        return hooks, by_ep
    for t in threads:
        tid = t.get("id", "?")
        planted, payoff = t.get("planted_at"), t.get("planned_payoff")
        if planted is None or payoff is None:
            blocker("C2", f"伏笔 {tid} 缺 planted_at/planned_payoff", loc_t)
            continue
        if payoff <= planted:
            blocker("C2", f"伏笔 {tid} 先回收后埋 (planted={planted} >= payoff={payoff})", loc_t)
        st = t.get("status", "planted")
        if st == "dropped" and not t.get("dropped_reason"):
            blocker("C2", f"伏笔 {tid} dropped 但无理由", loc_t)
        if st == "planted" and latest_ep - planted >= 3:
            warn("W1", f"伏笔 {tid} 已 {latest_ep - planted} 集未推进", loc_t)
    # 大结局前主线伏笔须有回收安排
    if isinstance(threads, list):
        for t in threads:
            if t.get("status") in ("planted", "building") and \
               (t.get("planned_payoff") or 0) > n_episodes:
                warn("W1", f"伏笔 {t.get('id')} 计划回收集超出季长", loc_t)

    # 钉死集
    pinned = (movements or {}).get("pinned_episodes") or []
    if len(pinned) < 4:
        warn("W2", f"钉死集仅 {len(pinned)} 个（建议 4: 付费卡点/中点/一无所有/大结局）",
             "structure/movements.yaml")
    return hooks, by_ep


# ---------------------------------------------------------------- S5 场景卡
def check_cards(proj: Path, chars: dict[str, dict], ep: int,
                hooks_by_ep: dict[int, dict], dead: set[str], visible_up_to: int) -> list[dict]:
    f = proj / f"episodes/e{ep:02d}/cards.yaml"
    cards = load_yaml(f)
    if cards is None:
        blocker("C0-missing", f"episodes/e{ep:02d}/cards.yaml 不存在（S5 未完成）", str(f))
        return []
    if not isinstance(cards, list) or not cards:
        blocker("C0-missing", "cards.yaml 为空", str(f))
        return []
    loc = str(f)
    qc = load_scene_qc()
    scenes = load_scenes(proj)   # 场景锚点库（存在才启用 scene_ref / palette_core 校验）
    for c in cards:
        sid = c.get("scene_id", "?")
        # C3 价值翻转
        if not c.get("value_before") or not c.get("value_after"):
            blocker("C3", f"{sid} 缺 value_before/value_after", loc)
        elif c["value_before"] == c["value_after"]:
            blocker("C3", f"{sid} 价值无翻转 (value_before == value_after)", loc)
        # 角色 id / 死人 / 可见性
        for cid in c.get("cast") or []:
            if cid not in chars:
                blocker("C8", f"{sid} cast 含未知人物 {cid}", loc)
                continue
            if cid in dead and not c.get("flashback"):
                blocker("C1", f"{sid} 已退场/死亡人物 {cid} 出场且未标 flashback", loc)
            vf = chars[cid].get("visible_from", 1)
            if vf > ep and not c.get("flashback"):
                blocker("C5", f"{sid} 人物 {cid} visible_from={vf}，第 {ep} 集不可见", loc)
        for f_ in ["objective", "obstacle", "turn", "information_delta", "must_happen"]:
            if not c.get(f_):
                blocker("C7", f"{sid} 缺字段 {f_}", loc)
        if c.get("estimated_seconds", 0) > 90:
            warn("W6", f"{sid} 预估 {c.get('estimated_seconds')}s 偏长", loc)

        # ---- C10 场景视觉三件套（QC 硬闸门）----
        sd = str(c.get("scene_description") or "").strip()
        if not sd:
            blocker("C10-card-scene", f"{sid} 缺 scene_description（场景详细描述）", loc)
        elif cjk_len(sd) < 20:
            blocker("C10-card-scene",
                    f"{sid} scene_description 仅 {cjk_len(sd)} 字（至少 20 字，写时间/地点/物件/风格）", loc)
        else:
            hit = find_fuzzy(sd)
            if hit:
                blocker("C10-fuzzy", f"{sid} scene_description 命中模糊词「{hit}」"
                                     f"（只写摄影机拍得到的可观察描述）", loc)
        # ---- C32：场景描述不得出现人物（名/群体动作/形象穿着表情）----
        c32 = _c32_scan(sd, qc, chars)
        if any(c32.values()):
            blocker("C32-scene-char-desc",
                    f"{sid} scene_description 含人物内容：{_c32_detail(c32)}"
                    f"（人物名/动作/形象穿着表情只属【人物】卡/【人物】行，"
                    f"场景描述只写摄影机拍得到的可观察事实）", loc)
        props = c.get("props")
        if not isinstance(props, list) or not props:
            blocker("C10-card-props", f"{sid} 缺 props（本场关键物件清单，至少 1 件）", loc)
        else:
            for p in props:
                if not isinstance(p, dict) or not str(p.get("name") or "").strip():
                    blocker("C10-card-props", f"{sid} 的 props 含缺 name 的条目: {p!r}", loc)
                elif not str(p.get("id") or "").strip():
                    blocker("C10-card-props", f"{sid} 的 props「{p.get('name')}」缺 id", loc)
        beats = c.get("visual_beats")
        if not isinstance(beats, list) or len(beats) < 2:
            blocker("C10-card-beats",
                    f"{sid} visual_beats 需 ≥2 条（当前 {len(beats) if isinstance(beats, list) else 0}）", loc)

        # ---- C10 v2：锚点引用 / 景别 / 机位 / 光线 / 色调（docs/scene-prompt-design.md）----
        # 锚点库存在时才启用 scene_ref 与 palette_core 校验
        if scenes:
            ref = str(c.get("scene_ref") or "").strip()
            if not ref:
                blocker("C10-card-ref", f"{sid} 缺 scene_ref（引用 bible/scenes.yaml 场景锚点）", loc)
            elif ref not in scenes:
                blocker("C10-card-ref", f"{sid} scene_ref「{ref}」不在 bible/scenes.yaml 中", loc)
            else:
                # 引用的锚点必须与 location 真实相关（防挂错锚点造成画面漂移）
                if match_scene(str(c.get("location") or ""), {ref: scenes[ref]}) is None:
                    blocker("C10-card-ref",
                            f"{sid} scene_ref「{ref}」与 location「{c.get('location')}」对不上"
                            f"（alias 与 location 无交集）", loc)
                # 色板必须包含锚点固定色，防跨集漂移
                palette = str(c.get("palette") or "")
                core = [str(x) for x in (scenes[ref].get("palette_core") or [])]
                missing = [x for x in core if x not in palette]
                if c.get("palette") and missing:
                    blocker("C10-card-palette",
                            f"{sid} palette 缺锚点固定色 {missing}（锚点 {ref} 的 palette_core）", loc)
        shot = str(c.get("shot_size") or "").strip()
        if not shot:
            blocker("C10-card-shot", f"{sid} 缺 shot_size（景别）", loc)
        elif shot not in SHOT_SIZES:
            blocker("C10-card-shot",
                    f"{sid} shot_size「{shot}」不在枚举 {'/'.join(SHOT_SIZES)}", loc)
        cam = str(c.get("camera") or "").strip()
        if not cam:
            blocker("C10-card-shot", f"{sid} 缺 camera（机位/运镜）", loc)
        elif norm_camera(cam) not in CAMERAS:
            blocker("C10-card-shot",
                    f"{sid} camera「{cam}」不在枚举 {'/'.join(CAMERAS)}", loc)
        lighting = str(c.get("lighting") or "").strip()
        if not lighting:
            blocker("C10-card-light", f"{sid} 缺 lighting（光线：光源+软硬）", loc)
        elif cjk_len(lighting) < 6 or "光" not in lighting:
            blocker("C10-card-light",
                    f"{sid} lighting「{lighting}」过短或不含「光」（≥6 字且写明光源）", loc)
        elif not any(w in lighting for w in _SOFT_HARD):
            blocker("C10-card-light",
                    f"{sid} lighting「{lighting}」缺软硬词（柔/硬/直射/漫射/散射/透）", loc)
        palette = str(c.get("palette") or "").strip()
        if not palette:
            blocker("C10-card-palette", f"{sid} 缺 palette（色调）", loc)
        elif cjk_len(palette) < 4:
            blocker("C10-card-palette", f"{sid} palette「{palette}」过短（≥4 字）", loc)
    # 末场悬念与钩子一致
    last, h = cards[-1], hooks_by_ep.get(ep)
    if h:
        ct_last = last.get("cliffhanger_type")
        if not ct_last:
            blocker("C6", f"第 {ep} 集末场缺 cliffhanger_type", loc)
        elif ct_last != h.get("cliffhanger_type"):
            blocker("C6", f"第 {ep} 集末场悬念 {ct_last} ≠ 钩子表 {h.get('cliffhanger_type')}", loc)
    return cards


# ---------------------------------------------------------------- S6 剧本
def split_scenes(text: str) -> list[tuple[str, str]]:
    """按「## 场景 」切成 [(标题, 场景块)]，第一块片头会被丢弃。"""
    parts = re.split(r"(?m)^(?=## 场景 )", text or "")
    out: list[tuple[str, str]] = []
    for i, p in enumerate(parts):
        if i == 0 and not p.lstrip().startswith("## 场景"):
            continue
        first = p.splitlines()[0].strip() if p.strip() else ""
        out.append((first, p))
    return out


def match_char(display: str, chars: dict[str, dict]) -> str | None:
    """在场人物行的显示名 → 人物卡 id（name / 括号前基名 / aliases / 子串）。"""
    d = (display or "").strip()
    if not d:
        return None
    for cid, c in chars.items():
        nm = str(c.get("name") or "")
        base = re.split(r"[（(]", nm)[0].strip()
        if d == nm or d == base:
            return cid
        for a in c.get("aliases") or []:
            if d == str(a).strip():
                return cid
    for cid, c in chars.items():
        nm = str(c.get("name") or "")
        base = re.split(r"[（(]", nm)[0].strip()
        if d in nm or (base and base in d):
            return cid
        for a in c.get("aliases") or []:
            if str(a).strip() and str(a).strip() in d:
                return cid
    return None


# 剧本【场景】行 8 标签（C10 v2：时间/地点 + 镜头四要素 + 物件/风格）
SCENE_TAGS = ("时间", "地点", "景别", "机位", "光线", "色调", "物件", "风格")
CHAR_TAGS = ("个性", "外表", "穿着", "特征")


def _tag_value(line: str, tag: str) -> str:
    """取「标签：值」的值；支持全角/半角冒号与 ｜ 分隔。"""
    m = re.search(rf"{tag}[：:]\s*([^｜|【\n]*)", line)
    return (m.group(1) if m else "").strip()


def _check_visual_qc(text: str, chars: dict[str, dict], loc: str) -> None:
    """C10 场景描述 + C11 人物描述的剧本侧检查。"""
    qc = load_scene_qc()
    scenes = split_scenes(text)
    if not scenes:
        blocker("C10-script-scene", "剧本没有任何「## 场景 」段落", loc)
        return
    if not chars:
        blocker("C0-missing", "人物卡缺失，无法校验【人物】描述", loc)
        return

    seen: set[str] = set()   # 本集已出场角色（含描述）
    for i, (title, block) in enumerate(scenes, 1):
        # ---------- 场景：【场景】行 + 四要素 + 描述段 ----------
        m = re.search(r"^(【场景】[^\n]*)\n?(.*?)(?=^【节拍|^## |\Z)",
                      block, flags=re.S | re.M)
        if not m:
            blocker("C10-script-scene",
                    f"{title or '场景 ' + str(i)} 缺【场景】行（时间/地点/物件/风格 + 可拍描述）", loc)
        else:
            head, body = m.group(1), m.group(2)
            # 【调度】【场接】是导演注，不参与「场景描述是否够长/是否有模糊词」的判断
            body = re.sub(r"(?m)^【(?:调度|场接)】[^\n]*\n?", "", body).strip()
            for tag in SCENE_TAGS:
                v = _tag_value(head, tag)
                if not v:
                    blocker("C10-script-scene-tags",
                            f"{title or '场景 ' + str(i)} 的【场景】行缺「{tag}：」", loc)
                elif cjk_len(v) < 2 and tag != "机位":
                    # 机位可为单字枚举（推/拉/摇/移/跟），由下方枚举校验兜底
                    blocker("C10-script-scene-tags",
                            f"{title or '场景 ' + str(i)} 的「{tag}」内容过短", loc)
            # C10 v2：镜头四要素的枚举与质感校验
            shot = _tag_value(head, "景别")
            if shot and shot not in SHOT_SIZES:
                blocker("C10-script-shot",
                        f"{title or '场景 ' + str(i)} 景别「{shot}」不在枚举 "
                        f"{'/'.join(SHOT_SIZES)}", loc)
            cam = _tag_value(head, "机位")
            if cam and norm_camera(cam) not in CAMERAS:
                blocker("C10-script-shot",
                        f"{title or '场景 ' + str(i)} 机位「{cam}」不在枚举 "
                        f"{'/'.join(CAMERAS)}", loc)
            light = _tag_value(head, "光线")
            if light and ("光" not in light or not any(w in light for w in _SOFT_HARD)):
                blocker("C10-script-light",
                        f"{title or '场景 ' + str(i)} 光线「{light}」需含「光」和软硬词"
                        f"（柔/硬/直射/漫射/散射/透）", loc)
            tone = _tag_value(head, "色调")
            if tone and cjk_len(tone) < 4:
                blocker("C10-script-palette",
                        f"{title or '场景 ' + str(i)} 色调「{tone}」过短（≥4 字）", loc)
            if cjk_len(body) < 30:
                blocker("C10-script-scene-body",
                        f"{title or '场景 ' + str(i)} 场景描述仅 {cjk_len(body)} 字"
                        f"（标签之外还需 ≥30 字可拍描述）", loc)
            hit = find_fuzzy(body)
            if hit:
                blocker("C10-fuzzy",
                        f"{title or '场景 ' + str(i)} 描述段命中模糊词「{hit}」"
                        f"（只写摄影机拍得到的可观察描述）", loc)
            # ---- C32：【场景】行 + 描述段不得出现人物（名/群体动作/形象穿着表情）----
            # 扫描口径 = 【场景】行 + 描述段；【视角】等导演注段不在范围内
            desc = re.sub(r"(?m)^【视角】[^\n]*\n?", "", body).strip()
            c32 = _c32_scan(head + "\n" + desc, qc, chars)
            if any(c32.values()):
                blocker("C32-scene-char-desc",
                        f"{title or '场景 ' + str(i)} 【场景】行/描述段含人物内容：{_c32_detail(c32)}"
                        f"（人物名/动作/形象穿着表情只属【人物】行，"
                        f"场景描述只写摄影机拍得到的可观察事实）", loc)

        # ---------- 人物：本集首次出场必须有【人物】行 ----------
        persona_lines = [ln.strip() for ln in block.splitlines()
                         if ln.strip().startswith("【人物】")]
        first_in_scene: dict[str, str] = {}   # cid -> 显示名
        # 只认紧跟场景标题的那一个括号行（其余（…）是动作/字幕说明）
        cast_line = ""
        blines = block.splitlines()
        for k, ln in enumerate(blines):
            s = ln.strip()
            if s.startswith("（") and s.endswith("）"):
                if k and blines[k - 1].strip().startswith("## 场景"):
                    cast_line = s[1:-1]
                break
        for name in re.split(r"[、,，·/]", cast_line):
            name = name.strip()
            if not name:
                continue
            cid = match_char(name, chars)
            if not cid:
                warn("W10-name", f"{title or '场景 ' + str(i)} 在场人物「{name}」"
                                 f"未匹配到人物卡（补 aliases 或核对 name）", loc)
                continue
            if cid not in seen:
                first_in_scene.setdefault(cid, name)

        for cid, display in first_in_scene.items():
            nm = str(chars[cid].get("name") or display)
            base = re.split(r"[（(]", nm)[0].strip()
            hit = next((ln for ln in persona_lines
                        if base in ln or display in ln), None)
            if hit is None:
                blocker("C11-script-persona",
                        f"{title or '场景 ' + str(i)} 中「{display}」本集首次出场，"
                        f"缺【人物】行（个性/外表/穿着/特征）", loc)
            else:
                for tag in CHAR_TAGS:
                    v = _tag_value(hit, tag)
                    if not v:
                        blocker("C11-script-persona-tags",
                                f"{title or '场景 ' + str(i)} 的【人物】{display} 缺「{tag}：」", loc)
                    elif cjk_len(v) < 2:
                        blocker("C11-script-persona-tags",
                                f"{title or '场景 ' + str(i)} 的【人物】{display}「{tag}」内容过短", loc)
            seen.add(cid)


def load_extras(proj: Path) -> list[dict]:
    """bible/extras.yaml 群演/画外说话人登记表（可选文件）。"""
    data = load_yaml(proj / "bible/extras.yaml")
    if isinstance(data, dict) and isinstance(data.get("extras"), list):
        return [e for e in data["extras"] if isinstance(e, dict)]
    return []


def speaker_set(chars: dict[str, dict], extras: list[dict]) -> set[str]:
    """台词说话人的合法名字集合：人物卡 name / 括号前基名 / aliases + extras 登记名。"""
    out: set[str] = set()
    for c in (chars or {}).values():
        nm = str(c.get("name") or "")
        out.add(nm)
        out.add(re.split(r"[（(]", nm)[0].strip())
        for a in c.get("aliases") or []:
            out.add(str(a).strip())
    for e in extras:
        out.add(str(e.get("name") or "").strip())
        for a in e.get("aliases") or []:
            out.add(str(a).strip())
    out.discard("")
    return out


_CHAIN_WORDS = ("然后", "接着", "随后", "紧接着")
# 「最后」只有在承接连词位置（句首或逗号/句号后）才算串联；「最后一箱/最后通知」是名词
_CHAIN_LAST_RE = re.compile(r"(?:^|[，。；])\s*最后[，]?")
_SCENE_TAG_RE = re.compile(r"｜|(?:^|\s)(时间|地点|景别|机位|光线|色调|物件|风格)[：:]")


def _check_beat_qc(text: str, loc: str, chars: dict | None = None,
                   extras: list[dict] | None = None) -> None:
    """C12/W11 节拍动作、台词与环境变化 QC（为竖屏短视频服务，规则见 stage-script.md）。"""
    cfg = json.loads((SKILL_DIR / "config/fuzzy-words.json").read_text(encoding="utf-8"))
    psych = cfg.get("psych_words") or []
    fuzzy = cfg.get("fuzzy_words") or []
    env_verbs = cfg.get("env_change_verbs") or []
    perf = performance_text(text)
    known = speaker_set(chars or {}, extras or [])

    for sc in re.split(r"(?m)^(?=## 场景 )", perf):
        if not sc.startswith("## 场景"):
            continue
        for pos, (title, lines) in enumerate(beat_blocks(sc), 1):
            # ---- C12-beat-duration：标题必带「约 X 秒」----
            b_dur_val = beat_duration(title)
            if b_dur_val is None:
                blocker("C12-beat-duration",
                        f"{title} 缺时长标注（例：{title.split('】')[0] if '】' in title else title}】约 20 秒）",
                        loc)
            elif b_dur_val > 300:
                # C17-beat-duration-cap：单节拍时长严禁超过 5 分钟 (300 秒)
                blocker("C17-beat-duration-cap",
                        f"{title} 时长约 {b_dur_val} 秒超过 5 分钟 (300s) 上限（QC 硬关卡：单节拍严禁超过 5 分钟）",
                        loc)
            # ---- C12-beat-number：场景内编号从 1 递增且唯一 ----
            m_no = re.match(r"【节拍\s*(\d+)", title)
            if m_no and int(m_no.group(1)) != pos:
                blocker("C12-beat-number",
                        f"{title} 编号应为 {pos}（场景内节拍从 1 连续编号，唯一）", loc)

            acts = action_lines(lines)
            # ---- C12-beat-action：每节拍 ≥1 条可拍动作行，最长 ≥6 字 ----
            if not acts:
                blocker("C12-beat-action",
                        f"{title} 缺可拍动作行（每节拍至少 1 条非台词动作/环境行）", loc)
            elif max(cjk_len(a) for a in acts) < 6:
                blocker("C12-beat-action",
                        f"{title} 动作行过短（最长 {max(cjk_len(a) for a in acts)} 字，需 ≥6 字的具体动作）",
                        loc)

            for a in acts:
                for w in psych:
                    if w in a:
                        blocker("C12-action-psych",
                                f"{title} 动作行命中心理词「{w}」：{a[:40]}…（心理活动改写成可拍动作）",
                                loc)
                for w in fuzzy:
                    if w in a:
                        blocker("C12-action-fuzzy",
                                f"{title} 动作行命中模糊词「{w}」：{a[:40]}…（只写拍得到的画面）", loc)
                if cjk_len(a) > 60:
                    warn("W11-action-long",
                         f"{title} 动作行 {cjk_len(a)} 字超 60 字上限，拆成两镜", loc)
                # ---- C12-action-chain：时间串联词 / 分号串多动作 ----
                hit_w = next((w for w in _CHAIN_WORDS if w in a), None)
                if not hit_w and _CHAIN_LAST_RE.search(a):
                    hit_w = "最后"
                if hit_w or "；" in a or ";" in a:
                    blocker("C12-action-chain",
                            f"{title} 动作行用「{hit_w or ('；' if '；' in a else ';')}」串联多个动作：{a[:40]}…"
                            f"（一个动作句一个连续动作簇，切镜进镜头表）", loc)
                # ---- C12-action-scene：场景标签不许写进动作行 ----
                if _SCENE_TAG_RE.search(a):
                    blocker("C12-action-scene",
                            f"{title} 动作行混入场景标签（时间/地点/光线…）：{a[:40]}…（归【场景】说明块）",
                            loc)

            # ---- 台词行：C12-mixed-line / C12-speaker ----
            run = best = 0
            for l in lines:
                p = parse_dialogue(l)
                if not p:
                    run = 0
                    continue
                run += 1
                best = max(best, run)
                base, _paren, _body = p
                if "、" in base:
                    blocker("C12-speaker",
                            f"{title} 多说话人合写：{l[:40]}…（一行一条，拆成两行）", loc)
                elif base not in known:
                    if cjk_len(base) >= 5:
                        blocker("C12-mixed-line",
                                f"{title} 动作与台词混行：{l[:40]}…（动作与「角色名：台词」拆成两行）",
                                loc)
                    else:
                        blocker("C12-speaker",
                                f"{title} 说话人「{base}」未登记（人物卡 name/aliases 或 bible/"
                                f"extras.yaml；若为动作+台词混行请拆行）", loc)
            # ---- W11-dialogue-dense：连续 ≥5 行台词无动作穿插 ----
            if best >= 5:
                warn("W11-dialogue-dense",
                     f"{title} 连续 {best} 行台词无动作/反应穿插（对白过密，竖屏字幕会吃掉表演）",
                     loc)
            # ---- W11-env-change：节拍动作行至少 1 条含环境/道具状态变化 ----
            if not any(any(w in a for w in env_verbs) for a in acts):
                warn("W11-env-change",
                     f"{title} 未见环境/道具状态变化的动作行（光线、声音、人流、物件至少变一处）",
                     loc)


def collect_dead(proj: Path, up_to_ep: int) -> set[str]:
    """从 e01..e{up_to_ep-1} 的 state.yaml 收集 dead/written_out 人物。"""
    dead = set()
    for i in range(1, up_to_ep):
        st = load_yaml(proj / f"episodes/e{i:02d}/state.yaml")
        if not isinstance(st, dict):
            continue
        for cid, c in (st.get("characters") or {}).items():
            if isinstance(c, dict) and (c.get("dead") or c.get("written_out")):
                dead.add(cid)
    return dead


def _check_duration_sums(text: str, cards: list, target: int, loc: str) -> None:
    """C13 时长求和（事实源=节拍标题「约 X 秒」）：
    每场 Σ 节拍 = 卡片 estimated_seconds；全集 Σ = target ±2%。"""
    if not target:
        return
    total_all = 0.0
    complete = True
    scenes = split_scenes(performance_text(text))
    for i, (title, block) in enumerate(scenes):
        durs: list[int] = []
        for ln in block.splitlines():
            s = ln.strip()
            if s.startswith("【节拍") or s.startswith("【末"):
                d = beat_duration(s)
                if d is None:
                    complete = False      # 缺标注由 C12-beat-duration 报
                else:
                    durs.append(d)
        if not durs or not complete:
            complete = complete and bool(durs)
            continue
        ssum = sum(durs)
        total_all += ssum
        card = cards[i] if i < len(cards) and isinstance(cards[i], dict) else {}
        card_s = int(card.get("estimated_seconds") or 0)
        if card_s and card_s != ssum:
            blocker("C13-scene-sum",
                    f"{title} 节拍时长 Σ={ssum}s ≠ 卡片 estimated_seconds={card_s}s"
                    f"（改标注或改卡片，两者必须相等）", loc)
    if complete and total_all and \
            abs(total_all - target) > target * 0.02:
        blocker("C13-episode-sum",
                f"全集节拍时长 Σ={total_all:.0f}s，偏离目标 {target}s 超过 ±2%"
                f"（区间 {target * 0.98:.1f}–{target * 1.02:.1f}s）", loc)


BEAT_TYPES = ("hook", "setup", "conflict", "turn", "payoff")


def check_beats(proj: Path, ep: int, chars: dict[str, dict], extras: list[dict],
                cards: list, target: int, text: str) -> None:
    """C13/C14：beats.yaml 镜头表存在性、与 script.md 同步、镜头时长质量。"""
    f = proj / f"episodes/e{ep:02d}/beats.yaml"
    if not f.exists():
        blocker("C13-beats-missing",
                f"episodes/e{ep:02d}/beats.yaml 缺失（S6 必交机器可读节拍/镜头表）", str(f))
        return
    loc = str(f)
    data = load_yaml(f)
    if not isinstance(data, dict):
        return

    known = speaker_set(chars, extras)
    scenes_script = split_scenes(performance_text(text))
    scenes_yaml = data.get("scenes")
    if not isinstance(scenes_yaml, list):
        blocker("C13-beats-sync", "beats.yaml 缺 scenes 列表", loc)
        return
    if data.get("target_seconds") not in (None, target):
        blocker("C13-beats-sync",
                f"target_seconds={data.get('target_seconds')} ≠ project.yaml {target}", loc)
    if len(scenes_yaml) != len(scenes_script):
        blocker("C13-beats-sync",
                f"beats.yaml 场景数 {len(scenes_yaml)} ≠ script.md {len(scenes_script)}", loc)

    seen_ids: set[str] = set()
    prop_ids_by_scene: dict[int, set] = {}
    all_episode_shots: list[dict] = []
    for i, sy in enumerate(scenes_yaml):
        if not isinstance(sy, dict):
            continue
        loc_i = f"{loc}#scene{i + 1}"
        card = cards[i] if i < len(cards) and isinstance(cards[i], dict) else {}
        beats = sy.get("beats")
        if not isinstance(beats, list) or not beats:
            blocker("C13-beats-sync", f"场景 {sy.get('scene_id')} 缺 beats", loc)
            continue
        # 场景级：id / 时长求和 / 卡片一致 / 连续性字段
        if sy.get("scene_id") != card.get("scene_id"):
            blocker("C13-beats-sync",
                    f"scene_id「{sy.get('scene_id')}」≠ 卡片「{card.get('scene_id')}」", loc_i)
        if sy.get("scene_ref") is None:
            blocker("C13-beats-sync", "场景缺 scene_ref（连续性字段）", loc_i)
        for fld in ("screen_direction", "eyeline"):
            if not str(sy.get(fld) or "").strip():
                blocker("C13-beats-sync", f"场景缺 {fld}（连续性字段，见 stage-script.md）", loc_i)
        ysum = sum(int(b.get("duration_sec") or 0) for b in beats if isinstance(b, dict))
        card_s = int(card.get("estimated_seconds") or 0)
        if int(sy.get("estimated_seconds") or 0) != ysum:
            blocker("C13-beats-sync",
                    f"场景 {sy.get('scene_id')} estimated_seconds={sy.get('estimated_seconds')} "
                    f"≠ Σ beats={ysum}s", loc_i)
        if card_s and ysum != card_s:
            blocker("C13-scene-sum",
                    f"场景 {sy.get('scene_id')} Σ beats={ysum}s ≠ 卡片 estimated_seconds={card_s}s",
                    loc_i)
        prop_ids_by_scene[i] = {str(p.get("id")) for p in (card.get("props") or [])
                                if isinstance(p, dict) and p.get("id")}

        # 节拍级：与 script.md 逐拍同步
        script_beats = beat_blocks(scenes_script[i][1]) if i < len(scenes_script) else []
        if len(beats) != len(script_beats):
            blocker("C13-beats-sync",
                    f"场景 {sy.get('scene_id')} beats 数 {len(beats)} ≠ script.md 节拍数 "
                    f"{len(script_beats)}", loc_i)
        for j, b in enumerate(beats):
            if not isinstance(b, dict):
                continue
            bid = str(b.get("beat_id") or "")
            if not bid or bid in seen_ids:
                blocker("C13-beats-sync", f"beat_id「{bid}」缺失或重复（须全局唯一）", loc_i)
            seen_ids.add(bid)
            if b.get("beat_type") not in BEAT_TYPES:
                blocker("C13-beats-sync",
                        f"{bid} beat_type「{b.get('beat_type')}」不在 {'/'.join(BEAT_TYPES)}", loc_i)
            if cjk_len(str(b.get("action") or "")) < 6:
                blocker("C13-beats-sync", f"{bid} 缺动作 action（≥6 字）", loc_i)
            if j >= len(script_beats):
                continue
            st, slines = script_beats[j]
            sd = beat_duration(st)
            b_sec = int(b.get("duration_sec") or 0)
            if b_sec > 300:
                blocker("C17-beat-duration-cap",
                        f"{bid} duration_sec={b_sec}s 超过 5 分钟 (300s) 上限（QC 硬关卡：单节拍严禁超过 5 分钟）",
                        loc_i)
            if sd is not None and b_sec != sd:
                blocker("C13-beats-sync",
                        f"{bid} duration_sec={b.get('duration_sec')} ≠ 标题「约 {sd} 秒」", loc_i)
            if str(b.get("marker") or "").strip() != beat_marker(st):
                blocker("C13-beats-sync",
                        f"{bid} marker「{b.get('marker')}」≠ script.md「{beat_marker(st)}」", loc_i)
            # 台词逐条同步（镜头 dialogue 拼回 = script 台词）
            s_dlg = [parse_dialogue(l) for l in slines if parse_dialogue(l)]
            y_dlg = []
            shots = b.get("shots")
            if not isinstance(shots, list) or not shots:
                blocker("C13-beats-sync", f"{bid} 缺 shots（镜头表）", loc_i)
                continue
            shot_sum = 0
            for k, sh in enumerate(shots):
                if not isinstance(sh, dict):
                    continue
                sid = str(sh.get("shot_id") or "")
                if not sid or sid in seen_ids:
                    blocker("C13-beats-sync", f"shot_id「{sid}」缺失或重复", loc_i)
                seen_ids.add(sid)
                dur = int(sh.get("duration_sec") or 0)
                if dur < 4 or dur > 10:
                    blocker("C14-shot-duration",
                            f"{sid} 时长 {dur}s 不在 4–10 秒区间（超 10s 的连续动作标 "
                            f"segment 续拍分段）", loc_i)
                shot_sum += dur
                all_episode_shots.append(sh)
                if sh.get("shot_size") not in SHOT_SIZES:
                    blocker("C14-shot-duration",
                            f"{sid} shot_size「{sh.get('shot_size')}」不在枚举 "
                            f"{'/'.join(SHOT_SIZES)}", loc_i)
                if sh.get("camera_motion") not in CAMERAS:
                    blocker("C14-shot-duration",
                            f"{sid} camera_motion「{sh.get('camera_motion')}」不在枚举 "
                            f"{'/'.join(CAMERAS)}", loc_i)
                # C16-duration-motion-match：超短镜头（<=4s）严禁使用环绕
                if dur <= 4 and sh.get("camera_motion") == "环绕":
                    blocker("C16-duration-motion-match",
                            f"{sid} 镜头时长仅 {dur}s 却指定「环绕」运镜（物理时间不足以完成平稳环绕，易造成画面眩晕失控，环绕需 >4s）",
                            loc_i)
                # C17-shot-duration-dynamic：短视频镜头 >5s（如 6.0s 等）若为静态固定机位且无台词无道具流变，报硬拦截
                if dur > 5 and sh.get("camera_motion") == "固定" and not (sh.get("dialogue") or sh.get("prop_delta")):
                    blocker("C17-shot-duration-dynamic",
                            f"{sid} 镜头时长 {dur}s 超过 5s 却为静止固定机位且无台词/道具流转（短视频留存死穴：超 5s 镜头必须具备运镜推进或核心对白动作，防画面停滞）",
                            loc_i)
                # C15-dialogue-shot：远景严禁承载 ≥12 字的长台词
                if sh.get("shot_size") == "远景":
                    for d in sh.get("dialogue") or []:
                        if isinstance(d, dict):
                            dlg_txt = str(d.get("text") or "").strip()
                            if cjk_len(dlg_txt) >= 12:
                                blocker("C15-dialogue-shot",
                                        f"{sid} 远景镜头不应承载重要交锋台词（台词「{dlg_txt[:10]}…」达 {cjk_len(dlg_txt)} 字 ≥12 字，竖屏手机远景人像过小观众无法看清表情动作，需切中近景/近景）",
                                        loc_i)
                ang = sh.get("angle")
                if ang and ang not in ANGLES:
                    blocker("C14-shot-enum",
                            f"{sid} angle「{ang}」不在枚举 {'/'.join(ANGLES)}", loc_i)
                trans = sh.get("transition")
                if trans and trans not in TRANSITIONS:
                    blocker("C14-shot-enum",
                            f"{sid} transition「{trans}」不在枚举 {'/'.join(TRANSITIONS)}", loc_i)
                focus = sh.get("focus_char")
                if focus and focus not in chars and focus not in known:
                    blocker("C14-focus-char",
                            f"{sid} focus_char「{focus}」未匹配到人物卡 id 或登记名", loc_i)
                p_delta = sh.get("prop_delta")
                if p_delta is not None:
                    if not (isinstance(p_delta, dict) and p_delta.get("prop_id") and "to" in p_delta):
                        blocker("C14-prop-delta",
                                f"{sid} prop_delta 格式不合法（需包含 prop_id 与 to 状态）", loc_i)
                    elif prop_ids_by_scene.get(i) and str(p_delta.get("prop_id")) not in prop_ids_by_scene[i]:
                        blocker("C14-prop-delta",
                                f"{sid} prop_delta 的 prop_id「{p_delta.get('prop_id')}」未在场景卡 props 登记", loc_i)
                if sh.get("segment") is not None:
                    seg = sh.get("segment") or {}
                    if not (isinstance(seg, dict) and seg.get("continuation") and
                            seg.get("index") and seg.get("total")):
                        blocker("C14-shot-duration",
                                f"{sid} segment 标注不完整（需 index/total/continuation）", loc_i)
                for pid in sh.get("prop_ids") or []:
                    if prop_ids_by_scene.get(i) and str(pid) not in prop_ids_by_scene[i]:
                        blocker("C14-shot-duration",
                                f"{sid} prop_ids「{pid}」未在场景卡 props 登记", loc_i)
                for cid_ in sh.get("costume_ids") or []:
                    if chars and str(cid_) not in chars:
                        blocker("C14-shot-duration",
                                f"{sid} costume_ids「{cid_}」不是人物 id", loc_i)
                for d in sh.get("dialogue") or []:
                    if isinstance(d, dict):
                        y_dlg.append((str(d.get("speaker") or ""),
                                      str(d.get("text") or "").strip()))
            if shot_sum != int(b.get("duration_sec") or 0):
                blocker("C14-shot-duration",
                        f"{bid} Σ 镜头 {shot_sum}s ≠ duration_sec {b.get('duration_sec')}s", loc_i)
            if len(y_dlg) != len(s_dlg):
                blocker("C13-beats-sync",
                        f"{bid} 台词数 {len(y_dlg)} ≠ script.md {len(s_dlg)}", loc_i)
            else:
                for (ysp, ytx), (ssp, _sp, stx) in zip(y_dlg, s_dlg):
                    if ysp != ssp or ytx != stx:
                        blocker("C13-beats-sync",
                                f"{bid} 台词不同步：beats「{ysp}：{ytx}」vs script「{ssp}：{stx}」",
                                loc_i)

    # ---- 短视频（9:16 竖屏）最优实践全量质检 ----
    if all_episode_shots:
        total_ep_dur = sum(int(sh.get("duration_sec") or 0) for sh in all_episode_shots)
        far_dur = sum(int(sh.get("duration_sec") or 0) for sh in all_episode_shots
                      if sh.get("shot_size") in ("远景", "全景"))
        # C15-far-shot-ratio：全景/远景镜头时长占比不得超过 25%
        if total_ep_dur > 0 and (far_dur / total_ep_dur) > 0.25:
            blocker("C15-far-shot-ratio",
                    f"第 {ep} 集远景/全景镜头总时长 {far_dur}s，占比 {far_dur / total_ep_dur * 100:.1f}% 超过 25% 上限"
                    f"（竖屏 9:16 画幅应以中近景/特写为主，过多远景造成人脸与动作过小，严重影响手机端留存率）",
                    loc)

        # C18-three-second-hook：短视频前 3 秒生理学奇观契约（全集第 1 个镜头时长 ≤4s，景别禁远景）
        first_shot = all_episode_shots[0]
        first_dur = int(first_shot.get("duration_sec") or 0)
        if first_dur > 4:
            blocker("C18-three-second-hook",
                    f"第 {ep} 集开场第 1 镜头 {first_shot.get('shot_id')} 时长 {first_dur}s 超过 4 秒（短视频前 3 秒生死线：开场第 1 镜必须 ≤4 秒快速抓住观众眼球，严禁开场拖沓）",
                    loc)
        if first_shot.get("shot_size") == "远景":
            blocker("C18-three-second-hook",
                    f"第 {ep} 集开场第 1 镜头 {first_shot.get('shot_id')} 景别为「远景」（短视频前 3 秒禁忌：手机端开场远景人物过小无吸睛点，必须使用特写/近景/有视觉奇观的中景）",
                    loc)

        # W12-shot-variety：防视觉疲劳告警（连续 3 个镜头景别完全相同）
        for k in range(2, len(all_episode_shots)):
            s0 = all_episode_shots[k - 2]
            s1 = all_episode_shots[k - 1]
            s2 = all_episode_shots[k]
            sz0, sz1, sz2 = s0.get("shot_size"), s1.get("shot_size"), s2.get("shot_size")
            if sz0 and sz0 == sz1 == sz2:
                warn("W12-shot-variety",
                     f"镜头 {s0.get('shot_id')}–{s2.get('shot_id')} 连续 3 镜均为「{sz0}」"
                     f"（竖屏快节奏易造成单调与视觉疲劳，建议交替景别推进视点与情绪）",
                     loc)


# ---------------------------------------------------------------- C23/C24/C25 场景戏剧化
# 设计依据：docs/scene-dramaturgy-camera.md、references/stage-scene-design.md
DRAMATIC_FUNCTIONS = ("establish", "hook", "pressure", "counter", "reveal",
                      "turn", "reaction", "aftermath", "cliffhanger")
CONFLICT_MOVES = ("pressure", "counter", "turn", "reveal", "aftermath")
STAGING_TAGS = ("站位", "距离", "权力", "支点", "走位")
POWER_SPECIAL = ("ensemble", "environment")
C26_GEO_FIELDS = ("own_side", "other_side", "divider", "depth", "color_split")
C26_ANGLE_FIELDS = ("viewpoint", "shot_size", "foreground", "background",
                    "shows_both", "task")

# ---------------------------------------------------------------- C27 场景衔接
# 设计依据：docs/scene-dramaturgy-camera.md 第 5 节、references/stage-scene-design.md
LINK_RELATIONS = ("escalation", "contrast", "consequence", "reversal",
                  "reveal", "parallel", "aftermath")
LINK_SPACES = ("same", "adjacent", "inside", "opposite", "elsewhere")
LINK_TIMES = ("continuous", "immediate", "later", "parallel", "flashback")
LINK_MATCHES = ("hard_cut", "match_cut", "action_match", "eyeline_match",
                "graphic_match", "sound_bridge", "contrast_cut",
                "cross_cut", "smash_cut")
# C28：关系类型与转场/匹配必须自洽（设计依据 docs/scene-relations-best-practices.md）
LINK_HARD_CUT_MATCHES = ("hard_cut", "contrast_cut", "smash_cut", "cross_cut")
LINK_FANCY_TRANSITIONS = ("叠化", "划像")
LINK_REORIENT = ("same_side", "opposite_side", "new_axis")
LINK_FIELDS = ("from", "relation", "relation_note", "space", "time",
               "transition", "match", "reorient", "bridge",
               "power_shift", "audience_gain")
# beats.yaml 只投影会影响分镜/剪辑的字段，其余以下游读取卡片为准
LINK_BEATS_FIELDS = ("from", "transition", "match", "bridge", "reorient")
LINK_TAGS = ("上承", "关系", "空间", "时间", "转场", "承接", "重定位", "权力")
LINK_RELATION_LABELS = {
    "escalation": "升级", "contrast": "对照", "consequence": "因果",
    "reversal": "反转", "reveal": "揭示", "parallel": "平行",
    "aftermath": "余波",
}
LINK_SPACE_LABELS = {
    "same": "同一空间", "adjacent": "相邻空间", "inside": "深入内侧",
    "opposite": "对立空间", "elsewhere": "另一地点",
}
LINK_TIME_LABELS = {
    "continuous": "紧接", "immediate": "随即", "later": "稍后",
    "parallel": "同时", "flashback": "闪回",
}
LINK_REORIENT_LABELS = {
    "same_side": "同侧重定位", "opposite_side": "异侧重定位", "new_axis": "新轴线",
}
_RELATION_WORDS = {
    "escalation": ("升级", "加码", "压进", "深入", "更", "接着", "顺着"),
    "contrast": ("对照", "相反", "一边", "另一", "对比", "反差"),
    "consequence": ("因此", "结果", "代价", "余波", "所以", "导致", "落到"),
    "reversal": ("反转", "翻盘", "易手", "倒转", "反而"),
    "reveal": ("揭示", "揭开", "暴露", "发现", "亮出", "看穿"),
    "parallel": ("同时", "另一边", "平行", "与此同时"),
    "aftermath": ("之后", "余波", "收拾", "残余", "善后", "紧接"),
}

# C29：场景视角关系（split-POV/整体→局部；设计依据 docs/scene-relations-best-practices.md 第 5 章）
POV_LEVELS = ("macro", "micro", "medium")
POV_LEVEL_LABELS = {"macro": "宏观格局", "micro": "局部点位", "medium": "中景"}
POV_TYPES = ("whole_to_part", "same_pov", "other_side", "parallel")
POV_TYPE_LABELS = {
    "whole_to_part": "局部视角", "same_pov": "同一视角",
    "other_side": "对立侧视角", "parallel": "平行视角",
}
POV_TYPE_WORDS = {
    "whole_to_part": ("局部", "其中", "落到", "退进", "放大", "点位"),
    "same_pov": ("同一视角", "顺延", "跟着", "同行"),
    "other_side": ("对立", "对面", "另一侧", "换到"),
    "parallel": ("同时", "平行", "另一边"),
}
POV_DELTA_EMPTY = ("更紧张", "更细腻", "更有张力", "更多细节", "更深入",
                   "更有层次", "更真实", "更有质感")

# C31：转场关键词与声音桥（docs/scene-relations-best-practices.md 5.7/9/10 章）
C31_TOKENS = ("Cut to", "Camera cut to", "Shot Switch", "Camera switching")
C31_AUDIO = ("j_cut", "l_cut", "continuous", "none")

# 只用于「画面/正文是否真的对得上」的 2-gram 比对，过滤高频虚词，避免假阳性
_STOP_BIGRAMS = {
    "一个", "什么", "这个", "那个", "自己", "已经", "还是", "就是", "没有",
    "不是", "他们", "我们", "你们", "可以", "因为", "所以", "但是", "然后",
    "时候", "现在", "这样", "那样", "知道", "看着", "起来", "出来", "下来",
    "过来", "的话", "一样", "一下", "一声", "一点", "一半", "两人", "一人",
    "的是", "了的", "了一", "着两", "两个", "不能", "不会", "只能", "正在",
}
# 距离/权力必须写出「变化」，不能只写静态位置
_CHANGE_WORDS = ("→", "->", "⇒", "到", "至", "逼近", "退开", "拉近", "拉开",
                 "靠近", "远离", "及近", "及远", "压近", "后撤", "上前", "由近", "由远")

_CJK_RUN_RE = re.compile(r"[一-鿿]+")


def load_scene_qc() -> dict:
    """加载 config/scene-qc.json；缺失时用最小内置词表，保证校验器可运行。"""
    p = SKILL_DIR / "config/scene-qc.json"
    default = {
        "question_markers": ["？", "?", "是否", "能不能", "会不会", "要不要",
                             "谁", "为什么", "怎么", "哪", "能否"],
        "generic_conflict": ["推进剧情", "制造冲突", "展现人物", "推动故事",
                             "增加张力", "丰富情节", "体现主题", "交代背景"],
        "greeting_words": ["你好", "您好", "早上好", "晚上好", "中午好",
                           "吃了吗", "寒暄", "幸会", "欢迎光临", "辛苦了"],
        "power_words": ["高", "低", "上", "下", "内", "外", "压", "逼", "退",
                        "堵", "挡", "隔", "守", "夺", "让", "控", "掌", "仰", "俯"],
        "space_words": ["门", "口", "柜", "台", "桌", "墙", "摊", "秤", "通道",
                        "走廊", "入口", "出口", "门槛", "柜台", "门口", "桌边", "墙边"],
        "movement_words": ["跨", "退", "进", "逼", "挤", "靠", "转", "推", "拉",
                           "伸", "收", "挡", "拦", "绕", "走向", "回头", "低头",
                           "抬眼", "俯身", "侧身", "让开", "贴近", "拉开"],
        "visual_words": ["看", "盯", "扫", "瞥", "露", "藏", "握", "攥", "捏",
                         "按", "压", "推", "递", "接", "放", "拿", "抬", "停",
                         "僵", "抖", "颤", "滴", "溅", "响", "亮", "闪", "晃",
                         "翻", "拧", "扯", "拽", "塞", "抽", "挡在", "堵住"],
        "psych_words": ["心想", "心里", "意识到", "感到", "觉得", "明白", "暗想",
                        "回忆起", "内心", "暗自", "心中", "脑海里", "情绪", "情感"],
        "body_words": ["手", "指", "眼", "脸", "肩", "背", "膝", "脚", "腕", "喉", "胸口"],
        "irreversible_words": ["失去", "丢掉", "无法", "再也", "不可逆", "改变",
                               "暴露", "断裂", "错过", "毁掉", "代价", "崩塌", "永远",
                               "回不去", "改写"],
        "conflict_trace_words": ["压", "逼", "堵", "挡", "隔", "挤", "围", "拦",
                                 "退", "让", "占", "空", "满", "堆", "封", "挂",
                                 "贴", "伸", "抵", "顶", "背", "冲", "撞", "砸",
                                 "摔", "夺", "抢", "守", "卡", "夹", "悬", "停",
                                 "僵", "抖", "颤"],
        "camera_angle_synonyms": {},
        "camera_motion_synonyms": {},
        # C32：场景描述严禁出现人物描述标志词（确定性关键词扫描；
        # 已扫描 e01 存量口径过滤，如「穿」等宽词不纳入）
        "char_desc_markers": [
            "形象", "五官", "气质", "个性", "外表", "穿着", "配饰",
            "表情", "神态", "肤色", "笑容", "眉眼", "眼神", "嘴唇",
            "发型", "发髻", "头发", "辫子", "发饰", "短发", "长发",
            "面容", "身形", "身材", "指节", "夹克", "西装", "背心",
            "衬衫", "外套", "工装", "围裙", "围巾", "丝巾", "马甲",
            "贝雷帽", "领带", "手套", "帽子", "皮鞋", "纽扣",
        ],
        # C32：人物主体（群体/称谓），用于锚定「人物主体 + 动作」扫描
        "action_subjects": [
            "他", "她", "他们", "她们",
            "人群", "人流", "队伍", "路人", "摊主", "顾客", "顾客们",
            "围观者", "有人", "谁", "大爷", "大妈",
        ],
        # C32：人物动作动词（确定性关键词，仅当同一分句内有人物主体时才触发）
        "action_verbs": [
            "站", "坐", "蹲", "跪", "走", "跑", "冲", "退", "进", "挤",
            "侧身", "拎", "提", "扛", "推", "拉", "刮", "切", "剁",
            "喊", "叫", "骂", "笑", "哭", "递", "接", "捏", "攥", "端",
            "举", "抱", "扶", "指", "看", "盯", "望", "瞟", "瞥",
            "回头", "低头", "抬头", "转身", "伸手", "摆手", "招手",
            "点头", "摇头", "叹气", "抽烟", "喝茶", "数钱", "抹", "擦",
            "敲", "攥紧",
        ],
        # C32：角色名后紧跟以下地名指示词时（如「老周鱼摊」）视为地名而非人物痕迹
        "char_name_place_suffix": ["摊", "店", "铺", "馆", "屋", "档口", "市场"],
    }
    if not p.exists():
        return default
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return {**default, **data} if isinstance(data, dict) else default
    except Exception:  # noqa: BLE001 — 配置坏掉退回默认，不阻断
        return default


def _bigrams(text: str) -> set[str]:
    out: set[str] = set()
    for run in _CJK_RUN_RE.findall(text or ""):
        for i in range(len(run) - 1):
            bg = run[i:i + 2]
            if bg not in _STOP_BIGRAMS:
                out.add(bg)
    return out


def _overlap(a: str, b: str) -> int:
    """两个短语共享的有效 2-gram 数（用于画面/正文是否真的对得上）。"""
    return len(_bigrams(a) & _bigrams(b))


def _cast_variants(cid: str, chars: dict[str, dict]) -> set[str]:
    """角色 id 在文本里可能出现的写法：id / name / 括号前基名 / aliases。"""
    c = chars.get(cid) or {}
    out = {str(cid)}
    nm = str(c.get("name") or "")
    if nm:
        out.add(nm)
        out.add(re.split(r"[（(]", nm)[0].strip())
    for a in c.get("aliases") or []:
        out.add(str(a).strip())
    out.discard("")
    return out


def _cast_hits(text: str, cast: list[str], chars: dict[str, dict]) -> set[str]:
    """文本提到了本场哪些角色（按人物卡去重，姓名/id 只算一个）。"""
    hits: set[str] = set()
    t = text or ""
    for cid in cast:
        if any(v and v in t for v in _cast_variants(cid, chars)):
            hits.add(cid)
    return hits


def _prop_hit(text: str, props: list) -> str | None:
    """冲突载体/空间轴是否落到场景卡 props（id、名称、2-gram 任一命中）。"""
    t = text or ""
    for p in props:
        if not isinstance(p, dict):
            continue
        pid = str(p.get("id") or "")
        pname = str(p.get("name") or "")
        if pid and pid in t:
            return pname or pid
        if pname and (pname in t or t in pname or _overlap(pname, t) >= 2):
            return pname
    return None


def _has_change(text: str) -> bool:
    t = text or ""
    if any(w in t for w in _CHANGE_WORDS):
        return True
    # 「先……后……」也是变化叙事（先被压，后守住）
    return "先" in t and "后" in t


def _angles_in(text: str, qc: dict) -> set[str]:
    """文本里出现的镜头角度（标准枚举 + 同义词）。"""
    out: set[str] = set()
    for ang in ANGLES:
        if ang in (text or ""):
            out.add(ang)
            continue
        for syn in (qc.get("camera_angle_synonyms") or {}).get(ang) or []:
            if syn and syn in (text or ""):
                out.add(ang)
                break
    return out


def _camera_reason_ok(reason: str, shot: dict, qc: dict) -> bool:
    """camera_reason 必须提到该镜头实际使用的角度或运镜。"""
    if not reason:
        return False
    ang = str(shot.get("angle") or "")
    mot = str(shot.get("camera_motion") or "")
    if ang and (ang in reason or
                any(s and s in reason
                    for s in (qc.get("camera_angle_synonyms") or {}).get(ang) or [])):
        return True
    if mot and (mot in reason or
                any(s and s in reason
                    for s in (qc.get("camera_motion_synonyms") or {}).get(mot) or [])):
        return True
    return False


def _scene_parts(block: str) -> tuple[str, str, str, str]:
    """剧本场景块 → (【场景】标签行, 描述正文, 【调度】行内容, 【场接】行内容)。

    描述正文剔除【调度】【场接】两条导演注，避免导演注冒充场景描写。
    """
    m = re.search(r"^(【场景】[^\n]*)\n?(.*?)(?=^【节拍|^## |\Z)",
                  block, flags=re.S | re.M)
    if not m:
        return "", "", "", ""
    head, raw = m.group(1), m.group(2)
    staging = ""
    link = ""
    keep: list[str] = []
    for ln in raw.splitlines():
        s = ln.strip()
        if s.startswith("【调度】"):
            staging = s[len("【调度】"):].strip()
        elif s.startswith("【场接】"):
            link = s[len("【场接】"):].strip()
        else:
            keep.append(ln)
    return head, "\n".join(keep).strip(), staging, link


def _flag_fn(strict: bool, sink: list | None = None):
    """严格模式 BLOCKER；兼容模式先收集，结束时按规则聚合成少量 WARN。"""
    def flag(rule: str, msg: str, loc: str = "") -> None:
        if strict:
            blocker(rule, msg, loc)
        elif sink is not None:
            sink.append((rule, msg, loc))
        else:
            warn(rule, msg, loc)
    return flag


def _check_scene_card_design(c: dict, chars: dict[str, dict], qc: dict,
                             flag, loc: str) -> None:
    """C23：场景卡是否具备「可拍的冲突 + 空间调度 + 镜头修辞」。"""
    sid = str(c.get("scene_id") or "?")
    props = c.get("props") if isinstance(c.get("props"), list) else []
    cast = [str(x) for x in (c.get("cast") or [])]
    generic = qc.get("generic_conflict") or []

    # ---- 戏剧问题 ----
    q = str(c.get("scene_question") or "").strip()
    if not q:
        flag("C23-question", f"{sid} 缺 scene_question（本场戏剧问题，必须能回答）", loc)
    elif cjk_len(q) < 6:
        flag("C23-question", f"{sid} scene_question「{q}」过短（≥6 字，写清谁在争什么）", loc)
    elif not (("？" in q) or ("?" in q) or
              any(m in q for m in (qc.get("question_markers") or []) if m not in "？?")):
        flag("C23-question", f"{sid} scene_question「{q}」不是疑问句（要让观众等答案）", loc)
    elif any(w in q for w in generic):
        flag("C23-question", f"{sid} scene_question 是空话（命中「{next(w for w in generic if w in q)}」）", loc)

    # ---- 冲突合同 ----
    conf = c.get("conflict")
    if not isinstance(conf, dict):
        flag("C23-conflict", f"{sid} 缺 conflict（want/against/stakes/tactic/counter_tactic/escalation）", loc)
    else:
        need = ("want", "against", "stakes", "tactic", "counter_tactic", "escalation")
        short = [k for k in need if cjk_len(str(conf.get(k) or "").strip()) < 4]
        if short:
            flag("C23-conflict", f"{sid} conflict 缺项或过短: {short}（每项 ≥4 字，写具体动作/人/代价）", loc)
        want = str(conf.get("want") or "").strip()
        against = str(conf.get("against") or "").strip()
        tactic = str(conf.get("tactic") or "").strip()
        counter = str(conf.get("counter_tactic") or "").strip()
        if want and want == against:
            flag("C23-conflict", f"{sid} conflict.want 与 against 相同（没有对立面就不是冲突）", loc)
        if tactic and tactic == counter:
            flag("C23-conflict", f"{sid} tactic 与 counter_tactic 相同（只有施压没有反制）", loc)
        for k in need:
            v = str(conf.get(k) or "")
            hit = next((w for w in generic if w in v), None)
            if hit:
                flag("C23-conflict", f"{sid} conflict.{k} 命中空话「{hit}」（必须写成可拍的人/动作/代价）", loc)

    # ---- 权力翻转 ----
    pb = str(c.get("power_before") or "").strip()
    pa = str(c.get("power_after") or "").strip()
    if not pb or not pa:
        flag("C23-power", f"{sid} 缺 power_before/power_after（场首/场末谁占上风）", loc)
    elif pb == pa:
        flag("C23-power", f"{sid} 权力无翻转（power_before == power_after）", loc)
    else:
        if not _cast_hits(pb, cast, chars):
            flag("C23-power", f"{sid} power_before 未出现本场角色（写清谁占上风、凭什么）", loc)
        if not _cast_hits(pa, cast, chars):
            flag("C23-power", f"{sid} power_after 未出现本场角色（写清谁夺回/失去上风）", loc)

    # ---- 空间调度 ----
    st = c.get("staging")
    if not isinstance(st, dict):
        flag("C23-staging", f"{sid} 缺 staging（axis/start_positions/movement/distance_curve/power_geometry）", loc)
    else:
        axis = str(st.get("axis") or "").strip()
        if cjk_len(axis) < 2:
            flag("C23-staging", f"{sid} staging.axis 缺失（冲突以什么为界：柜台/门槛/桌面/通道）", loc)
        elif not _prop_hit(axis, props) and not any(
                w in axis for w in (qc.get("space_words") or [])):
            flag("C23-staging", f"{sid} staging.axis「{axis}」落不到道具或空间（必须可拍）", loc)
        pos = str(st.get("start_positions") or "").strip()
        if cjk_len(pos) < 8:
            flag("C23-staging", f"{sid} staging.start_positions 过短（写清谁内/外、高/低、远/近）", loc)
        elif len(_cast_hits(pos, cast, chars)) < 2:
            flag("C23-staging", f"{sid} staging.start_positions 未写满两个在场角色的空间关系", loc)
        mov = str(st.get("movement") or "").strip()
        if cjk_len(mov) < 4:
            flag("C23-staging", f"{sid} staging.movement 缺失（走位如何升级冲突）", loc)
        elif not any(w in mov for w in (qc.get("movement_words") or [])):
            flag("C23-staging", f"{sid} staging.movement「{mov}」没有可拍走位（靠近/后退/绕到/挡住）", loc)
        dist = str(st.get("distance_curve") or "").strip()
        if cjk_len(dist) < 4:
            flag("C23-staging", f"{sid} staging.distance_curve 缺失（距离必须变化）", loc)
        elif not _has_change(dist):
            flag("C23-staging", f"{sid} staging.distance_curve「{dist}」没有变化（写箭头/数字/逼近-退开）", loc)
        geo = str(st.get("power_geometry") or "").strip()
        if cjk_len(geo) < 6:
            flag("C23-staging", f"{sid} staging.power_geometry 过短（谁压谁、谁堵出口、谁被框住）", loc)
        else:
            if not _cast_hits(geo, cast, chars):
                flag("C23-staging", f"{sid} staging.power_geometry 未出现本场角色", loc)
            if not any(w in geo for w in (qc.get("power_words") or [])):
                flag("C23-staging", f"{sid} staging.power_geometry「{geo}」没有权力关系（高/低/压/堵/隔/守）", loc)

    # ---- 冲突载体 ----
    carrier = str(c.get("conflict_carrier") or "").strip()
    if not carrier:
        flag("C23-carrier", f"{sid} 缺 conflict_carrier（冲突必须有可见载体）", loc)
    else:
        hit = next((w for w in (qc.get("psych_words") or []) if w in carrier), None)
        if hit:
            flag("C23-carrier", f"{sid} conflict_carrier 命中心理词「{hit}」（必须是拍得到的东西）", loc)
        elif not (_prop_hit(carrier, props) or
                  any(w in carrier for w in (qc.get("space_words") or [])) or
                  any(w in carrier for w in (qc.get("body_words") or []))):
            flag("C23-carrier", f"{sid} conflict_carrier「{carrier}」落不到道具/空间/身体（镜头拍不到）", loc)

    # ---- 晚进早出 / 翻转画面 / 删戏测试 ----
    entry = str(c.get("entry_image") or "").strip()
    exit_ = str(c.get("exit_image") or "").strip()
    turning = str(c.get("turning_image") or "").strip()
    for name, val in (("entry_image", entry), ("exit_image", exit_), ("turning_image", turning)):
        if not val:
            flag("C23-entry-exit", f"{sid} 缺 {name}（首帧/尾帧/翻转帧的可见画面）", loc)
        elif cjk_len(val) < 6:
            flag("C23-entry-exit", f"{sid} {name}「{val}」过短（≥6 字，写摄影机看得见的画面）", loc)
        else:
            hit = next((w for w in (qc.get("psych_words") or []) if w in val), None)
            if hit:
                flag("C23-entry-exit", f"{sid} {name} 命中心理词「{hit}」（改成可拍动作/物件）", loc)
            if not any(w in val for w in (qc.get("visual_words") or [])):
                flag("C23-entry-exit", f"{sid} {name}「{val}」没有可见动作/物件（镜头无法落点）", loc)
    if entry:
        hit = next((w for w in (qc.get("greeting_words") or []) if w in entry), None)
        if hit:
            flag("C23-entry-exit", f"{sid} entry_image 是寒暄「{hit}」（晚进：从冲突已开始处进场）", loc)
    if entry and exit_ and entry == exit_:
        flag("C23-entry-exit", f"{sid} exit_image 与 entry_image 相同（场面没有变化）", loc)
    turn = str(c.get("turn") or "").strip()
    if turning and turn and _overlap(turning, turn) < 2:
        flag("C23-entry-exit", f"{sid} turning_image 与本场 turn 对不上（画面必须承载转折）", loc)

    fun = str(c.get("scene_function") or "").strip()
    if cjk_len(fun) < 8:
        flag("C23-function", f"{sid} 缺 scene_function（删掉这场会失去什么，≥8 字）", loc)
    elif not any(w in fun for w in (qc.get("irreversible_words") or [])):
        flag("C23-function", f"{sid} scene_function「{fun}」没有写不可逆变化（失去/暴露/无法回头/代价）", loc)

    # ---- 镜头修辞 ----
    cp = c.get("camera_plan")
    if not isinstance(cp, dict):
        flag("C23-camera-plan", f"{sid} 缺 camera_plan（strategy/progression/power_shot/angle_logic）", loc)
        return
    strategy = str(cp.get("strategy") or "").strip()
    if cjk_len(strategy) < 6:
        flag("C23-camera-plan", f"{sid} camera_plan.strategy 过短（本场镜头总策略 ≥6 字）", loc)
    elif any(w in strategy for w in generic):
        flag("C23-camera-plan", f"{sid} camera_plan.strategy 是空话（写景别推进/权力变化策略）", loc)
    prog = cp.get("progression")
    if not isinstance(prog, list) or len(prog) < 3:
        flag("C23-camera-plan", f"{sid} camera_plan.progression 需 ≥3 档景别", loc)
    else:
        bad = [x for x in prog if str(x) not in SHOT_SIZES]
        if bad:
            flag("C23-camera-plan", f"{sid} camera_plan.progression 含非枚举景别 {bad}", loc)
        elif SHOT_SIZES.index(str(prog[0])) >= SHOT_SIZES.index(str(prog[-1])):
            flag("C23-camera-plan", f"{sid} camera_plan.progression 未由宽到紧推进（{prog}）", loc)
    ps = cp.get("power_shot")
    if not isinstance(ps, dict):
        flag("C23-camera-plan", f"{sid} camera_plan.power_shot 缺失（关键权力镜头）", loc)
    else:
        try:
            beat_no = int(ps.get("beat") or 0)
        except (TypeError, ValueError):
            beat_no = 0
        if beat_no < 1:
            flag("C23-camera-plan", f"{sid} power_shot.beat 缺失（落在第几个节拍，1 起）", loc)
        if str(ps.get("shot_size") or "") not in SHOT_SIZES:
            flag("C23-camera-plan", f"{sid} power_shot.shot_size「{ps.get('shot_size')}」不在枚举", loc)
        ang = str(ps.get("angle") or "")
        if ang not in ANGLES:
            flag("C23-camera-plan", f"{sid} power_shot.angle「{ang}」不在枚举 {'/'.join(ANGLES)}", loc)
        elif ang == "平视":
            flag("C23-camera-plan", f"{sid} power_shot.angle 不能是平视（权力镜头必须表达高低/压迫/失衡）", loc)
        subj = str(ps.get("subject") or "").strip()
        if not subj:
            flag("C23-camera-plan", f"{sid} power_shot.subject 缺失（权力镜头主体）", loc)
        else:
            resolved = subj if subj in cast else match_char(subj, chars)
            if resolved not in cast:
                flag("C23-camera-plan", f"{sid} power_shot.subject「{subj}」不在本场 cast", loc)
        why = str(ps.get("why") or "").strip()
        if cjk_len(why) < 8:
            flag("C23-camera-plan", f"{sid} power_shot.why 过短（这个角度让观众站在谁的位置看谁被压/被抬）", loc)
        else:
            if ang in ANGLES and ang not in _angles_in(why, qc):
                flag("C23-camera-plan", f"{sid} power_shot.why 没有提到所选角度「{ang}」", loc)
            if not any(w in why for w in (qc.get("power_words") or [])):
                flag("C23-camera-plan", f"{sid} power_shot.why 没有写权力关系（压/抬/逼/退/守）", loc)
    logic = str(cp.get("angle_logic") or "").strip()
    if cjk_len(logic) < 8:
        flag("C23-camera-plan", f"{sid} camera_plan.angle_logic 过短（角度如何随权力易手变化）", loc)
    elif len(_angles_in(logic, qc)) < 2:
        flag("C23-camera-plan", f"{sid} angle_logic 未写出角度变化（至少两种角度，如俯拍→仰拍）", loc)


def _check_beats_scene_design(sy: dict, card: dict, chars: dict[str, dict],
                              extras: list[dict], qc: dict, flag,
                              loc: str, is_last_scene: bool) -> None:
    """C24：分镜表是否把冲突轴、转折镜头与镜头动机落到逐镜。"""
    sid = str(sy.get("scene_id") or "?")
    cast = [str(x) for x in (card.get("cast") or [])]
    known = speaker_set(chars, extras) | set(chars)

    # ---- 冲突轴 ----
    axis = str(sy.get("conflict_axis") or "").strip()
    if not axis:
        flag("C24-conflict-axis", f"{sid} 缺 conflict_axis（谁 vs 谁，争夺什么）", loc)
    elif cjk_len(axis) < 6:
        flag("C24-conflict-axis", f"{sid} conflict_axis「{axis}」过短", loc)
    else:
        sides = [x.strip() for x in re.split(r"\s*(?:vs\.?|VS|对|↔|×|Ｘ)\s*", axis)]
        sides = [x for x in sides if x]
        if len(sides) < 2 or any(cjk_len(x) < 2 for x in sides):
            flag("C24-conflict-axis", f"{sid} conflict_axis「{axis}」没有两个明确对立面", loc)
        else:
            r0 = sides[0] if sides[0] in cast else match_char(sides[0], chars)
            r1 = sides[1] if sides[1] in cast else match_char(sides[1], chars)
            if r0 and r0 in cast and r0 == r1:
                flag("C24-conflict-axis", f"{sid} conflict_axis 两侧是同一个角色（没有对立）", loc)

    beats = sy.get("beats") if isinstance(sy.get("beats"), list) else []
    shot_index: dict[str, tuple[int, dict]] = {}
    moves: list[str] = []
    for bi, b in enumerate(beats, 1):
        if not isinstance(b, dict):
            continue
        mv = str(b.get("conflict_move") or "")
        moves.append(mv)
        if mv not in CONFLICT_MOVES:
            flag("C24-beat-move",
                 f"{b.get('beat_id')} conflict_move「{mv}」不在 {'/'.join(CONFLICT_MOVES)}", loc)
        for sh in b.get("shots") or []:
            if isinstance(sh, dict) and sh.get("shot_id"):
                shot_index[str(sh["shot_id"])] = (bi, sh)
    present = set(moves)
    if len(beats) >= 3:
        lack = [m for m in ("pressure", "counter", "turn") if m not in present]
        if lack:
            flag("C24-beat-move", f"{sid} 节拍缺少冲突动作 {lack}（施压→反制→转折必须都出现）", loc)
    elif beats:
        if "turn" not in present or not ({"pressure", "counter"} & present):
            flag("C24-beat-move", f"{sid} 节拍至少要有 turn + 一次 pressure/counter", loc)

    # ---- 转折镜头：存在 + 落在 power_shot 节拍 + 与卡片一致 ----
    cp = card.get("camera_plan") if isinstance(card.get("camera_plan"), dict) else {}
    ps = cp.get("power_shot") if isinstance(cp.get("power_shot"), dict) else {}
    turning_id = str(sy.get("turning_shot_id") or "").strip()
    if not turning_id:
        flag("C24-turning-shot", f"{sid} 缺 turning_shot_id（权力翻转落在哪个镜头）", loc)
    elif turning_id not in shot_index:
        flag("C24-turning-shot", f"{sid} turning_shot_id「{turning_id}」不在本场 shots 中", loc)
    else:
        bi, sh = shot_index[turning_id]
        try:
            want_beat = int(ps.get("beat") or 0)
        except (TypeError, ValueError):
            want_beat = 0
        if want_beat and bi != want_beat:
            flag("C24-turning-shot",
                 f"{sid} turning_shot「{turning_id}」在第 {bi} 拍，但 power_shot.beat={want_beat}", loc)
        for fld, card_fld in (("shot_size", "shot_size"), ("angle", "angle")):
            cv = str(ps.get(card_fld) or "")
            sv = str(sh.get(fld) or "")
            if cv and sv and cv != sv:
                flag("C24-turning-shot",
                     f"{sid} 转折镜头 {fld}「{sv}」≠ 卡片 power_shot「{cv}」", loc)
        subj = str(ps.get("subject") or "")
        focus = str(sh.get("focus_char") or "")
        if subj and focus:
            r_subj = subj if subj in chars else match_char(subj, chars)
            r_focus = focus if focus in chars else match_char(focus, chars)
            if r_subj and r_focus and r_subj != r_focus:
                flag("C24-turning-shot",
                     f"{sid} 转折镜头 focus_char「{focus}」≠ power_shot.subject「{subj}」", loc)

    # ---- 镜头级：功能 / 权力持有人 / 调度 / 镜头理由 ----
    scene_shots = [sh for b in beats if isinstance(b, dict)
                   for sh in (b.get("shots") or []) if isinstance(sh, dict)]
    for sh in scene_shots:
        shot_id = str(sh.get("shot_id") or "?")
        df = str(sh.get("dramatic_function") or "")
        if df not in DRAMATIC_FUNCTIONS:
            flag("C24-shot-function",
                 f"{shot_id} dramatic_function「{df}」缺失或不在 "
                 f"{'/'.join(DRAMATIC_FUNCTIONS)}", loc)
        ph = str(sh.get("power_holder") or "").strip()
        if not ph:
            flag("C24-shot-power", f"{shot_id} 缺 power_holder（本镜头谁占上风）", loc)
        elif ph not in POWER_SPECIAL:
            resolved = ph if ph in known else match_char(ph, chars)
            if not resolved:
                flag("C24-shot-power", f"{shot_id} power_holder「{ph}」不是人物 id/登记名"
                                      f"（群像/环境写 ensemble/environment）", loc)
        blocking = str(sh.get("blocking") or "").strip()
        if cjk_len(blocking) < 6:
            flag("C24-shot-blocking", f"{shot_id} blocking 缺失或过短（站位/距离/遮挡/朝向）", loc)
        else:
            hit = next((w for w in (qc.get("psych_words") or []) if w in blocking), None)
            if hit:
                flag("C24-shot-blocking", f"{shot_id} blocking 命中心理词「{hit}」（只写可拍站位）", loc)
            if not (_cast_hits(blocking, cast, chars) or
                    any(n and n in blocking for n in known)):
                flag("C24-shot-blocking", f"{shot_id} blocking 未出现本镜头人物", loc)
            if not (any(w in blocking for w in (qc.get("space_words") or [])) or
                    any(w in blocking for w in (qc.get("power_words") or []))):
                flag("C24-shot-blocking", f"{shot_id} blocking「{blocking}」没有空间关系（内/外/前/后/挡/隔）", loc)
        reason = str(sh.get("camera_reason") or "").strip()
        if cjk_len(reason) < 6:
            flag("C24-shot-reason", f"{shot_id} camera_reason 缺失或过短（为什么用这个景别/角度/运镜）", loc)
        elif not _camera_reason_ok(reason, sh, qc):
            flag("C24-shot-reason",
                 f"{shot_id} camera_reason 没有提到该镜头实际使用的角度「{sh.get('angle')}」"
                 f"或运镜「{sh.get('camera_motion')}」", loc)
        elif any(w in reason for w in (qc.get("generic_conflict") or [])):
            flag("C24-shot-reason", f"{shot_id} camera_reason 是空话（写这个角度让谁被压/被抬）", loc)

    # ---- 覆盖度：拒绝全平视/全固定/单一景别 ----
    sizes = {str(sh.get("shot_size")) for sh in scene_shots if sh.get("shot_size")}
    if scene_shots and len(sizes) < 2:
        flag("C24-coverage", f"{sid} 全场景别单一（{sizes or '无'}），至少 2 种景别", loc)
    if len(scene_shots) >= 3:
        if not any(str(sh.get("angle") or "") not in ("", "平视") for sh in scene_shots):
            flag("C24-coverage", f"{sid} ≥3 镜却全是平视（至少 1 个俯拍/仰拍/过肩/主观）", loc)
    if len(scene_shots) >= 4:
        if not any(str(sh.get("camera_motion") or "") not in ("", "固定") for sh in scene_shots):
            flag("C24-coverage", f"{sid} ≥4 镜却全是固定机位（至少 1 个推/拉/摇/移/跟/环绕/手持）", loc)

    # ---- 转折可见：不能靠角色解释完成翻转 ----
    if turning_id in shot_index:
        _, tsh = shot_index[turning_id]
        dlg_len = sum(cjk_len(str(d.get("text") or ""))
                      for d in (tsh.get("dialogue") or []) if isinstance(d, dict))
        if dlg_len > 12 and not tsh.get("prop_delta"):
            flag("C24-turn-visual",
                 f"{sid} 转折镜头 {turning_id} 台词 {dlg_len} 字 >12 且无道具流转"
                 f"（翻转必须可见，不能靠角色解释）", loc)

    # ---- 首尾任务 ----
    if scene_shots:
        df_first = str(scene_shots[0].get("dramatic_function") or "")
        df_last = str(scene_shots[-1].get("dramatic_function") or "")
        if df_first and df_first not in ("establish", "hook", "pressure"):
            flag("C24-entry-exit",
                 f"{sid} 首镜 dramatic_function「{df_first}」应为 establish/hook/pressure（晚进）", loc)
        if df_last and df_last not in ("turn", "reaction", "aftermath", "cliffhanger"):
            flag("C24-entry-exit",
                 f"{sid} 末镜 dramatic_function「{df_last}」应为 turn/reaction/aftermath/cliffhanger（早出）", loc)
        if is_last_scene and df_last and df_last not in ("turn", "cliffhanger"):
            flag("C24-entry-exit",
                 f"{sid} 全集末镜 dramatic_function「{df_last}」必须是 turn/cliffhanger", loc)


def _layer_hits(text: str, words: list[str]) -> set[str]:
    return {w for w in words if w and w in (text or "")}


def _c32_char_names(chars: dict[str, dict] | None) -> list[str]:
    """C32：收集人物卡 name / 括号前基名 / aliases（动态读取，长名优先，1 字名忽略）。"""
    names: set[str] = set()
    for c in (chars or {}).values():
        nm = str(c.get("name") or "").strip()
        if nm:
            names.add(nm)
            base = re.split(r"[（(]", nm)[0].strip()
            if base:
                names.add(base)
        for a in c.get("aliases") or []:
            a = str(a).strip()
            if a:
                names.add(a)
    return sorted((n for n in names if len(n) >= 2), key=len, reverse=True)


def _c32_desc_hits(text: str, qc: dict) -> set[str]:
    """C32-desc：人物形象/穿着/表情/神态等描述标志词（确定性关键词扫描）。"""
    return _layer_hits(text, qc.get("char_desc_markers") or [])


def _c32_name_hits(text: str, qc: dict, names: list[str]) -> set[str]:
    """C32-name：人物名/别名；名字后紧跟地名指示词（如「老周鱼摊」）视为地名，豁免。"""
    t = text or ""
    suffixes = [s for s in (qc.get("char_name_place_suffix") or []) if s]
    suf_re = (re.compile(r"[^，,。！？；;：:、｜|\n]{0,2}("
                         + "|".join(re.escape(s) for s in suffixes) + r")")
              if suffixes else None)
    hits: set[str] = set()
    for nm in names:
        if not nm or nm not in t:
            continue
        for m in re.finditer(re.escape(nm), t):
            if suf_re and suf_re.match(t[m.end():]):
                continue  # 地名豁免：「老周鱼摊」「老周档口」等
            hits.add(nm)
            break
    return hits


def _c32_action_hits(text: str, qc: dict) -> set[str]:
    """C32-action：同一分句内「人物主体 + 动作动词」（如「人群拎着…」「人流只能侧身挤过」）。"""
    t = text or ""
    subjects = [s for s in (qc.get("action_subjects") or []) if s]
    verbs = [v for v in (qc.get("action_verbs") or []) if v]
    if not subjects or not verbs:
        return set()
    hits: set[str] = set()
    for seg in re.split(r"[，,。！？；;：:、｜|\n]", t):
        if not seg:
            continue
        for subj in subjects:
            pos = seg.find(subj)
            if pos < 0:
                continue
            rest = seg[pos + len(subj):]
            for v in verbs:
                if v and v in rest:
                    hits.add(f"{subj}{v}")
                    break
    return hits


def _c32_scan(text: str, qc: dict, chars: dict[str, dict] | None = None) -> dict[str, set[str]]:
    """C32 三层扫描：desc（描述标志词）/ name（人物名，地名豁免）/ action（主体+动作）。"""
    t = text or ""
    return {
        "desc": _c32_desc_hits(t, qc),
        "name": _c32_name_hits(t, qc, _c32_char_names(chars)),
        "action": _c32_action_hits(t, qc),
    }


def _c32_detail(scan: dict[str, set[str]]) -> str:
    """C32 命中分类文案：形象穿着表情 / 人物名 / 人物主体+动作。"""
    labels = (("desc", "形象/穿着/表情标志词"),
              ("name", "人物名"),
              ("action", "人物主体+动作"))
    return "；".join(f"{lab}「{'、'.join(sorted(scan[k]))}」"
                     for k, lab in labels if scan.get(k))


def _color_hits(text: str, qc: dict) -> set[str]:
    """颜色词去重：命中「塑料红」后不再单算「红」。"""
    hits = _layer_hits(text, qc.get("color_words") or [])
    return {w for w in hits if not any(w != o and w in o for o in hits)}


def _side_hits(text: str, side: str, min_overlap: int = 1) -> bool:
    """文本是否落到了某一侧阵地（直接包含或共享有效 2-gram）。"""
    t, s = (text or "").strip(), (side or "").strip()
    if not t or not s:
        return False
    return s in t or t in s or _overlap(s, t) >= min_overlap


def _check_conflict_geography(c: dict, chars: dict[str, dict], qc: dict,
                              flag, loc: str, script_body: str = "") -> None:
    """C26：冲突地理（我方/对立面/分界/纵深/色撞）与多角度覆盖。

    设计依据：docs/scene-dramaturgy-camera.md 第 4.4 节。
    核心不是“环境好看”，而是让观众在同一个空间里同时看见冲突的两侧。
    """
    sid = str(c.get("scene_id") or "?")
    props = c.get("props") if isinstance(c.get("props"), list) else []
    g = c.get("conflict_geography")
    if not isinstance(g, dict):
        flag("C26-geography", f"{sid} 缺 conflict_geography（own_side/other_side/divider/depth/color_split）", loc)
        return

    own = str(g.get("own_side") or "").strip()
    other = str(g.get("other_side") or "").strip()
    divider = str(g.get("divider") or "").strip()
    depth = str(g.get("depth") or "").strip()
    color_split = str(g.get("color_split") or "").strip()

    short = [k for k in C26_GEO_FIELDS
             if cjk_len(str(g.get(k) or "").strip()) < 4]
    if short:
        flag("C26-geography", f"{sid} conflict_geography 缺项或过短: {short}（每项 ≥4 字，写清两侧与空间关系）", loc)

    if own and other:
        if own == other:
            flag("C26-sides", f"{sid} own_side 与 other_side 相同（没有对立面）", loc)
        elif _overlap(own, other) >= 6:
            flag("C26-sides", f"{sid} own_side 与 other_side 几乎是同一侧（必须写出可区分的两个阵地）", loc)
    for name, val in (("own_side", own), ("other_side", other)):
        hit = next((w for w in (qc.get("psych_words") or []) if w in val), None)
        if hit:
            flag("C26-sides", f"{sid} conflict_geography.{name} 命中心理词「{hit}」（写摄影机看得见的阵地）", loc)

    # ---- 分界物：冲突跨越的那条线 ----
    if divider:
        if not (_prop_hit(divider, props) or
                any(w in divider for w in (qc.get("divider_words") or []))):
            flag("C26-divider", f"{sid} divider「{divider}」落不到空间/道具（门/门槛/通道/柜台/秤盘）", loc)

    # ---- 纵深：必须同时有前景与背景 ----
    if depth:
        layers = _layer_hits(depth, qc.get("depth_words") or [])
        fg = _layer_hits(depth, qc.get("foreground_words") or [])
        bg = _layer_hits(depth, qc.get("background_words") or [])
        if len(layers) < 2 or not fg or not bg:
            flag("C26-depth", f"{sid} depth「{depth}」没有写出前景→背景的纵深层次"
                              f"（至少同时出现前景/近处 与 背景/远处）", loc)

    # ---- 色彩对撞：两侧色板必须在同一画面里可分 ----
    if color_split:
        colors = _color_hits(color_split, qc)
        contrast = next((w for w in (qc.get("color_contrast_words") or [])
                         if w in color_split), None)
        if len(colors) < 2:
            flag("C26-color-split", f"{sid} color_split 需写出两种颜色（如：暖黄 vs 塑料红），当前 {sorted(colors)}", loc)
        if not contrast:
            flag("C26-color-split", f"{sid} color_split「{color_split}」没有写出对撞关系"
                                   f"（vs/对撞/对比/压/切/割裂）", loc)

    # ---- 卡片描述与剧本正文必须同时落下两侧 ----
    desc = str(c.get("scene_description") or "")
    for name, val in (("own_side", own), ("other_side", other)):
        if not val:
            continue
        if desc and not _side_hits(desc, val):
            flag("C26-geography-on-page",
                 f"{sid} scene_description 没有落下 {name}「{val[:18]}…」（场景描述必须写到两侧阵地）", loc)
        if script_body and not _side_hits(script_body, val):
            flag("C26-both-on-page",
                 f"{sid} 剧本场景描述没有落下 {name}「{val[:18]}…」"
                 f"（正文必须让观众看见对立面，而不是只写在卡片里）", loc)
    if divider and desc:
        if not _side_hits(desc, divider) and not _side_hits(script_body, divider):
            flag("C26-divider-on-page", f"{sid} 分界物「{divider}」没有在场景描述/剧本正文里落地", loc)
    if desc:
        d_layers = _layer_hits(desc, qc.get("depth_words") or [])
        if len(d_layers) < 2:
            flag("C26-depth-on-page", f"{sid} scene_description 没有写出纵深（前景/中景/背景至少两层）", loc)

    # ---- 多角度覆盖：同一场景至少三个机位，且至少一个同框 ----
    angles = c.get("coverage_angles")
    if not isinstance(angles, list) or len(angles) < 3:
        n = len(angles) if isinstance(angles, list) else 0
        flag("C26-coverage", f"{sid} coverage_angles 需 ≥3 个剧情视角（当前 {n} 个；至少 1 个同框）", loc)
        return

    seen_ids: set[str] = set()
    sizes: set[str] = set()
    wide = close = both_ok = 0
    for i, a in enumerate(angles, 1):
        if not isinstance(a, dict):
            flag("C26-coverage", f"{sid} coverage_angles 第 {i} 项不是字典", loc)
            continue
        aid = str(a.get("id") or f"#{i}")
        if not a.get("id"):
            flag("C26-coverage", f"{sid} coverage_angles 第 {i} 项缺 id（下游按 id 引用定格空镜）", loc)
        elif aid in seen_ids:
            flag("C26-coverage", f"{sid} coverage_angles id「{aid}」重复", loc)
        seen_ids.add(aid)

        missing = [k for k in C26_ANGLE_FIELDS if k not in a]
        if missing:
            flag("C26-coverage", f"{sid} 视角 {aid} 缺字段 {missing}（viewpoint/shot_size/foreground/background/shows_both/task）", loc)
            continue

        vp = str(a.get("viewpoint") or "").strip()
        fg = str(a.get("foreground") or "").strip()
        bg = str(a.get("background") or "").strip()
        task = str(a.get("task") or "").strip()
        sz = str(a.get("shot_size") or "")
        sb = a.get("shows_both")

        if cjk_len(vp) < 4 or not any(w in vp for w in (qc.get("viewpoint_words") or [])):
            flag("C26-coverage", f"{sid} 视角 {aid} viewpoint「{vp}」没有写清机位位置与朝向", loc)
        if sz not in SHOT_SIZES:
            flag("C26-coverage", f"{sid} 视角 {aid} shot_size「{sz}」不在枚举", loc)
        else:
            sizes.add(sz)
            if sz in ("大远景", "远景", "全景", "中景"):
                wide += 1
            if sz in ("中近景", "近景", "特写", "大特写"):
                close += 1
        if cjk_len(fg) < 3 or cjk_len(bg) < 3:
            flag("C26-coverage", f"{sid} 视角 {aid} 前景/背景过短（必须写清画面里同时有什么）", loc)
        if cjk_len(task) < 6:
            flag("C26-coverage", f"{sid} 视角 {aid} task 过短（这个机位让观众看到什么冲突关系）", loc)
        else:
            hit = next((w for w in (qc.get("psych_words") or []) if w in task), None)
            if hit:
                flag("C26-coverage", f"{sid} 视角 {aid} task 命中心理词「{hit}」（只写可拍画面）", loc)
            elif not any(w in task for w in (qc.get("conflict_trace_words") or []) +
                         (qc.get("power_words") or []) + (qc.get("space_words") or [])):
                flag("C26-coverage", f"{sid} 视角 {aid} task「{task}」没有写冲突/空间关系", loc)

        if not isinstance(sb, bool):
            flag("C26-coverage", f"{sid} 视角 {aid} shows_both 必须是 true/false", loc)
        elif sb:
            both_ok += 1
            if own and other:
                ok = ((_side_hits(fg, own) and _side_hits(bg, other)) or
                      (_side_hits(fg, other) and _side_hits(bg, own)))
                if not ok:
                    flag("C26-coverage",
                         f"{sid} 同框视角 {aid} 的前景/背景没有同时落下 own_side 与 other_side"
                         f"（同框不是把两边都提一句，而是前景一侧、背景另一侧）", loc)

    if both_ok == 0:
        flag("C26-coverage", f"{sid} 没有一个 shows_both: true 的同框视角"
                             f"（必须有一个机位让大超市/老市场这类对立面同框）", loc)
    if wide == 0 or close == 0:
        flag("C26-coverage", f"{sid} 景别覆盖不足（需同时有全景/中景交代地理，近景/特写落冲突载体）", loc)


def _check_script_scene_design(block: str, card: dict, chars: dict[str, dict],
                               qc: dict, flag, loc: str, is_last: bool) -> None:
    """C25：剧本场景描述与【调度】行是否承载卡片里的冲突设计。"""
    sid = str(card.get("scene_id") or "?")
    props = card.get("props") if isinstance(card.get("props"), list) else []
    cast = [str(x) for x in (card.get("cast") or [])]
    head, body, staging, _link = _scene_parts(block)
    if not head:
        return   # 缺【场景】由 C10 报，避免重复

    # ---- 场景描述：冲突载体 + 冲突痕迹 + 字数 ----
    if cjk_len(body) < 50:
        flag("C25-scene-carrier", f"{sid} 场景描述仅 {cjk_len(body)} 字（≥50 字，写空间轴/冲突载体/人流）", loc)
    hit = next((w for w in (qc.get("conflict_trace_words") or []) if w in body), None)
    if not hit:
        flag("C25-scene-carrier",
             f"{sid} 场景描述没有冲突痕迹（压/逼/堵/挡/挤/围/退/让/占/空/满/堆/封/挂/贴/守/卡/夹/悬/停/僵）", loc)
    carrier = str(card.get("conflict_carrier") or "").strip()
    if carrier and not (_prop_hit(carrier, props) or _overlap(carrier, body) >= 1):
        flag("C25-scene-carrier", f"{sid} 场景描述没有落下 conflict_carrier「{carrier}」", loc)

    # ---- 【调度】行 ----
    if not staging:
        flag("C25-staging-line", f"{sid} 缺【调度】行（站位｜距离｜权力｜支点｜走位）", loc)
        return
    vals = {tag: _tag_value(staging, tag) for tag in STAGING_TAGS}
    short = [t for t in STAGING_TAGS if not vals[t] or (cjk_len(vals[t]) < 2)]
    if short:
        flag("C25-staging-line", f"{sid} 【调度】缺标签或内容过短: {short}", loc)
    if not _prop_hit(staging, props):
        flag("C25-staging-line", f"{sid} 【调度】没有出现本场道具（支点必须可拍）", loc)
    if len(_cast_hits(staging, cast, chars)) < 2:
        flag("C25-staging-line", f"{sid} 【调度】没有写满两个在场角色", loc)
    if vals["距离"] and not _has_change(vals["距离"]):
        flag("C25-staging-line", f"{sid} 【调度】距离「{vals['距离']}」没有变化", loc)
    if vals["权力"]:
        if not _has_change(vals["权力"]):
            flag("C25-staging-line", f"{sid} 【调度】权力「{vals['权力']}」没有场首→场末变化", loc)
        if not _cast_hits(vals["权力"], cast, chars):
            flag("C25-staging-line", f"{sid} 【调度】权力未出现本场角色", loc)
    if vals["支点"]:
        if not _prop_hit(vals["支点"], props) and not (
                carrier and (carrier in vals["支点"] or vals["支点"] in carrier or
                             _overlap(carrier, vals["支点"]) >= 1)):
            flag("C25-staging-line", f"{sid} 【调度】支点「{vals['支点']}」与 conflict_carrier 对不上", loc)
    if vals["走位"] and not any(w in vals["走位"] for w in (qc.get("movement_words") or [])):
        flag("C25-staging-line", f"{sid} 【调度】走位「{vals['走位']}」没有可拍移动", loc)
    hit = next((w for w in (qc.get("psych_words") or []) if w in staging), None)
    if hit:
        flag("C25-staging-line", f"{sid} 【调度】含心理词「{hit}」（调度只写看得见的站位/距离/走位）", loc)

    # ---- 翻转画面必须在正文落地（比对整场正文，不只静态描述）----
    turning = str(card.get("turning_image") or "").strip()
    if turning and _overlap(turning, block) < 2:
        flag("C25-turn-on-page", f"{sid} turning_image「{turning}」没有在剧本正文落地（2-gram 重叠 <2）", loc)
    exit_ = str(card.get("exit_image") or "").strip()
    if is_last and turning:
        if exit_ and _overlap(exit_, block) >= 2:
            return
        if _overlap(turning, block) < 2:
            flag("C25-exit-on-page", f"{sid} 全集末场没有落在 exit_image/turning_image 上", loc)


def _scene_dna(card: dict) -> str:
    """场景可比对文本：冲突问题 / 两侧阵地 / 首尾帧 / 描述，用于判断衔接注是否写到两场。"""
    g = card.get("conflict_geography") if isinstance(card.get("conflict_geography"), dict) else {}
    conf = card.get("conflict") if isinstance(card.get("conflict"), dict) else {}
    parts = [
        card.get("scene_question"), conf.get("want"), conf.get("against"),
        g.get("own_side"), g.get("other_side"),
        card.get("entry_image"), card.get("exit_image"),
        card.get("scene_description"),
    ]
    return " ".join(str(p) for p in parts if str(p or "").strip())


def _card_prop_text(card: dict) -> str:
    """场景卡道具的 id/名称/状态拼成可比对文本（承接物校验用）。"""
    props = card.get("props") if isinstance(card.get("props"), list) else []
    return " ".join(
        f"{p.get('id', '')} {p.get('name', '')} {p.get('state', '')}"
        for p in props if isinstance(p, dict)
    )


def _check_scene_link(cards: list, beats_scenes: list, script_scenes: list,
                      chars: dict[str, dict], qc: dict, flag,
                      loc_cards: str, loc_beats: str, loc_script: str) -> None:
    """C27：场景衔接（上一场如何落到本场）在卡片/分镜/剧本三层同时成立。

    核心不是“写一句转场”，而是让观众看见：
    上一场的冲突格局 → 本场落在哪一侧 → 用什么承接 → 权力如何换手。
    """
    has_script = bool(script_scenes)
    # C29：本集是否启用视角关系 schema（任一场声明 pov_level 即视为启用）
    pov_adopted = any(isinstance(c, dict) and str(c.get("pov_level") or "").strip() for c in cards)
    # C31：本集是否启用转场关键词/声音桥 schema（任一场 scene_link 声明即启用）
    c31_adopted = any(
        isinstance(c, dict) and isinstance(c.get("scene_link"), dict)
        and (str((c.get("scene_link") or {}).get("transition_token") or "").strip()
             or str((c.get("scene_link") or {}).get("audio_bridge") or "").strip())
        for c in cards)
    for i, c in enumerate(cards):
        if not isinstance(c, dict):
            continue
        sid = str(c.get("scene_id") or f"#{i + 1}")
        prev = cards[i - 1] if i > 0 and isinstance(cards[i - 1], dict) else None
        block = script_scenes[i][1] if i < len(script_scenes) else ""
        _, _, _, link_line = _scene_parts(block)

        # ---- C29：每场视角声明（含第一场） ----
        if pov_adopted:
            if not str(c.get("pov") or "").strip():
                flag("C29-pov", f"{sid} 缺 pov（视角人物 id，无人物视角写 camera）", loc_cards)
            pl = str(c.get("pov_level") or "").strip()
            if pl not in POV_LEVELS:
                flag("C29-pov", f"{sid} pov_level「{pl}」不在 {'/'.join(POV_LEVELS)}", loc_cards)
            pn = str(c.get("pov_note") or "").strip()
            if cjk_len(pn) < 8:
                flag("C29-pov", f"{sid} pov_note 过短（≥8 字：谁在看、看哪一侧、看什么层级）", loc_cards)
            if has_script:
                vm = re.search(r"(?m)^【视角】[：:]?\s*(.*)$",
                               script_scenes[i][1] if i < len(script_scenes) else "")
                if not vm:
                    flag("C29-script-line",
                         f"{sid} 剧本缺【视角】行（视角人物｜层级｜本场多看到什么）", loc_script)
                else:
                    seg = vm.group(1).strip()
                    if cjk_len(seg) < 8:
                        flag("C29-script-line", f"{sid} 【视角】行过短（≥8 字）", loc_script)
                    elif pn and _overlap(seg, pn) < 1:
                        flag("C29-script-line", f"{sid} 【视角】行与 pov_note 对不上（2-gram 重叠 <1）", loc_script)
                    elif pl in POV_LEVEL_LABELS and POV_LEVEL_LABELS[pl] not in seg:
                        flag("C29-script-line",
                             f"{sid} 【视角】行没有写层级「{POV_LEVEL_LABELS[pl]}」", loc_script)

        # ---- 第一场：没有上一场，不写 scene_link；【场接】只写开篇关系 ----
        if prev is None:
            if c.get("scene_link"):
                flag("C27-link", f"{sid} 是第一场，不应有 scene_link（开篇关系写【场接】开篇）", loc_cards)
            if has_script and link_line:
                if "开篇" not in link_line:
                    flag("C27-link-line", f"{sid} 第一场【场接】必须以「开篇：」起头", loc_script)
                elif cjk_len(link_line) < 8:
                    flag("C27-link-line", f"{sid} 开篇【场接】过短（≥8 字，写清本集宏观格局）", loc_script)
                elif i + 1 < len(cards):
                    nxt = cards[i + 1] if isinstance(cards[i + 1], dict) else {}
                    nxt_loc = str(nxt.get("location") or "")
                    if "下一场" not in link_line and not (nxt_loc and _side_hits(link_line, nxt_loc)):
                        flag("C27-link-line",
                             f"{sid} 开篇【场接】没有交到下一场（写「下一场」或点出下一场地点）",
                             loc_script)
            continue

        link = c.get("scene_link")
        if not isinstance(link, dict):
            flag("C27-link",
                 f"{sid} 缺 scene_link（上一场如何落到本场：关系/空间/时间/转场/承接/权力）",
                 loc_cards)
            continue

        missing = [k for k in LINK_FIELDS if k not in link]
        if missing:
            flag("C27-link", f"{sid} scene_link 缺字段 {missing}", loc_cards)

        prev_sid = str(prev.get("scene_id") or "")
        frm = str(link.get("from") or "").strip()
        if not frm:
            flag("C27-link", f"{sid} scene_link.from 缺失（上一场 scene_id）", loc_cards)
        elif frm != prev_sid:
            flag("C27-link", f"{sid} scene_link.from「{frm}」≠ 上一场「{prev_sid}」", loc_cards)

        rel = str(link.get("relation") or "").strip()
        if rel not in LINK_RELATIONS:
            flag("C27-link", f"{sid} scene_link.relation「{rel}」不在 {'/'.join(LINK_RELATIONS)}", loc_cards)
        note = str(link.get("relation_note") or "").strip()
        if cjk_len(note) < 12:
            flag("C27-relation-note", f"{sid} relation_note 过短（≥12 字，写清上一场如何落到本场）", loc_cards)
        else:
            if _overlap(note, _scene_dna(prev)) < 2:
                flag("C27-relation-note",
                     f"{sid} relation_note 没有接住上一场的冲突格局（2-gram 重叠 <2；先写上一场是什么局面）",
                     loc_cards)
            if _overlap(note, _scene_dna(c)) < 2:
                flag("C27-relation-note",
                     f"{sid} relation_note 没有落到本场（2-gram 重叠 <2；写清本场在哪一侧、接什么）",
                     loc_cards)
            if rel in LINK_RELATION_LABELS and LINK_RELATION_LABELS[rel] not in note and \
                    not any(w in note for w in _RELATION_WORDS.get(rel, ())):
                flag("C27-relation-note",
                     f"{sid} relation_note 没有体现关系类型「{LINK_RELATION_LABELS[rel]}」"
                     f"（升级/对照/因果/反转/揭示/平行/余波）", loc_cards)

        sp = str(link.get("space") or "").strip()
        if sp not in LINK_SPACES:
            flag("C27-link", f"{sid} scene_link.space「{sp}」不在 {'/'.join(LINK_SPACES)}", loc_cards)
        tm = str(link.get("time") or "").strip()
        if tm not in LINK_TIMES:
            flag("C27-link", f"{sid} scene_link.time「{tm}」不在 {'/'.join(LINK_TIMES)}", loc_cards)
        tr = str(link.get("transition") or "").strip()
        if tr not in TRANSITIONS:
            flag("C27-transition", f"{sid} scene_link.transition「{tr}」不在 {'/'.join(TRANSITIONS)}", loc_cards)
        mt = str(link.get("match") or "").strip()
        if mt not in LINK_MATCHES:
            flag("C27-match", f"{sid} scene_link.match「{mt}」不在 {'/'.join(LINK_MATCHES)}", loc_cards)
        ro = str(link.get("reorient") or "").strip()
        if ro not in LINK_REORIENT:
            flag("C27-reorient", f"{sid} scene_link.reorient「{ro}」不在 {'/'.join(LINK_REORIENT)}", loc_cards)

        # ---- 转场 / 匹配 / 重定位三者必须自洽 ----
        if mt in LINK_HARD_CUT_MATCHES and tr != "硬切":
            flag("C27-transition", f"{sid} match={mt} 但 transition={tr}（硬切类匹配必须是「硬切」）", loc_cards)
        if sp in ("same", "inside") and ro != "same_side":
            flag("C27-reorient", f"{sid} space={sp} 应同侧重定位（reorient=same_side），当前 {ro}", loc_cards)
        if sp == "opposite" and ro == "same_side":
            flag("C27-reorient", f"{sid} space=opposite 却同侧重定位（必须异侧或新轴线）", loc_cards)
        if sp == "elsewhere" and ro != "new_axis":
            flag("C27-reorient", f"{sid} space=elsewhere 应新轴线（reorient=new_axis），当前 {ro}", loc_cards)
        if rel == "parallel" and tm != "parallel":
            flag("C27-link", f"{sid} relation=parallel 但 time={tm}（平行叙事必须同时）", loc_cards)

        # ---- C29：视角关系（整体→局部/同一视角/对立侧/平行） ----
        pvt = ""
        anchors: list[str] = []
        delta = ""
        if pov_adopted:
            pvt = str(link.get("pov_type") or "").strip()
            anchors_raw = link.get("shared_anchors") if isinstance(link.get("shared_anchors"), list) else []
            anchors = [str(a).strip() for a in anchors_raw if str(a).strip()]
            delta = str(link.get("pov_delta") or "").strip()
        if pov_adopted and pvt not in POV_TYPES:
            flag("C29-pov-type", f"{sid} scene_link.pov_type「{pvt}」不在 {'/'.join(POV_TYPES)}", loc_cards)
        if pov_adopted and len(anchors) < 2:
            flag("C29-anchor",
                 f"{sid} scene_link.shared_anchors 至少 2 条（两场共享的客观锚点，逐字可复用）", loc_cards)
        elif pov_adopted:
            prev_pool = " ".join([str(prev.get("scene_description") or ""),
                                  _card_prop_text(prev), str(prev.get("exit_image") or "")])
            cur_pool = " ".join([str(c.get("scene_description") or ""),
                                 _card_prop_text(c), str(c.get("entry_image") or "")])
            for a in anchors:
                if _overlap(a, prev_pool) < 1:
                    flag("C29-anchor",
                         f"{sid} 共享锚点「{a}」没有落到上一场描述/道具（2-gram 重叠 <1）", loc_cards)
                if _overlap(a, cur_pool) < 1:
                    flag("C29-anchor",
                         f"{sid} 共享锚点「{a}」没有落到本场描述/道具（2-gram 重叠 <1）", loc_cards)
        if pov_adopted and cjk_len(delta) < 8:
            flag("C29-delta",
                 f"{sid} scene_link.pov_delta 过短（≥8 字：本场视角多看到的具体事实）", loc_cards)
        elif pov_adopted:
            empty_hit = next((w for w in POV_DELTA_EMPTY if w in delta), None)
            if empty_hit:
                flag("C29-delta",
                     f"{sid} pov_delta 含空泛词「{empty_hit}」（写本场多看到的具体事实）", loc_cards)
            cur_pool = " ".join([str(c.get("scene_description") or ""),
                                 str(c.get("entry_image") or ""), _card_prop_text(c)])
            if _overlap(delta, cur_pool) < 1:
                flag("C29-delta",
                     f"{sid} pov_delta 与本场场景描述脱节（2-gram 重叠 <1）", loc_cards)
        if pov_adopted and pvt == "parallel" and tm != "parallel":
            flag("C29-pov-type", f"{sid} pov_type=parallel 但 time={tm}（平行视角必须同时）", loc_cards)
        if pov_adopted and pvt == "whole_to_part" and tr in LINK_FANCY_TRANSITIONS:
            flag("C28-relation-transition",
                 f"{sid} pov_type=whole_to_part 用「{tr}」（局部视角默认硬切/推近/图形匹配；"
                 f"叠化会抹掉空间落点）", loc_cards)

        # ---- C31：转场关键词与声音桥（启用即校验，见 docs 第 5.7/9/10 章） ----
        if c31_adopted:
            token = str(link.get("transition_token") or "").strip()
            if token not in C31_TOKENS:
                flag("C31-token",
                     f"{sid} scene_link.transition_token「{token or '缺'}」"
                     f"不在四词白名单 {'/'.join(C31_TOKENS)}", loc_cards)
            ab = str(link.get("audio_bridge") or "").strip()
            if ab not in C31_AUDIO:
                flag("C31-audio",
                     f"{sid} scene_link.audio_bridge「{ab or '缺'}」"
                     f"不在枚举 {'/'.join(C31_AUDIO)}", loc_cards)
            if pov_adopted and pvt == "parallel" and not ab:
                warn("C31-parallel",
                     f"{sid} pov_type=parallel 未声明 audio_bridge"
                     f"（交叉剪辑必须靠声音桥缝合；推荐 j_cut/continuous）", loc_cards)

        # ---- 承接物：必须同时接住上一场尾帧/道具与本场首帧/道具 ----
        bridge = str(link.get("bridge") or "").strip()
        if cjk_len(bridge) < 4:
            flag("C27-bridge", f"{sid} scene_link.bridge 过短（≥4 字：承接物/声桥/动作/台词）", loc_cards)
        else:
            prev_pool = " ".join([str(prev.get("exit_image") or ""),
                                  str(prev.get("scene_description") or ""),
                                  _card_prop_text(prev)])
            cur_pool = " ".join([str(c.get("entry_image") or ""),
                                 str(c.get("scene_description") or ""),
                                 _card_prop_text(c)])
            if _overlap(bridge, prev_pool) < 2:
                flag("C27-bridge", f"{sid} bridge「{bridge}」没有接住上一场尾帧/道具（2-gram 重叠 <2）", loc_cards)
            if _overlap(bridge, cur_pool) < 2:
                flag("C27-bridge", f"{sid} bridge「{bridge}」没有落到本场首帧/道具（2-gram 重叠 <2）", loc_cards)

        # ---- 跨场权力换手 ----
        ps = str(link.get("power_shift") or "").strip()
        all_cast = [str(x) for x in (prev.get("cast") or [])] + [str(x) for x in (c.get("cast") or [])]
        if cjk_len(ps) < 8:
            flag("C27-power", f"{sid} power_shift 过短（≥8 字：谁在上风 → 谁夺走/失去）", loc_cards)
        else:
            if not _cast_hits(ps, all_cast, chars):
                flag("C27-power", f"{sid} power_shift 未出现上一场/本场角色", loc_cards)
            if not _has_change(ps):
                flag("C27-power", f"{sid} power_shift「{ps}」没有变化（写 → / 夺走 / 失去 / 压回）", loc_cards)
            hit = next((w for w in (qc.get("psych_words") or []) if w in ps), None)
            if hit:
                flag("C27-power", f"{sid} power_shift 含心理词「{hit}」（写可见的权力位置变化）", loc_cards)

        # ---- 观众收益：两场并置后多知道什么 ----
        ag = str(link.get("audience_gain") or "").strip()
        if cjk_len(ag) < 8:
            flag("C27-audience", f"{sid} audience_gain 过短（≥8 字：并置后观众多知道什么）", loc_cards)
        elif "观众" not in ag:
            flag("C27-audience", f"{sid} audience_gain 必须写「观众」看到/多知道什么", loc_cards)

        # ---- C28 场景关系质量：价值链 / 关系与转场自洽 / 观众收益有据 ----
        # 场景链首先是因果链：上一场结束的价值状态，必须是本场开始的起点。
        pv = str(prev.get("value_after") or "").strip()
        cv = str(c.get("value_before") or "").strip()
        if pv and cv and pv != cv:
            flag("C28-value-chain",
                 f"{sid} value_before「{cv}」≠ 上一场 value_after「{pv}」"
                 f"（场景必须从上一场结束的价值状态起步；跨集由 K3 检查）", loc_cards)

        # 关系类型决定转场语法：平行用交叉剪辑，对照用对立剪辑/硬切。
        if rel == "parallel" and mt not in ("cross_cut", "hard_cut"):
            flag("C28-relation-transition",
                 f"{sid} relation=parallel 但 match={mt}（平行叙事应 cross_cut，退而求其次硬切）",
                 loc_cards)
        if rel == "contrast" and mt not in ("contrast_cut", "hard_cut", "smash_cut", "graphic_match"):
            flag("C28-relation-transition",
                 f"{sid} relation=contrast 但 match={mt}（对照关系应 contrast_cut/hard_cut/smash_cut/graphic_match）",
                 loc_cards)
        if tr in LINK_FANCY_TRANSITIONS and rel not in ("contrast", "aftermath", "reversal") \
                and tm not in ("later", "flashback", "parallel"):
            warn("C28-transition-restraint",
                 f"{sid} 用「{tr}」但关系={rel}/时间={tm}（叠化/划像默认留给时间跳跃、回忆或对照；"
                 f"短视频优先硬切，过度使用会拖慢节奏）", loc_cards)

        # 观众收益必须能在信息差或转折里找到依据，不能是空泛的“更有张力”。
        info = c.get("information_delta") if isinstance(c.get("information_delta"), dict) else {}
        ag_pool = " ".join([str(info.get("audience") or ""), str(c.get("turn") or "")])
        if ag and ag_pool.strip() and _overlap(ag, ag_pool) < 1:
            flag("C28-audience-source",
                 f"{sid} audience_gain 没有落到本场 information_delta.audience/turn"
                 f"（两场并置的观众收益必须有具体信息依据）", loc_cards)

        # ---- 分镜投影：beats.yaml 必须带同一份衔接信息 ----
        sy = beats_scenes[i] if i < len(beats_scenes) and isinstance(beats_scenes[i], dict) else {}
        if sy:
            bl = sy.get("scene_link")
            if not isinstance(bl, dict):
                flag("C27-beats-link",
                     f"{sid} beats.yaml 缺 scene_link 投影（from/transition/match/bridge/reorient）",
                     loc_beats)
            else:
                bmiss = [k for k in LINK_BEATS_FIELDS if k not in bl]
                if bmiss:
                    flag("C27-beats-link", f"{sid} beats.scene_link 缺字段 {bmiss}", loc_beats)
                for k in LINK_BEATS_FIELDS:
                    cv, bv = str(link.get(k) or "").strip(), str(bl.get(k) or "").strip()
                    if cv and bv and cv != bv:
                        flag("C27-beats-link", f"{sid} beats.scene_link.{k}「{bv}」≠ 卡片「{cv}」", loc_beats)
                if pov_adopted:
                    bpvt = str(bl.get("pov_type") or "").strip()
                    banch = [str(a).strip() for a in (bl.get("shared_anchors") or []) if str(a).strip()]
                    if bpvt != pvt:
                        flag("C29-beats",
                             f"{sid} beats.scene_link.pov_type「{bpvt}」≠ 卡片「{pvt}」", loc_beats)
                    if banch != anchors:
                        flag("C29-beats",
                             f"{sid} beats.scene_link.shared_anchors 与卡片不一致", loc_beats)
        # 上一场末镜的 transition 必须是本场的入场转场
        prev_sy = beats_scenes[i - 1] if i - 1 < len(beats_scenes) and isinstance(beats_scenes[i - 1], dict) else {}
        prev_shots = [sh for b in (prev_sy.get("beats") or []) if isinstance(b, dict)
                      for sh in (b.get("shots") or []) if isinstance(sh, dict)]
        if prev_shots:
            last_tr = str(prev_shots[-1].get("transition") or "")
            if tr and last_tr and tr != last_tr:
                flag("C27-transition",
                     f"{sid} 入场转场「{tr}」≠ 上一场末镜 transition「{last_tr}」", loc_beats)

        # ---- 剧本【场接】行 ----
        if not has_script:
            continue
        if not link_line:
            flag("C27-link-line",
                 f"{sid} 剧本缺【场接】行（上承/关系/空间/时间/转场/承接/重定位/权力）",
                 loc_script)
            continue
        vals = {t: _tag_value(link_line, t) for t in LINK_TAGS}
        miss = [t for t in LINK_TAGS if not vals[t]]
        if miss:
            flag("C27-link-line", f"{sid} 【场接】缺标签 {miss}", loc_script)
        if vals["上承"] and prev_sid not in vals["上承"] and f"场景 {i}" not in vals["上承"]:
            flag("C27-link-line",
                 f"{sid} 【场接】上承没有点出上一场（写 scene_id 或「场景 {i}」）", loc_script)
        if vals["关系"]:
            label = LINK_RELATION_LABELS.get(rel, "")
            if label and label not in vals["关系"]:
                flag("C27-link-line", f"{sid} 【场接】关系没有写关系类型「{label}」", loc_script)
            if note and _overlap(vals["关系"], note) < 2:
                flag("C27-link-line", f"{sid} 【场接】关系与 relation_note 对不上（2-gram 重叠 <2）", loc_script)
        if vals["空间"] and sp in LINK_SPACE_LABELS and LINK_SPACE_LABELS[sp] not in vals["空间"]:
            flag("C27-link-line", f"{sid} 【场接】空间没有写「{LINK_SPACE_LABELS[sp]}」", loc_script)
        if vals["时间"] and tm in LINK_TIME_LABELS and LINK_TIME_LABELS[tm] not in vals["时间"]:
            flag("C27-link-line", f"{sid} 【场接】时间没有写「{LINK_TIME_LABELS[tm]}」", loc_script)
        if vals["转场"] and tr and tr not in vals["转场"]:
            flag("C27-link-line",
                 f"{sid} 【场接】转场「{vals['转场']}」≠ scene_link.transition「{tr}」", loc_script)
        if vals["承接"] and bridge and _overlap(vals["承接"], bridge) < 2:
            flag("C27-link-line", f"{sid} 【场接】承接与 bridge 对不上（2-gram 重叠 <2）", loc_script)
        if vals["重定位"] and ro in LINK_REORIENT_LABELS and LINK_REORIENT_LABELS[ro] not in vals["重定位"]:
            flag("C27-link-line", f"{sid} 【场接】重定位没有写「{LINK_REORIENT_LABELS[ro]}」", loc_script)
        if vals["权力"]:
            if ps and _overlap(vals["权力"], ps) < 2:
                flag("C27-link-line", f"{sid} 【场接】权力与 power_shift 对不上（2-gram 重叠 <2）", loc_script)
            if not _cast_hits(vals["权力"], all_cast, chars):
                flag("C27-link-line", f"{sid} 【场接】权力未出现上一场/本场角色", loc_script)
            if not _has_change(vals["权力"]):
                flag("C27-link-line", f"{sid} 【场接】权力没有变化（写 → / 夺走 / 失去）", loc_script)
        if pov_adopted:
            vrel = _tag_value(link_line, "视角关系")
            label = POV_TYPE_LABELS.get(pvt, "")
            if not vrel:
                flag("C29-script-line",
                     f"{sid} 【场接】缺「视角关系」段（局部视角/同一视角/对立侧视角/平行视角——一句话）",
                     loc_script)
            else:
                if label and label not in vrel:
                    flag("C29-script-line",
                         f"{sid} 【场接】视角关系没有写「{label}」", loc_script)
                elif not any(w in vrel for w in POV_TYPE_WORDS.get(pvt, ())):
                    flag("C29-script-line",
                         f"{sid} 【场接】视角关系没有体现「{label}」的具体含义", loc_script)
                if delta and label and _overlap(vrel, delta) < 1:
                    flag("C29-script-line",
                         f"{sid} 【场接】视角关系与 pov_delta 对不上（2-gram 重叠 <1）", loc_script)


def _ancestors(sid: str, parents: dict[str, str]) -> set[str]:
    """场景树：sid 的全部祖先节点 id。"""
    out: set[str] = set()
    cur = sid
    while cur in parents:
        cur = parents[cur]
        out.add(cur)
    return out


def _check_scene_tree_proj(proj: Path, cards: list, chars: dict[str, dict],
                           flag, loc_cards: str) -> None:
    """C30：场景树（整体/局部）+ 道具登记 + 人物-道具关联的一致性。

    未启用结构层（scenes.yaml 无 parent 且无 bible/props.yaml）时静默跳过，
    不强求旧数据；一旦启用，全部规则硬闸门。
    """
    raw = load_yaml(proj / "bible/scenes.yaml")
    scene_list = [s for s in ((raw or {}).get("scenes") or [])
                  if isinstance(s, dict)] if isinstance(raw, dict) else []
    tree_used = any(str(s.get("parent") or "").strip() for s in scene_list)
    pdata = load_yaml(proj / "bible/props.yaml")
    prop_list = [p for p in ((pdata or {}).get("props") or [])
                 if isinstance(p, dict)] if isinstance(pdata, dict) else []
    if not tree_used and not prop_list:
        return

    ids = {str(s.get("id") or "").strip(): s for s in scene_list
           if str(s.get("id") or "").strip()}
    parents: dict[str, str] = {}
    for s in scene_list:
        sid = str(s.get("id") or "").strip()
        pa = str(s.get("parent") or "").strip()
        if not pa:
            continue
        if pa not in ids:
            flag("C30-tree", f"场景「{sid}」parent「{pa}」不存在", loc_cards)
        else:
            parents[sid] = pa
    # 成环
    for start in parents:
        seen = {start}
        cur = start
        while cur in parents:
            cur = parents[cur]
            if cur in seen:
                flag("C30-tree", f"场景 parent 成环：{' -> '.join(sorted(seen | {cur}))}", loc_cards)
                break
            seen.add(cur)
    # 别名跨节点重复
    owner_of_alias: dict[str, str] = {}
    for s in scene_list:
        sid = str(s.get("id") or "").strip()
        names = [str(s.get("name") or "")] + [str(a) for a in (s.get("aliases") or [])]
        for nm in names:
            nm = nm.strip()
            if not nm:
                continue
            if nm in owner_of_alias and owner_of_alias[nm] != sid:
                flag("C30-tree",
                     f"别名「{nm}」同时挂在 {owner_of_alias[nm]} 与 {sid}（跨节点重复）", loc_cards)
            owner_of_alias[nm] = sid

    # scene_ref 命中 + whole_to_part 子孙校验
    for i, c in enumerate(cards):
        if not isinstance(c, dict):
            continue
        sid = str(c.get("scene_id") or f"#{i + 1}")
        sr = str(c.get("scene_ref") or "").strip()
        if tree_used and sr and sr not in ids:
            flag("C30-tree", f"{sid} scene_ref「{sr}」未命中场景树节点", loc_cards)
        link = c.get("scene_link") if isinstance(c.get("scene_link"), dict) else {}
        if str(link.get("pov_type") or "").strip() == "whole_to_part":
            prev = cards[i - 1] if i > 0 and isinstance(cards[i - 1], dict) else {}
            prev_sr = str(prev.get("scene_ref") or "").strip()
            if not sr or not prev_sr:
                flag("C30-pov-tree",
                     f"{sid} pov_type=whole_to_part 但本场/上一场缺 scene_ref", loc_cards)
            else:
                anc = _ancestors(sr, parents)
                if prev_sr != sr and prev_sr not in anc:
                    flag("C30-pov-tree",
                         f"{sid} pov_type=whole_to_part 但 scene_ref「{sr}」"
                         f"不是上一场「{prev_sr}」的子孙节点", loc_cards)

    if not prop_list:
        return
    prop_by_id = {str(p.get("id") or "").strip(): p for p in prop_list
                  if str(p.get("id") or "").strip()}
    # 卡片 props 登记 + owner_scene 子树
    for c in cards:
        if not isinstance(c, dict):
            continue
        sid = str(c.get("scene_id") or "?")
        sr = str(c.get("scene_ref") or "").strip()
        for p in (c.get("props") or []):
            if not isinstance(p, dict):
                continue
            pid = str(p.get("id") or "").strip()
            if not pid:
                continue
            if pid not in prop_by_id:
                flag("C30-scene-prop", f"{sid} 道具「{pid}」未登记 bible/props.yaml", loc_cards)
                continue
            reg_os = str(prop_by_id[pid].get("owner_scene") or "").strip()
            if reg_os and sr and reg_os != sr and reg_os not in _ancestors(sr, parents):
                flag("C30-scene-prop",
                     f"{sid} 道具「{pid}」owner_scene「{reg_os}」不在本场景「{sr}」或其子树", loc_cards)

    # 人物-道具双向一致
    owner_char_by_prop = {pid: str(p.get("owner_char") or "").strip()
                          for pid, p in prop_by_id.items()}
    owned_by_char: dict[str, set[str]] = {}
    for cid, ch in chars.items():
        for pid in (ch.get("props_owned") or []):
            pid = str(pid).strip()
            if not pid:
                continue
            owned_by_char.setdefault(cid, set()).add(pid)
            if pid not in prop_by_id:
                flag("C30-char-prop",
                     f"人物「{cid}」props_owned「{pid}」未登记 bible/props.yaml", loc_cards)
    for cid, pids in owned_by_char.items():
        for pid in pids:
            oc = owner_char_by_prop.get(pid, "")
            if pid in prop_by_id and oc != cid:
                flag("C30-char-prop",
                     f"人物「{cid}」props_owned「{pid}」与 props.yaml.owner_char「{oc or '空'}」不一致",
                     loc_cards)
    for pid, oc in owner_char_by_prop.items():
        if oc and pid not in owned_by_char.get(oc, set()):
            flag("C30-char-prop",
                 f"道具「{pid}」owner_char「{oc}」未回写到人物卡 props_owned", loc_cards)
    # signature 提到已登记道具但归属不符 → WARN
    prop_names = {pid: [str(p.get("name") or "")] + [str(a) for a in (p.get("aliases") or [])]
                  for pid, p in prop_by_id.items()}
    for cid, ch in chars.items():
        sig = str(ch.get("signature") or "")
        for pid, names in prop_names.items():
            hit = next((nm for nm in names if nm and nm in sig), None)
            if hit and owner_char_by_prop.get(pid, "") not in ("", cid):
                warn("C30-char-prop",
                     f"人物「{cid}」signature 提到道具「{hit}」，"
                     f"但 props.yaml owner_char 是「{owner_char_by_prop[pid]}」", loc_cards)


def check_scene_design(proj: Path, chars: dict[str, dict], ep: int,
                       strict: bool) -> None:
    """C23/C24/C25/C26/C27 跨层校验：场景卡 ↔ 剧本 ↔ 分镜表。

    strict=True（--stage scene）：缺字段/对不上 = BLOCKER；
    strict=False（--stage all）：只 WARN，且按规则聚合成摘要，避免旧集刷屏。
    """
    sink: list[tuple[str, str, str]] = []
    flag = _flag_fn(strict, sink)
    qc = load_scene_qc()

    def flush() -> None:
        """兼容模式：每集只报一条摘要，避免旧集按字段刷屏。"""
        if strict or not sink:
            return
        rules = sorted({rule for rule, _, _ in sink})
        example = sink[0][1]
        warn("C23-legacy-summary",
             f"第 {ep} 集场景戏剧化/衔接字段未补齐：{len(sink)} 处，涉及 "
             f"{'、'.join(rules)}（旧集兼容模式，仅提示；跑 --stage scene 看明细；"
             f"例：{example[:70]}）",
             str(proj / f"episodes/e{ep:02d}"))

    f_cards = proj / f"episodes/e{ep:02d}/cards.yaml"
    f_script = proj / f"episodes/e{ep:02d}/script.md"
    f_beats = proj / f"episodes/e{ep:02d}/beats.yaml"
    loc_c = str(f_cards)
    cards = load_yaml(f_cards)
    if not isinstance(cards, list) or not cards:
        flag("C23-missing", f"第 {ep} 集缺 cards.yaml，无法做场景戏剧化校验", loc_c)
        flush()
        return
    text = load_text(f_script)
    if not text:
        flag("C25-missing", f"第 {ep} 集缺 script.md，无法校验【调度】与翻转落点", str(f_script))
    data = load_yaml(f_beats)
    beats_scenes = data.get("scenes") if isinstance(data, dict) else None
    if not isinstance(beats_scenes, list) or not beats_scenes:
        flag("C24-missing", f"第 {ep} 集缺 beats.yaml scenes，无法校验冲突轴与转折镜头", str(f_beats))
        beats_scenes = []
    extras = load_extras(proj)
    script_scenes = split_scenes(text)

    for i, c in enumerate(cards):
        if not isinstance(c, dict):
            continue
        sid = c.get("scene_id", f"#{i + 1}")
        _check_scene_card_design(c, chars, qc, flag, loc_c)
        block = script_scenes[i][1] if i < len(script_scenes) else ""
        _, script_body, _, _ = _scene_parts(block)
        _check_conflict_geography(c, chars, qc, flag, loc_c, script_body)
        sy = beats_scenes[i] if i < len(beats_scenes) and isinstance(beats_scenes[i], dict) else {}
        if sy:
            _check_beats_scene_design(sy, c, chars, extras, qc, flag,
                                      f"{f_beats}#{sid}", i == len(cards) - 1)
        _check_script_scene_design(block, c, chars, qc, flag,
                                   f"{f_script}#{sid}", i == len(cards) - 1)
    _check_scene_link(cards, beats_scenes, script_scenes, chars, qc, flag,
                      loc_c, str(f_beats), str(f_script))
    _check_scene_tree_proj(proj, cards, chars, flag, loc_c)
    flush()


def check_script(proj: Path, chars: dict[str, dict], ep: int, hooks_by_ep: dict[int, dict],
                 prev_state: dict) -> None:
    f = proj / f"episodes/e{ep:02d}/script.md"
    text = load_text(f)
    if not text:
        blocker("C0-missing", f"episodes/e{ep:02d}/script.md 不存在（S6 未完成）", str(f))
        return
    loc = str(f)

    # ---- C10/C11 场景与人物描述（QC 硬闸门）----
    _check_visual_qc(text, chars, loc)

    # ---- C12/W11 节拍动作与台词 QC（QC 硬闸门，见 stage-script.md）----
    extras = load_extras(proj)
    _check_beat_qc(text, loc, chars, extras)

    # C4 信息泄露：must_not_know / hidden 字面出现在台词中
    # （确定性脚本能拦直接陈述；语义层面的泄露由 S7 subagent 评审覆盖）
    leaks = []
    for cid, c in chars.items():
        for s in (c.get("must_not_know") or []):
            if s and s in text:
                leaks.append(f"{cid} 的 must_not_know「{s}」")
    st = load_yaml(proj / f"episodes/e{ep:02d}/state.yaml")
    if isinstance(st, dict):
        for cid, c in (st.get("characters") or {}).items():
            if isinstance(c, dict):
                for s in (c.get("must_not_know") or []):
                    if s and s in text:
                        leaks.append(f"{cid} 的 must_not_know「{s}」")
    cards = load_yaml(proj / f"episodes/e{ep:02d}/cards.yaml") or []
    for c in cards if isinstance(cards, list) else []:
        hidden = (c.get("information_delta") or {}).get("hidden")
        if hidden and hidden in text:
            leaks.append(f"{c.get('scene_id')} 的 hidden「{hidden}」")
    for L in leaks:
        blocker("C4", f"信息泄露: {L}", loc)

    # C6 结尾必须留下本集问题
    h = hooks_by_ep.get(ep)
    if h and h.get("question_left_open"):
        tail = text[-300:]  # 结尾 300 字内至少要出现悬念要素（关键词提示）
        q = h["question_left_open"]
        key = re.sub(r"[？?。]", "", q)[:4]  # 取问题前 4 字做提示
        if key and key not in tail and q not in text:
            warn("C6", f"剧本结尾未见悬念要素「{key}…」，确认末 5 秒钩子已落实", loc)

    # W4 AI 味
    cliches = json.loads((SKILL_DIR / "config/cliches.json").read_text(encoding="utf-8"))
    for w in cliches.get("ai_isms", []):
        if w in text:
            warn("W4", f"AI 命中「{w}」", loc)
    # W5 桥段黑名单
    check_cliches(text, loc)
    # ---- 短视频业界时长与节奏 QC 硬关卡（C19、C20）----
    proj_cfg = load_yaml(proj / "project.yaml") or {}
    seconds = int(proj_cfg.get("seconds_per_episode", 90) or 90)
    cards_list = cards if isinstance(cards, list) else []
    ann = annotated_seconds(text)
    est = estimate_seconds(text)

    # C19-script-duration-tolerance: 剧本表演全要素估算时长偏离目标 seconds 超过 ±15% 报 Blocker
    if seconds > 0:
        dev = abs(est - seconds) / seconds
        if dev > 0.15:
            blocker("C19-script-duration-tolerance",
                    f"剧本全要素表演时长估算 {est:.1f}s 偏离目标 {seconds}s 达 {dev*100:.1f}%"
                    f"（短视频工业硬关卡：允许偏差 ≤±15%，即 {seconds*0.85:.1f}s–{seconds*1.15:.1f}s，当前超限，需增删台词或动作）",
                    loc)

    # C20-single-dialogue-cap: 单句台词纯正文严禁超过 25 字
    for _title, lines in beat_blocks(performance_text(text)):
        for s in lines:
            s_str = s.strip()
            if s_str.startswith("## ") or not s_str:
                continue
            if is_dialogue_line(s_str):
                # 检查冒号前后
                parts = re.split(r"[：:]", s_str, maxsplit=1)
                speaker_part = parts[0].strip()
                body_part = parts[1].strip() if len(parts) > 1 else ""

                # C22-dialogue-clean 检查说话人括号（仅允许电话/画外/OS等纯音频信道词）
                ALLOWED_CHANNELS = {"电话", "画外", "OS", "VO", "录音", "广播"}
                sp_pars = re.findall(r"（([^）]*)）|\(([^)]*)\)", speaker_part)
                for p1, p2 in sp_pars:
                    content = (p1 or p2).strip()
                    if content not in ALLOWED_CHANNELS:
                        blocker("C22-dialogue-clean",
                                f"台词行说话人包含动作或副语言「{content}」：「{s_str}」"
                                f"（短视频视听解耦铁律：语言必须完整纯净，动作必须独立成行结合镜头描述）", loc)

                # C22-dialogue-clean 检查台词正文内是否夹带括号动作/副语言
                if "（" in body_part or "(" in body_part:
                    blocker("C22-dialogue-clean",
                            f"台词正文中夹带括号动作描写：「{s_str}」"
                            f"（短视频视听解耦铁律：不要在说话中增加动作，台词必须保持完整语言，动作必须独立成行结合镜头描述）", loc)

                body_clean = re.sub(r"（[^）]*）|\([^)]*\)", "", body_part).strip()
                l_clean = cjk_len(body_clean)
                if l_clean > 25:
                    blocker("C20-single-dialogue-cap",
                            f"单句台词达 {l_clean} 字超过 25 字上限：「{body_clean[:12]}…」"
                            f"（短视频高频视听切分原则：单句过长易致滑走，需切分为短句或加入动作打断）",
                            loc)

    # W6 时长标注合理性：只查表演估算与节拍标注偏差
    if ann and abs(est - ann) / ann > 0.20:
        warn("W6", f"表演全要素估算 {est:.1f}s 与节拍标注总时长 {ann:.0f}s 偏差 >20%"
                   f"（改标注或增删台词/动作）", loc)

    # ---- C13 时长求和 + C13/C14 镜头表（beats.yaml，事实源口径）----
    _check_duration_sums(text, cards_list, seconds, loc)
    check_beats(proj, ep, chars, extras, cards_list, seconds, text)

    # W7 上一集状态 vs 本集：人物位置突变提醒（需一句交代）
    if isinstance(prev_state, dict):
        for cid, pc in (prev_state.get("characters") or {}).items():
            if not isinstance(pc, dict):
                continue
            old_loc = pc.get("location")
            new_st = load_yaml(proj / f"episodes/e{ep:02d}/state.yaml") or {}
            nc = (new_st.get("characters") or {}).get(cid)
            if isinstance(nc, dict) and old_loc and nc.get("location") and \
               nc["location"] != old_loc and nc["location"] not in text and old_loc not in text:
                warn("W7", f"{cid} 位置 {old_loc} → {nc['location']}，剧本中未见过渡交代", loc)

    # 集末状态必须存在（下一集的输入）
    if not (proj / f"episodes/e{ep:02d}/state.yaml").exists():
        blocker("C0-missing", f"episodes/e{ep:02d}/state.yaml 缺失（S6 未完成）", loc)


# ---------------------------------------------------------------- S7 评审
REVIEW_DIMS = ["hook", "causality", "character_consistency", "voice_distinctness",
               "value_shift", "information_management", "emotional_payoff", "originality"]


def check_review(proj: Path, ep: int) -> None:
    f = proj / f"episodes/e{ep:02d}/review.yaml"
    r = load_yaml(f)
    if r is None:
        blocker("C0-missing", f"episodes/e{ep:02d}/review.yaml 不存在（S7 未完成）", str(f))
        return
    loc = str(f)
    scores = r.get("scores") or {}
    total = 0
    for d in REVIEW_DIMS:
        s = scores.get(d)
        if not isinstance(s, dict) or not s.get("score"):
            blocker("C7", f"评审缺维度 {d} 或分数", loc)
            continue
        if not s.get("evidence"):
            blocker("C7", f"评审维度 {d} 缺 evidence（分数必须引用原文）", loc)
        if not 1 <= int(s["score"]) <= 5:
            blocker("C7", f"评审维度 {d} 分数越界: {s['score']}", loc)
        total += int(s["score"])
    if r.get("total") not in (None, total) and scores:
        warn("C7", f"total 字段 {r.get('total')} ≠ 实际合计 {total}", loc)
    verdict = r.get("verdict")
    if verdict not in ("approved", "needs_revision"):
        blocker("C7", f"verdict 非法: {verdict}", loc)
    if verdict == "approved" and any(i.get("severity") == "blocker" for i in r.get("issues") or []):
        blocker("C7", "存在 blocker 却标记 approved", loc)
    if verdict == "needs_revision" and not r.get("fix_top3"):
        warn("C7", "needs_revision 但 fix_top3 为空，修复无目标", loc)


# ---------------------------------------------------------------- 通用
def check_cliches(text: str, loc: str) -> None:
    data = json.loads((SKILL_DIR / "config/cliches.json").read_text(encoding="utf-8"))
    for c in data.get("banned", []):
        if c["name"] in text:
            warn("W5", f"桥段黑名单命中「{c['name']}」({c.get('note', '')})", loc)


def check_decisions(proj: Path) -> None:
    f = proj / "decisions.jsonl"
    if not f.exists():
        warn("W7", "decisions.jsonl 不存在（尚无决策记录）", str(f))
        return
    for i, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
            if "stage" not in d or "action" not in d:
                blocker("YAML-PARSE", f"decisions.jsonl 第 {i} 行缺 stage/action", str(f))
        except json.JSONDecodeError as e:
            blocker("YAML-PARSE", f"decisions.jsonl 第 {i} 行非法 JSON: {e}", str(f))


def check_upstream(proj: Path, ep: int, chars: dict[str, dict], strict: bool) -> None:
    """U-* 上游交付 QC：strict=BLOCKER；否则每集只聚合一条 WARN。"""
    extras = load_extras(proj)
    up_issues, stats = upstream_qc.run(proj, ep, chars, extras)
    loc = str(proj / f"episodes/e{ep:02d}/beats.yaml")
    if strict:
        for item in up_issues:
            if item.get("level") == "WARN":
                warn(item["rule"], item["msg"], item.get("loc") or loc)
            else:
                blocker(item["rule"], item["msg"], item.get("loc") or loc)
        if stats:
            detail = " ".join(f"{k}={v}" for k, v in stats.items())
            print(f"上游自检（第 {ep} 集）: {detail}")
    elif up_issues:
        rules = sorted({item["rule"] for item in up_issues})
        warn("U-LEGACY-SUMMARY",
             f"第 {ep} 集上游交付规则未达标 {len(up_issues)} 处，涉及 "
             f"{'、'.join(rules)}（旧集兼容模式，仅提示；"
             f"跑 --stage upstream --episode {ep} 看明细）",
             loc)


# ---------------------------------------------------------------- S0 选题池
def _evidence_entry_ok(item) -> bool:
    """证据阶梯条目：字符串，或带 claim+source 的对象。"""
    if isinstance(item, str):
        return bool(item.strip())
    if isinstance(item, dict):
        return bool(str(item.get("claim") or "").strip()) \
            and bool(str(item.get("source") or "").strip())
    return False


def check_research(path: Path) -> None:
    """S0 调研报告字段校验：写了就必须可追溯，不评价结论对错。"""
    raw = load_yaml(path) or {}
    loc = str(path)
    if not isinstance(raw, dict):
        blocker("IDE-RESEARCH-FIELDS", f"{path.name} 顶层必须是对象", loc)
        return
    if not str(raw.get("direction") or "").strip():
        blocker("IDE-RESEARCH-FIELDS", f"{path.name} 缺 direction", loc)
    findings = raw.get("findings")
    if not isinstance(findings, list) or len(findings) < 2:
        blocker("IDE-RESEARCH-FIELDS", f"{path.name} findings 至少 2 条", loc)
        findings = []
    for index, item in enumerate(findings, 1):
        if not isinstance(item, dict) or not _evidence_entry_ok(item):
            blocker(
                "IDE-RESEARCH-FIELDS",
                f"{path.name} findings 第 {index} 条缺 claim 或 source",
                loc,
            )
    if not str(raw.get("verdict") or "").strip():
        blocker("IDE-RESEARCH-FIELDS", f"{path.name} 缺 verdict", loc)
    for field in ("questions", "audience_signal", "competition"):
        value = raw.get(field)
        if value is None or (isinstance(value, (list, str)) and not value):
            warn("IDE-RESEARCH-THIN", f"{path.name} 建议补 {field}", loc)

    market = raw.get("market")
    if market is None:
        warn("IDE-MARKET", f"{path.name} 建议补 market 档案（as_of/platform/genre/benchmarks）", loc)
        return
    if not isinstance(market, dict):
        blocker("IDE-MARKET-FIELDS", f"{path.name} market 必须是对象", loc)
        return
    for field in ("as_of", "platform", "genre"):
        if not str(market.get(field) or "").strip():
            blocker("IDE-MARKET-FIELDS", f"{path.name} market 缺 {field}", loc)
    as_of = str(market.get("as_of") or "").strip()
    if as_of and not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", as_of):
        blocker("IDE-MARKET-FIELDS", f"{path.name} market.as_of 必须是 YYYY-MM", loc)
    benchmarks = market.get("benchmarks")
    if not isinstance(benchmarks, list) or len(benchmarks) < 2:
        blocker("IDE-MARKET-FIELDS", f"{path.name} market.benchmarks 至少 2 条", loc)
        benchmarks = []
    for index, item in enumerate(benchmarks, 1):
        if not isinstance(item, dict):
            blocker("IDE-MARKET-FIELDS", f"{path.name} benchmarks 第 {index} 条必须是对象", loc)
            continue
        for field in ("title", "source"):
            if not str(item.get(field) or "").strip():
                blocker(
                    "IDE-MARKET-FIELDS",
                    f"{path.name} benchmarks 第 {index} 条缺 {field}",
                    loc,
                )


def check_ideation(proj: Path) -> None:
    """S0 选题池校验：可丢弃层，只在 --stage ideation 时生效。

    只校验"能不能交给人拍板"，不评价创意好坏：
      - 候选数量 3–5；
      - 每条候选有 title / one_liner / twist / ≥2 条 evidence（字符串或 claim+source 对象）；
      - knowledge.audience 非空；
      - 全项目恰好一个 selected；
      - 有候选就建议有调研报告；写了调研报告则字段必须可追溯。
    """
    ideation_dir = proj / "ideation"
    files = sorted(ideation_dir.glob("idea-*.yaml")) if ideation_dir.is_dir() else []
    research_files = sorted(ideation_dir.glob("research-*.yaml")) if ideation_dir.is_dir() else []
    for path in research_files:
        check_research(path)
    if not files:
        blocker("IDE-NONE", "没有选题候选（ideation/idea-*.yaml 不存在）", str(ideation_dir))
        return
    if not 3 <= len(files) <= 5:
        warn("IDE-COUNT", f"候选数量 {len(files)}，建议 3–5 个", str(ideation_dir))
    if not research_files:
        warn("IDE-RESEARCH", "有选题候选但没有调研报告（ideation/research-*.yaml 可选，建议补）",
             str(ideation_dir))

    research_sources: set[str] = set()
    for path in research_files:
        raw = load_yaml(path) or {}
        for item in raw.get("findings") or []:
            if isinstance(item, dict) and str(item.get("source") or "").strip():
                research_sources.add(str(item["source"]).strip())
        market = raw.get("market")
        if isinstance(market, dict):
            for item in market.get("benchmarks") or []:
                if isinstance(item, dict) and str(item.get("source") or "").strip():
                    research_sources.add(str(item["source"]).strip())

    selected = 0
    selected_sources: set[str] = set()
    selected_text_only = True
    for path in files:
        raw = load_yaml(path) or {}
        ideas = raw.get("ideas") if isinstance(raw.get("ideas"), list) else [raw]
        for idea in ideas:
            if not isinstance(idea, dict):
                continue
            iid = idea.get("id") or path.stem
            loc = str(path)
            for field in ("title", "one_liner", "twist"):
                if not str(idea.get(field) or "").strip():
                    blocker("IDE-FIELDS", f"{iid} 缺 {field}", loc)
            evidence = idea.get("evidence") or []
            if not isinstance(evidence, list):
                evidence = []
            valid = 0
            for index, item in enumerate(evidence, 1):
                if _evidence_entry_ok(item):
                    valid += 1
                    if idea.get("selected") is True and isinstance(item, dict):
                        selected_sources.add(str(item.get("source")).strip())
                        selected_text_only = False
                elif isinstance(item, dict):
                    blocker(
                        "IDE-EVIDENCE-FIELDS",
                        f"{iid} evidence 第 {index} 条缺 claim 或 source",
                        loc,
                    )
                elif str(item).strip():
                    valid += 1
            if valid < 2:
                blocker("IDE-EVIDENCE", f"{iid} 证据阶梯不足 2 条", loc)
            knowledge = idea.get("knowledge") or {}
            audience = knowledge.get("audience") if isinstance(knowledge, dict) else None
            if not isinstance(audience, list) or not [a for a in audience if str(a).strip()]:
                blocker("IDE-KNOWLEDGE", f"{iid} knowledge.audience 为空（观众必须先知道点什么）", loc)
            scores = idea.get("scores") or {}
            for dim in ("hook", "originality", "producibility"):
                try:
                    value = int(scores.get(dim))
                except (TypeError, ValueError):
                    blocker("IDE-SCORES", f"{iid} scores.{dim} 缺失或非整数", loc)
                    continue
                if not 1 <= value <= 5:
                    blocker("IDE-SCORES", f"{iid} scores.{dim}={value}，必须在 1–5", loc)
            if idea.get("selected") is True:
                selected += 1

    if selected != 1:
        blocker("IDE-SELECT", f"selected=true 的候选有 {selected} 个，必须恰好 1 个", str(ideation_dir))

    # 选中卡的证据要能指回调研结论：不做硬阻断，只提示“灵感没有出处”。
    if selected == 1 and research_sources:
        if selected_text_only:
            warn(
                "IDE-EVIDENCE-TRACE",
                "选中候选的证据全是纯文本，无法追溯来源；建议用 {claim, source} 对象并引用调研 findings",
                str(ideation_dir),
            )
        elif selected_sources and not (selected_sources & research_sources):
            warn(
                "IDE-EVIDENCE-TRACE",
                "选中候选的证据来源与调研 findings/benchmarks 无交集，建议补可追溯引用",
                str(ideation_dir),
            )


# ---------------------------------------------------------------- 编程式接口与 main
def validate_project(
    slug_or_proj: str | Path,
    stage: str = "all",
    episode: int | None = None,
) -> tuple[int, list[dict]]:
    """以编程方式执行确定性硬闸门校验。

    返回: (exit_code, issues_list)
      exit_code: 0 表示无 blocker（可有 warn），1 表示存在 blocker 或参数错误。
      issues_list: 收集到的所有 issue 列表 [{"level": "BLOCKER"|"WARN", "rule": ..., "msg": ..., "loc": ...}]
    """
    issues.clear()
    proj = slug_or_proj if isinstance(slug_or_proj, Path) else (ROOT / "projects" / slug_or_proj)
    if not proj.is_dir():
        blocker("PROJECT-NOT-FOUND", f"项目不存在: {proj}")
        return 1, list(issues)

    cfg = load_yaml(proj / "project.yaml") or {}
    n_eps = int(cfg.get("episodes", 1))
    ep = episode

    if stage in ("cards", "script", "shots", "scene", "upstream", "review") and ep is None:
        blocker("EPISODE-REQUIRED", f"--stage {stage} 需要 --episode N")
        return 1, list(issues)

    chars: dict[str, dict] = {}
    hooks_by_ep: dict[int, dict] = {}

    if stage == "ideation":
        check_ideation(proj)
    if stage in ("all", "premise"):
        check_premise(proj)
    if stage in ("all", "characters"):
        chars = check_characters(proj)
    elif stage in ("cards", "script", "shots", "scene", "upstream", "review"):
        chars = load_characters(proj)

    if stage in ("all", "relations"):
        check_relations(proj, chars or load_characters(proj))
    if stage in ("all", "structure"):
        _, hooks_by_ep = check_structure(proj, n_eps)
    elif stage in ("cards", "script", "shots"):
        _, hooks_by_ep = check_structure(proj, n_eps)

    if stage in ("all", "cards"):
        eps = [ep] if ep else range(1, n_eps + 1)
        dead_seen: set[str] = set()
        for e in eps:
            dead_seen |= collect_dead(proj, e)
            check_cards(proj, chars, e, hooks_by_ep, dead_seen, visible_up_to=e)
    if stage in ("all", "script"):
        eps = [ep] if ep else range(1, n_eps + 1)
        dead_seen = set()
        for e in eps:
            dead_seen |= collect_dead(proj, e)
            prev = load_yaml(proj / f"episodes/e{e - 1:02d}/state.yaml") if e > 1 else {}
            check_script(proj, chars, e, hooks_by_ep, prev or {})
    if stage in ("shots",):
        eps = [ep] if ep else range(1, n_eps + 1)
        extras = load_extras(proj)
        for e in eps:
            cards = load_yaml(proj / f"episodes/e{e:02d}/cards.yaml") or []
            cards_list = cards if isinstance(cards, list) else []
            f_script = proj / f"episodes/e{e:02d}/script.md"
            text = load_text(f_script) if f_script.exists() else ""
            seconds = int(cfg.get("seconds_per_episode", 90) or 90)
            check_beats(proj, e, chars, extras, cards_list, seconds, text)
    if stage in ("upstream",):
        eps = [ep] if ep else range(1, n_eps + 1)
        for e in eps:
            check_upstream(proj, e, chars, strict=True)
    if stage in ("all",):
        for e in range(1, n_eps + 1):
            check_upstream(proj, e, chars, strict=False)
    if stage in ("all", "scene"):
        eps = [ep] if ep else range(1, n_eps + 1)
        for e in eps:
            check_scene_design(proj, chars, e, strict=(stage == "scene"))
    if stage in ("all", "review"):
        eps = [ep] if ep else range(1, n_eps + 1)
        for e in eps:
            check_review(proj, e)

    if stage in ("all",):
        check_decisions(proj)

    blockers = [i for i in issues if i["level"] == "BLOCKER"]
    return (1 if blockers else 0), list(issues)


def main() -> int:
    ap = argparse.ArgumentParser(description="Story Lab 确定性校验器")
    ap.add_argument("slug", help="projects/<slug>")
    ap.add_argument("--stage", default="all",
                    choices=["all", "ideation", "premise", "characters", "relations", "structure",
                             "cards", "script", "shots", "scene", "upstream", "review"])
    ap.add_argument("--episode", type=int, default=None,
                    help="阶段为 cards/script/shots/scene/upstream/review 时必填")
    args = ap.parse_args()

    code, all_issues = validate_project(args.slug, args.stage, args.episode)
    blockers = [i for i in all_issues if i["level"] == "BLOCKER"]
    warns = [i for i in all_issues if i["level"] == "WARN"]
    for i in all_issues:
        print(f"[{i['level']}] {i['rule']} {i['msg']}" + (f"  ← {i['loc']}" if i["loc"] else ""))
    print(f"\n结果: {len(blockers)} blocker, {len(warns)} warn")
    if not blockers:
        print("OK — 无阻断问题" + ("（有警告需知情）" if warns else ""))
    return code


if __name__ == "__main__":
    sys.exit(main())

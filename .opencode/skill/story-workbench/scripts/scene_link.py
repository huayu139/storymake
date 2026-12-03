#!/usr/bin/env python3
"""场景衔接自动建议与安全写入（C27/C28）。

只做“可机械推断”的部分：空间/时间/转场/匹配/重定位/承接物/价值链/观众收益。
relation、relation_note、power_shift 由脚本给出候选，必须由模型或人校正。
--write 只补缺失字段，不覆盖任何已有内容。

用法：
  python scene_link.py <slug> --episode N            # 只读建议
  python scene_link.py <slug> --episode N --write    # 安全写入缺失字段
  python scene_link.py <slug> --episode N --json     # 机器可读建议
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
PROJECTS = ROOT / "projects"

LINK_FIELDS = ("from", "relation", "relation_note", "space", "time",
               "transition", "match", "reorient", "bridge",
               "power_shift", "audience_gain",
               "pov_type", "shared_anchors", "pov_delta",
               "transition_token", "audio_bridge")
BEATS_FIELDS = ("from", "transition", "match", "bridge", "reorient",
                "pov_type", "shared_anchors")

# C31：转场关键词白名单 / 声音桥枚举（docs/scene-relations-best-practices.md 5.7/10 章）
TRANSITION_TOKENS = ("Cut to", "Camera cut to", "Shot Switch", "Camera switching")
AUDIO_BRIDGES = ("j_cut", "l_cut", "continuous", "none")
# pov_type → 推荐转场词；relation/time → 推荐声音桥（候选，由人确认）
POV_TOKEN_HINTS = {
    "whole_to_part": "Camera cut to", "same_pov": "Cut to",
    "other_side": "Cut to", "parallel": "Camera switching",
}
TOKEN_TYPE_HINTS = {  # pov_type 次选（写进建议文案）
    "whole_to_part": "Cut to", "same_pov": "Shot Switch",
    "other_side": "Shot Switch", "parallel": "Camera switching",
}

RELATION_LABELS = {
    "escalation": "升级", "contrast": "对照", "consequence": "因果",
    "reversal": "反转", "reveal": "揭示", "parallel": "平行",
    "aftermath": "余波",
}
POV_TYPE_LABELS = {
    "whole_to_part": "局部视角", "same_pov": "同一视角",
    "other_side": "对立侧视角", "parallel": "平行视角",
}
POV_LEVELS = ("macro", "micro", "medium")
POV_LEVEL_LABELS = {"macro": "宏观格局", "micro": "局部点位", "medium": "中景"}
SPACE_LABELS = {
    "same": "同一空间", "adjacent": "相邻空间", "inside": "深入内侧",
    "opposite": "对立空间", "elsewhere": "另一地点",
}
TIME_LABELS = {
    "continuous": "紧接", "immediate": "随即", "later": "稍后",
    "parallel": "同时", "flashback": "闪回",
}
REORIENT_LABELS = {
    "same_side": "同侧重定位", "opposite_side": "异侧重定位", "new_axis": "新轴线",
}
HARD_CUT_MATCHES = {"hard_cut", "contrast_cut", "smash_cut", "cross_cut"}

# 时段是通用时间词，不含任何故事实体
TIME_OF_DAY = ("凌晨", "清晨", "早晨", "上午", "中午", "下午", "傍晚", "黄昏", "夜", "深夜")
TIME_INDEX = {w: i for i, w in enumerate(TIME_OF_DAY)}

STOP_BIGRAMS = {
    "一个", "什么", "这个", "那个", "自己", "已经", "还是", "就是", "没有",
    "不是", "他们", "我们", "你们", "可以", "因为", "所以", "但是", "然后",
    "时候", "现在", "这样", "那样", "知道", "看着", "起来", "出来", "下来",
}


def load_yaml(path: Path):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None


def load_chars(proj: Path) -> dict[str, dict]:
    chars: dict[str, dict] = {}
    for folder in ("characters",):
        d = proj / "bible" / folder
        if not d.is_dir():
            continue
        for f in sorted(d.glob("*.yaml")):
            data = load_yaml(f)
            if isinstance(data, dict):
                cid = str(data.get("id") or f.stem)
                chars[cid] = data
    extras = load_yaml(proj / "bible" / "extras.yaml")
    if isinstance(extras, list):
        for e in extras:
            if isinstance(e, dict):
                cid = str(e.get("id") or "")
                if cid:
                    chars[cid] = e
    elif isinstance(extras, dict):
        for cid, e in extras.items():
            if isinstance(e, dict):
                chars[str(cid)] = e
    return chars


def clean(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def norm_loc(text) -> str:
    s = re.sub(r"[（(].*?[)）]", "", str(text or ""))
    return re.sub(r"[\s·,，、/→\-—:：]+", "", s)


def bigrams(text: str) -> set[str]:
    s = re.sub(r"[\s\W_]+", "", text or "")
    return {s[i:i + 2] for i in range(len(s) - 1) if s[i:i + 2] not in STOP_BIGRAMS}


def share_bigram(a: str, b: str) -> bool:
    return bool(bigrams(a) & bigrams(b))


def prop_names(card: dict) -> list[str]:
    props = card.get("props") if isinstance(card.get("props"), list) else []
    out: list[str] = []
    for p in props:
        if isinstance(p, dict):
            out.append(str(p.get("name") or p.get("id") or ""))
    return [x for x in out if x]


def prop_pool(card: dict) -> str:
    props = card.get("props") if isinstance(card.get("props"), list) else []
    return " ".join(
        f"{p.get('id', '')} {p.get('name', '')} {p.get('state', '')}"
        for p in props if isinstance(p, dict)
    )


def cast_name(card: dict, chars: dict[str, dict]) -> str:
    for cid in card.get("cast") or []:
        c = chars.get(str(cid)) or {}
        name = clean(c.get("name"))
        if name:
            return name
    return ""


def infer_space(prev: dict, cur: dict) -> str:
    pref, cref = str(prev.get("scene_ref") or ""), str(cur.get("scene_ref") or "")
    pl, cl = norm_loc(prev.get("location")), norm_loc(cur.get("location"))
    if pref and pref == cref:
        return "same" if (not pl or pl == cl) else "adjacent"
    if pl and cl:
        if pl == cl:
            return "same"
        if pl in cl or cl in pl:
            return "inside" if len(cl) > len(pl) else "adjacent"
        if share_bigram(pl, cl):
            return "adjacent"
    return "elsewhere"


def time_index(text) -> int | None:
    s = str(text or "")
    hits = [(TIME_INDEX[w], w) for w in TIME_OF_DAY if w in s]
    if not hits:
        return None
    return max(hits)[0]


def infer_time(prev: dict, cur: dict, space: str) -> str:
    if "紧接" in str(cur.get("time") or ""):
        return "continuous"
    if "闪回" in str(cur.get("time") or ""):
        return "flashback"
    pi, ci = time_index(prev.get("time")), time_index(cur.get("time"))
    if pi is not None and ci is not None:
        if ci == pi:
            return "continuous"
        if ci > pi:
            return "later"
        return "flashback" if "回忆" in str(cur.get("time") or "") else "later"
    return "continuous" if space in ("same", "adjacent", "inside") else "later"


def infer_relation(prev: dict, cur: dict, space: str, tm: str) -> str:
    if space == "opposite":
        return "contrast"
    if tm in ("later", "flashback"):
        return "consequence"
    if str(prev.get("value_after") or "") == str(cur.get("value_before") or ""):
        return "escalation"
    return "consequence"


def infer_match(space: str, relation: str) -> str:
    if relation == "parallel":
        return "cross_cut"
    if relation == "contrast":
        return "graphic_match" if space == "opposite" else "contrast_cut"
    if relation == "reversal":
        return "smash_cut"
    return "hard_cut"


def infer_reorient(space: str) -> str:
    if space in ("same", "adjacent", "inside"):
        return "same_side"
    if space == "opposite":
        return "opposite_side"
    return "new_axis"


def infer_bridge(prev: dict, cur: dict) -> str:
    prev_names, cur_names = prop_names(prev), prop_names(cur)
    for a in prev_names:
        for b in cur_names:
            if a == b or share_bigram(a, b):
                return f"{a}从上一场带进本场"
    prev_frag = clean(prev.get("exit_image") or prev.get("scene_description"))[:18]
    cur_frag = clean(cur.get("entry_image") or cur.get("scene_description"))[:18]
    if prev_frag and cur_frag:
        return f"{prev_frag}；{cur_frag}"
    if prev_frag:
        return prev_frag
    if cur_frag:
        return cur_frag
    return "同一股压力延续到本场"


def infer_power(prev: dict, cur: dict, chars: dict[str, dict]) -> str:
    name = cast_name(cur, chars) or cast_name(prev, chars) or "在场角色"
    before = clean(prev.get("power_after") or prev.get("value_after")) or "上一场局面"
    after = clean(cur.get("power_after") or cur.get("value_after")) or "本场局面"
    return f"{name}把「{before}」推到「{after}」"


def infer_audience(cur: dict) -> str:
    info = cur.get("information_delta") if isinstance(cur.get("information_delta"), dict) else {}
    text = clean(info.get("audience") or cur.get("turn"))
    if not text:
        return "观众看到两场之间的压力继续加码"
    return text if "观众" in text else f"观众{text}"


def infer_note(prev: dict, cur: dict, relation: str) -> str:
    label = RELATION_LABELS.get(relation, relation)
    prev_conf = prev.get("conflict") if isinstance(prev.get("conflict"), dict) else {}
    cur_conf = cur.get("conflict") if isinstance(cur.get("conflict"), dict) else {}
    prev_hint = clean(prev.get("scene_question") or prev_conf.get("want")
                      or prev.get("scene_description"))[:26] or "上一场局面"
    cur_hint = clean(cur.get("scene_question") or cur_conf.get("want")
                     or cur.get("scene_description"))[:26] or "本场局面"
    return f"{label}——上一场「{prev_hint}」；本场「{cur_hint}」接着落到这一侧"


def infer_pov_level(card: dict) -> str:
    """视角层级候选：全景/远景=宏观格局，特写/近景=局部点位，其余=中景。"""
    sz = norm_loc(card.get("shot_size"))
    if sz in ("全景", "远景", "大远景"):
        return "macro"
    if sz in ("特写", "大特写", "近景"):
        return "micro"
    return "medium"


def infer_pov_note(card: dict, chars: dict[str, dict]) -> str:
    """pov_note 候选：谁在看、看哪一侧、看什么层级（由人校正）。"""
    cid = str(card.get("pov") or "")
    nm = clean((chars.get(cid) or {}).get("name")) or (cid or "摄影机")
    hint = clean(card.get("scene_question") or card.get("scene_description"))[:24]
    return f"{nm}视角：{hint or '本场正在发生什么'}"


def infer_pov_type(prev: dict, cur: dict, space: str, tm: str) -> str:
    """视角关系候选：平行/对立侧/整体→局部/同视角顺延（由人校正）。"""
    if tm == "parallel":
        return "parallel"
    if space == "inside":
        return "whole_to_part"
    if space == "opposite":
        return "other_side"
    pp, cp = str(prev.get("pov") or ""), str(cur.get("pov") or "")
    if pp and pp == cp:
        return "same_pov"
    return "whole_to_part" if space == "adjacent" else "same_pov"


def anchor_pool(card: dict, tail_key: str) -> str:
    """C29-anchor 校验同款证据池：场景描述 + 道具文本 + 出场/退场帧（与 validate.py 对齐）。"""
    return " ".join([
        clean(card.get("scene_description")),
        prop_pool(card),
        clean(card.get(tail_key)),
    ])


def infer_shared_anchors(prev: dict, cur: dict, chars: dict[str, dict]) -> list[str]:
    """共享锚点候选（证据型）：只保留能同时落到两场描述/道具池的锚点。

    口径与 validate.py C29-anchor 一致（双向 2-gram ≥1）：
    优先级：两场同名/同形道具 > 同时段词 > 同一在场人物名（须两场文字里都出现）；
    仍不足时从上一场/本场描述与退场帧/出场帧里截短语找两场共有的。只是候选，由人校正。
    """
    prev_pool = anchor_pool(prev, "exit_image")
    cur_pool = anchor_pool(cur, "entry_image")
    out: list[str] = []
    seen: set[str] = set()

    def hit(cand: str) -> bool:
        return bool(cand) and cand not in seen \
            and share_bigram(cand, prev_pool) and share_bigram(cand, cur_pool)

    for a in prop_names(prev) + prop_names(cur):
        if hit(a):
            seen.add(a)
            out.append(a)
    pt, ct = time_index(prev.get("time")), time_index(cur.get("time"))
    if pt is not None and pt == ct:
        w = next((w for w in TIME_OF_DAY if w in str(prev.get("time") or "")), "")
        if hit(w):
            seen.add(w)
            out.append(w)
    shared_cast = sorted({str(x) for x in (prev.get("cast") or [])}
                         & {str(x) for x in (cur.get("cast") or [])})
    for cid in shared_cast:
        nm = clean((chars.get(cid) or {}).get("name")) or cid
        if hit(nm):
            seen.add(nm)
            out.append(nm)
    if len(out) < 2:
        for side, tail in ((prev, "exit_image"), (cur, "entry_image")):
            if len(out) >= 2:
                break
            frag = clean(side.get("scene_description")) + " " + clean(side.get(tail))
            for part in re.split(r"[，。；：、！？\s（）()「」]+", frag):
                part = part.strip()
                if 2 <= len(part) <= 12 and hit(part):
                    seen.add(part)
                    out.append(part)
                if len(out) >= 4:
                    break
    return out[:4]


def infer_pov_delta(cur: dict) -> str:
    """pov_delta 候选：本场视角多看到的具体事实（由人校正）。

    只从 C29-delta 校验池（出场帧/场景描述，描述也在池内）取材，
    保证候选必然能落到本场描述（2-gram 重叠 ≥1）；turn 等不在池内的字段不作来源。
    """
    frag = clean(cur.get("entry_image"))
    if not frag:
        src = clean(cur.get("scene_description"))
        m = re.search(r"^(.{8,40}?)[，。；]", src)
        frag = m.group(1) if m else src[:30]
    return f"本场视角多看到：{frag or '本场新出现的人物/细节'}"


def infer_transition_token(pov_type: str) -> str:
    """转场词候选：按视角关系映射四词白名单（由人确认；C31 白名单）。"""
    return POV_TOKEN_HINTS.get(pov_type, "Cut to")


def infer_audio_bridge(link: dict) -> str:
    """声音桥候选：平行用 j_cut 缝合，对照允许 none（刻意硬切），其余 continuous。"""
    pvt = str(link.get("pov_type") or "")
    rel = str(link.get("relation") or "")
    tm = str(link.get("time") or "")
    if pvt == "parallel" or rel == "parallel" or tm == "parallel":
        return "j_cut"
    if rel == "contrast":
        return "none"
    return "continuous"


def build_link(prev: dict, cur: dict, chars: dict[str, dict]) -> dict:
    space = infer_space(prev, cur)
    tm = infer_time(prev, cur, space)
    relation = infer_relation(prev, cur, space, tm)
    match = infer_match(space, relation)
    transition = "硬切" if match in HARD_CUT_MATCHES else "硬切"
    link = {
        "from": str(prev.get("scene_id") or ""),
        "relation": relation,
        "relation_note": infer_note(prev, cur, relation),
        "space": space,
        "time": tm,
        "transition": transition,
        "match": match,
        "reorient": infer_reorient(space),
        "bridge": infer_bridge(prev, cur),
        "power_shift": infer_power(prev, cur, chars),
        "audience_gain": infer_audience(cur),
        "pov_type": infer_pov_type(prev, cur, space, tm),
        "shared_anchors": infer_shared_anchors(prev, cur, chars),
        "pov_delta": infer_pov_delta(cur),
    }
    link["transition_token"] = infer_transition_token(str(link["pov_type"]))
    link["audio_bridge"] = infer_audio_bridge(link)
    return link


def yaml_scalar(value) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def yaml_value(value) -> str:
    """列表写为 flow list（shared_anchors），其余写为引号标量。"""
    if isinstance(value, list):
        return "[" + ", ".join(json.dumps(str(x), ensure_ascii=False) for x in value) + "]"
    return json.dumps(str(value), ensure_ascii=False)


def scene_blocks(text: str) -> list[dict]:
    ms = list(re.finditer(r"^([ \t]*)-[ \t]+scene_id:[ \t]*([^\s#]+)", text, re.M))
    out: list[dict] = []
    for i, m in enumerate(ms):
        start = m.start()
        end = ms[i + 1].start() if i + 1 < len(ms) else len(text)
        out.append({
            "start": start, "end": end, "sid": m.group(2),
            "key_indent": m.group(1) + "  ",
        })
    return out


def insert_link_into_block(block: str, link: dict, key_indent: str) -> str:
    sub = key_indent + "  "
    lines = [f"{key_indent}scene_link:"]
    for k in LINK_FIELDS:
        lines.append(f"{sub}{k}: {yaml_value(link.get(k, ''))}")
    return block.rstrip() + "\n" + "\n".join(lines) + "\n\n"


def patch_link_in_block(block: str, link: dict) -> str:
    m = re.search(r"^([ \t]*)scene_link:[ \t]*\n", block, re.M)
    if not m:
        return insert_link_into_block(block, link, "  ")
    base_indent = m.group(1)
    sub_indent = base_indent + "  "
    after = block[m.end():]
    nm = re.match(r"^([ \t]+)\w+:", after)
    if nm:
        sub_indent = nm.group(1)
    existing = set(re.findall(rf"^{re.escape(sub_indent)}([A-Za-z_]+):", after, re.M))
    add = [f"{sub_indent}{k}: {yaml_value(link.get(k, ''))}"
           for k in LINK_FIELDS if k not in existing]
    if not add:
        return block
    return block[:m.end()] + "\n".join(add) + "\n" + block[m.end():]


def patch_pov_in_block(block: str, card: dict, chars: dict[str, dict]) -> str:
    """在 pov: 行后补缺失的 pov_level / pov_note（只补缺失，不覆盖已有内容）。"""
    if re.search(r"^[ \t]*pov_level:", block, re.M):
        return block
    m = re.search(r"^([ \t]*)pov:[^\n]*\n", block, re.M)
    if not m:
        m = re.search(r"^[ \t]*-[ \t]+scene_id:[^\n]*\n", block, re.M)
        if not m:
            return block
    indent = m.group(1)
    add = [
        f"{indent}pov_level: {infer_pov_level(card)}",
        f"{indent}pov_note: {yaml_scalar(infer_pov_note(card, chars))}",
    ]
    return block[:m.end()] + "\n".join(add) + "\n" + block[m.end():]


def write_cards(text: str, cards: list, links: list, chars: dict[str, dict] | None = None) -> str:
    blocks = scene_blocks(text)
    for i in reversed(range(len(blocks))):
        b = blocks[i]
        block = text[b["start"]:b["end"]]
        if i > 0:
            link = links[i] if i < len(links) else None
            if link:
                if re.search(r"^[ \t]*scene_link:[ \t]*$", block, re.M):
                    block = patch_link_in_block(block, link)
                else:
                    block = insert_link_into_block(block, link, b["key_indent"])
        if chars is not None:
            card = cards[i] if i < len(cards) and isinstance(cards[i], dict) else {}
            block = patch_pov_in_block(block, card, chars)
        text = text[:b["start"]] + block + text[b["end"]:]
    return text


def write_beats(text: str, links: list) -> str:
    if not text:
        return text
    blocks = scene_blocks(text)
    for i in reversed(range(len(blocks))):
        b = blocks[i]
        if i == 0:
            continue
        link = links[i] if i < len(links) else None
        if not link:
            continue
        projected = {k: link.get(k, "") for k in BEATS_FIELDS}
        block = text[b["start"]:b["end"]]
        if re.search(r"^[ \t]*scene_link:[ \t]*$", block, re.M):
            block = patch_link_in_block(block, projected)
        else:
            lines = [f"{b['key_indent']}scene_link:"]
            sub = b["key_indent"] + "  "
            for k in BEATS_FIELDS:
                lines.append(f"{sub}{k}: {yaml_value(projected[k])}")
            block = block.rstrip() + "\n" + "\n".join(lines) + "\n\n"
        text = text[:b["start"]] + block + text[b["end"]:]
    return text


def link_line(prev: dict, link: dict) -> str:
    rel = link.get("relation", "")
    label = RELATION_LABELS.get(rel, rel)
    note = clean(link.get("relation_note"))
    rel_text = note if note.startswith(label) else f"{label}——{note}"
    pov_label = POV_TYPE_LABELS.get(link.get("pov_type", ""), link.get("pov_type", ""))
    anchors = link.get("shared_anchors") if isinstance(link.get("shared_anchors"), list) else []
    pov_text = f"{pov_label}——{link.get('pov_delta', '')}"
    if anchors:
        pov_text += f"（共享锚点：{'；'.join(str(a) for a in anchors)}）"
    return (
        f"【场接】上承：{link.get('from', '')} {clean(prev.get('location'))} "
        f"｜ 关系：{rel_text} "
        f"｜ 空间：{SPACE_LABELS.get(link.get('space', ''), link.get('space', ''))} "
        f"｜ 时间：{TIME_LABELS.get(link.get('time', ''), link.get('time', ''))} "
        f"｜ 转场：{link.get('transition', '')} "
        f"｜ 转场词：{link.get('transition_token', '')} "
        f"｜ 声桥：{link.get('audio_bridge', '')} "
        f"｜ 承接：{link.get('bridge', '')} "
        f"｜ 重定位：{REORIENT_LABELS.get(link.get('reorient', ''), link.get('reorient', ''))} "
        f"｜ 权力：{link.get('power_shift', '')} "
        f"｜ 视角关系：{pov_text}"
    )


def view_line(card: dict, chars: dict[str, dict]) -> str:
    """【视角】行：视角人物 ｜ 层级 ｜ 本场多看到什么。"""
    cid = str(card.get("pov") or "")
    nm = clean((chars.get(cid) or {}).get("name")) or (cid or "摄影机")
    lv = POV_LEVEL_LABELS.get(str(card.get("pov_level") or ""), "")
    note = clean(card.get("pov_note")) or infer_pov_note(card, chars)
    return f"【视角】{nm} ｜ {lv} ｜ {note}"


def opening_line(cards: list) -> str:
    first = cards[0] if cards else {}
    nxt = cards[1] if len(cards) > 1 else {}
    here = clean(first.get("location")) or "本集开场空间"
    there = clean(nxt.get("location")) or "下一场空间"
    return f"【场接】开篇：先把本集的宏观格局摆在{here}；下一场顺着同一股压力推进到{there}。"


def write_script(text: str, cards: list, links: list, chars: dict[str, dict] | None = None) -> str:
    if not text.strip():
        return text
    chars = chars or {}
    parts = re.split(r"(?m)^(?=## 场景 )", text)
    out: list[str] = []
    scene_i = -1
    for part in parts:
        if not part.lstrip().startswith("## 场景 "):
            out.append(part)
            continue
        scene_i += 1
        card = cards[scene_i] if scene_i < len(cards) and isinstance(cards[scene_i], dict) else {}
        if "【场接】" in part:
            # 已有【场接】：补缺失的【视角】行与「视角关系」段（第一场场接是开篇行，不加段）
            if "【视角】" not in part:
                vl = view_line(card, chars)
                m = re.search(r"(?m)^【场接】", part)
                if m:
                    part = part[:m.start()] + vl + "\n" + part[m.start():]
            else:
                # 已有【视角】行但缺层级段（旧版格式「人物 ｜ ｜ 注」）→ 按卡片视角声明补齐
                if re.search(r"(?m)^【视角】[^｜\n]*｜[ \t]*｜", part):
                    part = re.sub(r"(?m)^【视角】[^\n]*",
                                  lambda mm: view_line(card, chars), part, count=1)
            if "视角关系" not in part and scene_i > 0:
                link = links[scene_i] if scene_i < len(links) else None
                if link:
                    pov_label = POV_TYPE_LABELS.get(link.get("pov_type", ""), "")
                    anchors = link.get("shared_anchors") if isinstance(link.get("shared_anchors"), list) else []
                    seg = f"{pov_label}——{link.get('pov_delta', '')}"
                    if anchors:
                        seg += f"（共享锚点：{'；'.join(str(a) for a in anchors)}）"
                    part = re.sub(r"(?m)^【场接】[^\n]*",
                                  lambda mm, s=seg: mm.group(0) + " ｜ 视角关系：" + s,
                                  part, count=1)
            if scene_i > 0 and "转场词" not in part:
                # C31 投影：把转场关键词与声音桥补进已有【场接】行
                link = links[scene_i] if scene_i < len(links) else None
                if link:
                    seg = (f" ｜ 转场词：{link.get('transition_token', '')}"
                           f" ｜ 声桥：{link.get('audio_bridge', '')}")
                    part = re.sub(r"(?m)^【场接】[^\n]*",
                                  lambda mm, s=seg: mm.group(0) + s,
                                  part, count=1)
            out.append(part)
            continue
        if scene_i == 0:
            line = opening_line(cards)
        else:
            prev = cards[scene_i - 1] if scene_i - 1 < len(cards) else {}
            link = links[scene_i] if scene_i < len(links) else None
            if not link:
                out.append(part)
                continue
            line = link_line(prev, link)
        vl = view_line(card, chars)
        m = re.search(r"(?m)^【调度】", part)
        if not m:
            m = re.search(r"(?m)^【节拍", part)
        if m:
            part = part[:m.start()] + vl + "\n\n" + line + "\n\n" + part[m.start():]
        else:
            part = part.rstrip() + "\n\n" + vl + "\n\n" + line + "\n"
        out.append(part)
    return "".join(out)


def link_status(cards: list, links: list) -> list[dict]:
    """逐场输出建议与缺口，方便模型/人快速校正。"""
    rows = []
    for i, c in enumerate(cards):
        if not isinstance(c, dict):
            continue
        sid = c.get("scene_id")
        missing_pov = [k for k in ("pov_level", "pov_note") if not c.get(k)]
        if i == 0:
            rows.append({"scene_id": sid, "role": "opening",
                         "missing_pov": missing_pov,
                         "suggested_pov_level": infer_pov_level(c),
                         "suggested_pov_note": infer_pov_note(c, {})})
            continue
        existing = c.get("scene_link") if isinstance(c.get("scene_link"), dict) else {}
        missing = [k for k in LINK_FIELDS if k not in existing]
        rows.append({
            "scene_id": sid,
            "role": "linked",
            "missing": missing,
            "missing_pov": missing_pov,
            "suggested_pov_level": infer_pov_level(c),
            "suggested_pov_note": infer_pov_note(c, {}),
            "existing": existing,
            "suggested": links[i],
        })
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description="场景衔接建议与安全写入（C27/C28）")
    ap.add_argument("slug")
    ap.add_argument("--episode", type=int, required=True)
    ap.add_argument("--write", action="store_true", help="把缺失字段写入 cards/beats/script")
    ap.add_argument("--json", action="store_true", help="输出机器可读建议")
    args = ap.parse_args()

    ep_dir = PROJECTS / args.slug / "episodes" / f"e{args.episode:02d}"
    f_cards = ep_dir / "cards.yaml"
    f_beats = ep_dir / "beats.yaml"
    f_script = ep_dir / "script.md"
    cards = load_yaml(f_cards)
    if not isinstance(cards, list) or not cards:
        print(f"错误：{f_cards} 缺场景卡或格式不是数组", file=sys.stderr)
        return 2
    chars = load_chars(PROJECTS / args.slug)

    links: list = [None] * len(cards)
    for i in range(1, len(cards)):
        if isinstance(cards[i - 1], dict) and isinstance(cards[i], dict):
            links[i] = build_link(cards[i - 1], cards[i], chars)

    rows = link_status(cards, links)
    if args.json:
        print(json.dumps({"episode": args.episode, "scenes": rows},
                         ensure_ascii=False, indent=2))
    else:
        print(f"第 {args.episode} 集场景衔接建议（{args.slug}）")
        for row in rows:
            print(f"\n[{row['scene_id']}] "
                  f"缺视角声明：{', '.join(row['missing_pov']) or '无'}"
                  f"（候选 pov_level={row['suggested_pov_level']}，"
                  f"pov_note={row['suggested_pov_note']}）")
            if row["role"] == "opening":
                print("  第一场：不写 scene_link，【场接】用「开篇：」")
                continue
            s = row["suggested"]
            print(f"  缺衔接字段：{', '.join(row['missing']) or '无'}")
            print(f"  关系 {s['relation']} ｜ 空间 {s['space']} ｜ 时间 {s['time']} "
                  f"｜ 转场 {s['transition']} ｜ 匹配 {s['match']} ｜ 重定位 {s['reorient']}")
            print(f"  承接：{s['bridge']}")
            print(f"  权力：{s['power_shift']}")
            print(f"  观众：{s['audience_gain']}")
            print(f"  视角 {s['pov_type']} ｜ 锚点 {'；'.join(s['shared_anchors'])} ｜ 差异 {s['pov_delta']}")
            print(f"  转场词 {s['transition_token']}（四词白名单候选） ｜ "
                  f"声桥 {s['audio_bridge']}（j_cut/l_cut/continuous/none 候选）")
        print("\n注意：relation / relation_note / power_shift / pov_type / shared_anchors / pov_delta "
              "只是候选，写盘前请人工校正。")

    if not args.write:
        return 0

    # 回填视角声明到内存卡片：保证【视角】行与 cards.yaml 写入同一份层级/备注
    # （否则 write_script 先于 cards.yaml 落盘读到的 card 缺 pov_level，【视角】行层级为空）
    for c in cards:
        if isinstance(c, dict) and str(c.get("pov") or "").strip():
            if not str(c.get("pov_level") or "").strip():
                c["pov_level"] = infer_pov_level(c)
            if not str(c.get("pov_note") or "").strip():
                c["pov_note"] = infer_pov_note(c, chars)

    if f_cards.exists():
        text = f_cards.read_text(encoding="utf-8")
        f_cards.write_text(write_cards(text, cards, links, chars), encoding="utf-8")
        print(f"已更新 {f_cards}")
    if f_beats.exists():
        text = f_beats.read_text(encoding="utf-8")
        f_beats.write_text(write_beats(text, links), encoding="utf-8")
        print(f"已更新 {f_beats}")
    if f_script.exists():
        text = f_script.read_text(encoding="utf-8")
        f_script.write_text(write_script(text, cards, links, chars), encoding="utf-8")
        print(f"已更新 {f_script}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

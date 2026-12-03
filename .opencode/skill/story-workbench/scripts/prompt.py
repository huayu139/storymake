#!/usr/bin/env python3
"""场景提示词导出器：把场景卡 + 场景锚点 + 人物形象 + 冲突地理 + 分镜
拼成可直接粘贴的生图 / 生视频 / 场景定格空镜 / 整集多镜头提示词。

用法:
    prompt.py <slug> --episode N [--scene K] [--mode image|video|sequence] [--write]

- image（默认）：场景主提示词 + 每个 coverage_angles 一条「场景定格空镜」提示词。
- video：场景主提示词 + 读取 beats.yaml 的逐镜提示词（站位/动作/台词/镜头理由）。
- sequence：整集多镜头一条提示词（Seedance 语法：shot order + 转场关键词 +
  声音桥 + 主音景 bed + 每镜尾锁定行；见 docs/scene-relations-best-practices.md 第 10.3 节）。
- --scene K 只导出第 K 场（1 起）；缺省导出该集全部场（sequence 忽略）。
- --write 额外写入 episodes/eNN/prompts.md，终端仍打印。

拼装顺序（靠前权重高，按各家官方公式收敛）:
    [主体] 人物形象四件套 + [场景] 锚点空间基因 + 色板/光线
    + [冲突地理] 我方/对立面/分界/纵深/色撞 + [调度] 站位/走位/距离/权力几何
    + [冲突载体] + [首帧/翻转帧/尾帧] + [镜头] 景别机位竖屏 + [一致性锁]
    + [镜头意图] + [动作] visual_beats + [风格] + [约束] + [负向]

[一致性锁]（防漂移，见 docs/scene-relations-best-practices.md 第 6/9 章）:
    scene_link.shared_anchors 逐字复用 + 上一场 exit_image 帧间交接
    + 必须不变项（身份/服装/空间基因/道具外观/轴线）+ 禁止出现清单
    + [末帧] 首尾帧钳制；链式场（同场景树根+时间连续）升级为链式锁：
    [交接] 首帧=上场末帧 + [变化] 只写变化 + [固定] 正文去重。
    每条提示词独立可执行，不依赖"上一镜"。

红线: must_not_happen / must_not_know / hidden 是创作边界，结构性排除，
      永不进入提示词（C4 面向人读，本脚本负责机器侧不漏）。

退出码: 0 = 导出完成；1 = 用法/项目错误。
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

# 本脚本位于 .opencode/skill/story-workbench/scripts/prompt.py
ROOT = Path(__file__).resolve().parents[4]

# C31：转场关键词白名单 / 声音桥枚举（docs/scene-relations-best-practices.md 5.7/10 章）
TRANSITION_TOKENS = ("Cut to", "Camera cut to", "Shot Switch", "Camera switching")
AUDIO_BRIDGES = ("j_cut", "l_cut", "continuous", "none")
AUDIO_TOKENS = {
    "j_cut": "audio precedes visual：下一镜声音先入本镜画面",
    "l_cut": "sound bridge; voice carries over：本镜声音延续到下一镜",
    "continuous": "ambient audio continues seamlessly across cut：环境音跨切点无缝延续",
    "none": "声音在此硬切（断裂是表达）",
}
# pov_type → 推荐转场词（scene_link.transition_token 的候选映射）
POV_TOKEN_HINTS = {
    "whole_to_part": "Camera cut to", "same_pov": "Cut to",
    "other_side": "Cut to", "parallel": "Camera switching",
}
# dramatic_function → 整段多镜头单一职责（establish/advance/close-up/resolve 四选一）
SEQ_FUNCTION = {
    "establish": "establish", "hook": "establish",
    "pressure": "advance", "counter": "advance", "turn": "advance", "reveal": "advance",
    "reaction": "resolve", "payoff": "resolve", "aftermath": "resolve",
    "cliffhanger": "resolve",
}

# 固定负向词（可观察原则的反面：模糊词、畸形、乱码文字一律不要）
NEGATIVE = (
    "模糊词堆砌，氛围感，高级感，唯美，电影感，畸形，多余手指，"
    "多余肢体，扭曲面部，乱码文字，水印，logo，字幕，低质量，过曝"
)

# 保持项：跨镜头一致性约束（正面表达，不写"不要"以外的否定指令）
KEEP = (
    "保持人物五官与服装与参考一致，不新增画面人物，画面内不出现文字与字幕，"
    "竖屏构图，主体居中偏上，背景纵深可见"
)

# 场景定格空镜：无人/远景剪影，保留空间与冲突地理
PLATE_KEEP = (
    "保持场景空间结构、材质与色板一致，主要人物不入画，背景人流只作远景剪影，"
    "画面内不出现文字与字幕，竖屏构图，背景纵深可见"
)
PLATE_NEGATIVE = NEGATIVE + "，近景人物，正脸，人物特写，人群占满画面"


# ---------------------------------------------------------------- 基础工具
def read_yaml(path: Path) -> dict | list | None:
    if not path.exists():
        return None
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — 解析失败交由调用方按缺失处理
        return None


def load_scenes(proj: Path) -> dict[str, dict]:
    data = read_yaml(proj / "bible/scenes.yaml")
    out: dict[str, dict] = {}
    if isinstance(data, dict):
        for s in data.get("scenes") or []:
            if isinstance(s, dict) and s.get("id"):
                out[str(s["id"])] = s
    return out


def load_chars(proj: Path) -> dict[str, dict]:
    """人物形象四件套：persona/appearance/wardrobe/signature。"""
    out: dict[str, dict] = {}
    d = proj / "bible/characters"
    if not d.exists():
        return out
    for f in sorted(d.glob("*.yaml")):
        data = read_yaml(f)
        if isinstance(data, dict) and data.get("id"):
            out[str(data["id"])] = data
    return out


def load_beats_scenes(proj: Path, ep: int) -> dict[str, dict]:
    """beats.yaml → {scene_id: scene}，供 video 模式逐镜导出。"""
    data = read_yaml(proj / f"episodes/e{ep:02d}/beats.yaml")
    out: dict[str, dict] = {}
    if isinstance(data, dict):
        for sc in data.get("scenes") or []:
            if isinstance(sc, dict) and sc.get("scene_id"):
                out[str(sc["scene_id"])] = sc
    return out


def load_props_looks(proj: Path) -> dict[str, str]:
    """bible/props.yaml → {prop_id: 外观锚点}；缺失 look 时回退为名称。"""
    data = read_yaml(proj / "bible/props.yaml")
    out: dict[str, str] = {}
    if isinstance(data, dict):
        for p in data.get("props") or []:
            if isinstance(p, dict) and p.get("id"):
                look = _txt(p.get("look")) or _txt(p.get("name"))
                out[str(p["id"])] = look
    return out


def scene_root(sid: str, scenes: dict[str, dict]) -> str:
    """场景树：沿 parent 上溯到根节点 id（无 parent 即自身）。"""
    cur = sid
    seen: set[str] = set()
    while cur and cur in scenes and cur not in seen:
        seen.add(cur)
        pa = _txt((scenes.get(cur) or {}).get("parent"))
        if not pa or pa not in scenes:
            break
        cur = pa
    return cur


def chain_flags(cards: list[dict], scenes: dict[str, dict]) -> list[bool]:
    """链式判定（第 9 章决策树）：同 scene_tree 根 + 时间连续/随即 + 非平行 → 一条链。

    换根（地点切换）或平行交叉 → 链重置，本场作为新 OPENING。
    """
    flags: list[bool] = []
    for i, card in enumerate(cards):
        if i == 0 or not isinstance(card, dict) or not isinstance(cards[i - 1], dict):
            flags.append(False)
            continue
        prev = cards[i - 1]
        link = card.get("scene_link") if isinstance(card.get("scene_link"), dict) else {}
        pvt = _txt(link.get("pov_type"))
        tm = _txt(link.get("time")) or "continuous"
        p_ref, c_ref = _txt(prev.get("scene_ref")), _txt(card.get("scene_ref"))
        same = bool(p_ref and c_ref and scene_root(p_ref, scenes) == scene_root(c_ref, scenes))
        flags.append(bool(same and pvt != "parallel" and tm in ("continuous", "immediate")))
    return flags


def continuity_lock_lines(card: dict, prev_card: dict | None,
                          prop_looks: dict[str, str] | None = None,
                          chained: bool = False) -> list[str]:
    """[一致性锁]：共享锚点逐字复用 + 上一场末帧交接 + 必须不变项 + 首尾帧钳制。

    规则见 docs/scene-relations-best-practices.md 第 6/9 章：
    锚点逐字复用、帧间交接、提示词独立可执行；
    链式场（chained=True）按第 9.2 节「链式锁」结构输出：[交接]+[变化]+[固定]+[末帧]，
    正文只写变化，共享内容不再在正文重述（由锁逐字携带）。
    """
    link = card.get("scene_link") if isinstance(card.get("scene_link"), dict) else {}
    anchors = [str(a).strip() for a in (link.get("shared_anchors") or [])
               if str(a).strip()]
    prop_looks = prop_looks or {}
    prop_parts = []
    for p in card.get("props") or []:
        if isinstance(p, dict) and _txt(p.get("id")):
            pid = _txt(p.get("id"))
            prop_parts.append(f"{_txt(p.get('name')) or pid}：{prop_looks.get(pid, '外观见锚点库')}")
    handoff = _txt((prev_card or {}).get("exit_image"))
    lines = ["[一致性锁]"]
    if anchors:
        lines.append("共享锚点（逐字复用，禁止改写）：" + "；".join(anchors))
    if chained and handoff:
        # 规则 A/D：首帧 = 上场末帧（APPROVED 帧起链），正文只写本场相对上场的变化
        lines.append(f"[交接] 首帧 = 上场末帧：{handoff}（逐字；本场从该状态出发，不重新发明）")
        delta = _txt(link.get("pov_delta")) or _txt(card.get("value_after"))
        if delta:
            lines.append(f"[变化] 本场相对上场：{delta}")
    elif handoff:
        lines.append(f"承接上场（上一场结束时：{handoff}），本场从该状态出发，不重新发明")
    if chained:
        # 规则 B：光照行逐字复制；正文已去重，不变项只声明不重述
        fixed = ["人物身份与形象四件套锚点（正文已去重，由锚点逐字携带）",
                 "场景空间基因与固定色板（光照行逐字复用）", "屏幕方向/轴线"]
    else:
        fixed = ["人物身份与形象四件套锚点", "服装",
                 "场景空间基因与固定色板", "屏幕方向/轴线"]
    if prop_parts:
        fixed.append("道具外观与位置关系（" + "；".join(prop_parts) + "）")
    lines.append("必须不变：" + "；".join(fixed))
    lines.append("禁止出现：换脸/换装/换道具/风格切换/新增人物/轴线翻转")
    # 规则 E：首尾帧钳制（可选增强：Kling/Veo/Luma 首尾帧输入）
    exit_img = _txt(card.get("exit_image"))
    if exit_img:
        lines.append(f"[末帧] 本场末帧目标：{exit_img}（下场由此接力 / 首尾帧钳制）")
    return lines


def locked_line(sh: dict, card: dict, chars: dict[str, dict],
                scene_beats: dict | None = None) -> str:
    """逐镜尾「锁定行」：光照｜身份｜位置｜朝向｜屏幕侧——跨镜逐字重复（第 10.3 节规则 4）。"""
    sb = scene_beats or {}
    focus = _txt(sh.get("focus_char"))
    if focus and focus in chars:
        who = _name(focus, chars)
    elif focus in ("ensemble", "environment"):
        who = "群像/环境"
    else:
        who = "；".join(_name(str(c), chars) for c in (card.get("cast") or [])) or _txt(card.get("location"))
    parts = [
        ("光照", _txt(card.get("lighting"))),
        ("身份", who),
        ("位置", _txt(sh.get("blocking"))),
        ("朝向", _txt(sb.get("eyeline"))),
        ("屏幕方向", _txt(sb.get("screen_direction"))),
    ]
    body = "｜".join(f"{k}：{_txt(v) or '—'}" for k, v in parts)
    return f"[锁定] {body}"


def parse_script_scenes(text: str) -> list[dict]:
    """按 '## 场景 N：' 切剧本，取每场的风格标签与对白原句。"""
    parts = re.split(r"^(## 场景 \d+[^\n]*)$", text, flags=re.M)
    out: list[dict] = []
    for i in range(1, len(parts), 2):
        head, body = parts[i], parts[i + 1]
        style = ""
        m = re.search(r"｜ *风格：([^｜\n]*)", head + body)
        if m:
            style = m.group(1).strip()
        # 对白行：形如「名字：台词」（不含【】与括号说明行）
        lines = [ln.strip() for ln in body.splitlines()
                 if re.match(r"^[^【（(【\s][^：]{1,8}：", ln.strip())]
        out.append({"head": head.strip(), "style": style, "lines": lines})
    return out


def _txt(v) -> str:
    return str(v or "").strip()


def _name(cid: str, chars: dict[str, dict]) -> str:
    return str((chars.get(cid) or {}).get("name") or cid)


# ---------------------------------------------------------------- 拼装
def subject_block(cast: list[str], chars: dict[str, dict]) -> str:
    """[主体] 人物形象四件套（同一角色跨镜头复用同一段，防漂移）。"""
    parts = []
    for cid in cast:
        ch = chars.get(cid)
        if not ch:
            parts.append(f"- {cid}（无形象四件套，先补人物卡）")
            continue
        parts.append(
            f"- {ch.get('name', cid)}：{ch.get('appearance', '')}；"
            f"穿着 {ch.get('wardrobe', '')}；习惯动作 {ch.get('signature', '')}"
        )
    return "\n".join(parts) if parts else "- （本场无 cast）"


def scene_block(card: dict, anchor: dict | None) -> str:
    """[场景] 锚点空间基因在前，本场色板/光线差异在后。"""
    if not anchor:
        return f"场景：{card.get('location', '')}（无锚点，仅本场描述）"
    palette = str(card.get("palette") or "")
    core = "、".join(str(x) for x in (anchor.get("palette_core") or []))
    return (
        f"空间：{anchor.get('space', '')}\n"
        f"固定色板：{core}；本场色调：{palette}\n"
        f"光线：{card.get('lighting', '')}（基调 {anchor.get('lighting_anchor', '')}）\n"
        f"环境音参考：{anchor.get('ambience', '')}"
    )


def geography_block(card: dict) -> list[str]:
    """[冲突地理]：同一空间里对立面的格局，而不是环境形容词。"""
    g = card.get("conflict_geography")
    if not isinstance(g, dict):
        return []
    rows = [
        ("我方阵地", g.get("own_side")),
        ("对立面", g.get("other_side")),
        ("分界物", g.get("divider")),
        ("纵深", g.get("depth")),
        ("色彩对撞", g.get("color_split")),
    ]
    if not any(_txt(v) for _, v in rows):
        return []
    lines = ["[冲突地理]"]
    lines.extend(f"{k}：{_txt(v)}" for k, v in rows if _txt(v))
    return lines


def staging_block(card: dict) -> list[str]:
    st = card.get("staging")
    if not isinstance(st, dict):
        return []
    rows = [
        ("空间轴", st.get("axis")),
        ("起始站位", st.get("start_positions")),
        ("走位", st.get("movement")),
        ("距离变化", st.get("distance_curve")),
        ("权力几何", st.get("power_geometry")),
    ]
    if not any(_txt(v) for _, v in rows):
        return []
    lines = ["[调度]"]
    lines.extend(f"{k}：{_txt(v)}" for k, v in rows if _txt(v))
    return lines


def frame_block(card: dict) -> list[str]:
    rows = [
        ("进场首帧", card.get("entry_image")),
        ("翻转帧", card.get("turning_image")),
        ("离场尾帧", card.get("exit_image")),
    ]
    if not any(_txt(v) for _, v in rows):
        return []
    lines = ["[首帧/翻转帧/尾帧]"]
    lines.extend(f"- {k}：{_txt(v)}" for k, v in rows if _txt(v))
    return lines


def camera_plan_block(card: dict, chars: dict[str, dict]) -> list[str]:
    cp = card.get("camera_plan")
    if not isinstance(cp, dict):
        return []
    lines = ["[镜头意图]"]
    if _txt(cp.get("strategy")):
        lines.append(f"总策略：{_txt(cp.get('strategy'))}")
    prog = cp.get("progression")
    if isinstance(prog, list) and prog:
        lines.append("景别推进：" + " → ".join(str(x) for x in prog))
    ps = cp.get("power_shot")
    if isinstance(ps, dict) and ps:
        subj = _txt(ps.get("subject"))
        subj_name = _name(subj, chars) if subj else ""
        lines.append(
            f"权力镜头：第 {ps.get('beat', '?')} 拍 · {_txt(ps.get('shot_size'))} · "
            f"{_txt(ps.get('angle'))} · {subj_name or '环境/群像'}；"
            f"理由：{_txt(ps.get('why'))}"
        )
    if _txt(cp.get("angle_logic")):
        lines.append(f"角度逻辑：{_txt(cp.get('angle_logic'))}")
    return lines if len(lines) > 1 else []


def build_scene_prompt(card: dict, anchor: dict | None, chars: dict[str, dict],
                       style: str, mode: str, prev_card: dict | None = None,
                       prop_looks: dict[str, str] | None = None,
                       chained: bool = False) -> str:
    """按官方公式顺序拼一条完整场景提示词。

    chained=True（第 9 章链式场）：正文只写变化——[主体]/[场景] 锚点块去重，
    由一致性锁逐字携带；光照行逐字保留（规则 B）。
    """
    sid = card.get("scene_id", "?")
    lines: list[str] = []
    lines.append(f"### {sid} · {card.get('location', '')}（{card.get('time', '')}）")
    lines.append("")
    if chained:
        lines.append("[链式场] 本场与上一场同属一条镜头链：正文只写变化，锚点与光照由一致性锁逐字携带")
        lines.append("")
        lines.append("[光照]（逐字复用，与上场同一场景链）")
        amb = _txt((anchor or {}).get("lighting_anchor"))
        lines.append(_txt(card.get("lighting")) + (f"（基调 {amb}）" if amb else ""))
        lines.append("")
    else:
        lines.append("[主体]")
        lines.append(subject_block([str(c) for c in (card.get("cast") or [])], chars))
        lines.append("")
        lines.append("[场景]")
        lines.append(scene_block(card, anchor))
        lines.append("")
    for block in (geography_block(card), staging_block(card)):
        if block:
            lines.extend(block)
            lines.append("")
    carrier = _txt(card.get("conflict_carrier"))
    if carrier:
        lines.append("[冲突载体]")
        lines.append(carrier)
        lines.append("")
    if not chained:
        frames = frame_block(card)
        if frames:
            lines.extend(frames)
            lines.append("")
    lines.append("[镜头]")
    lines.append(
        f"{card.get('shot_size', '')}，机位：{card.get('camera', '')}，"
        f"9:16 竖屏，{anchor.get('vertical', '') if anchor else '主体居中'}"
    )
    lines.append("")
    cam = camera_plan_block(card, chars)
    if cam:
        lines.extend(cam)
        lines.append("")
    lines.extend(continuity_lock_lines(card, prev_card, prop_looks, chained=chained))
    lines.append("")
    if mode == "video":
        beats = [str(b) for b in (card.get("visual_beats") or [])]
        if beats:
            lines.append("[动作]（一镜一动作，按节拍分段生成）")
            lines.extend(f"- {b}" for b in beats)
            lines.append("")
        lines.append("[声音]（音画同步）")
        amb = anchor.get("ambience", "") if anchor else ""
        lines.append(f"环境音：{amb}；对白见剧本原句，无背景音乐")
        lines.append("")
    lines.append("[风格]")
    lines.append(style or "写实纪录质感")
    lines.append("")
    lines.append("[约束/保持项]")
    lines.append(KEEP)
    lines.append("")
    lines.append("[负向词]")
    lines.append(NEGATIVE)
    return "\n".join(lines)


def build_coverage_plates(card: dict) -> str:
    """每个 coverage_angles → 一条「场景定格空镜」提示词（含同框冲突帧）。"""
    angles = card.get("coverage_angles")
    if not isinstance(angles, list) or not angles:
        return ""
    g = card.get("conflict_geography") if isinstance(card.get("conflict_geography"), dict) else {}
    color_split = _txt(g.get("color_split"))
    own = _txt(g.get("own_side"))
    other = _txt(g.get("other_side"))

    blocks: list[str] = ["#### 场景定格空镜 · 多角度覆盖"]
    for i, a in enumerate(angles, 1):
        if not isinstance(a, dict):
            continue
        aid = _txt(a.get("id")) or f"{card.get('scene_id', '?')}-ca{i}"
        size = _txt(a.get("shot_size"))
        vp = _txt(a.get("viewpoint"))
        fg = _txt(a.get("foreground"))
        bg = _txt(a.get("background"))
        task = _txt(a.get("task"))
        both = a.get("shows_both") is True
        title = f"##### {aid} · {size} · {vp}"
        if both:
            title += " · 同框冲突帧"
        lines = [title]
        lines.append(f"[前景] {fg}")
        lines.append(f"[背景] {bg}")
        lines.append(f"[同框] {'是：前景与背景分别承载冲突两侧' if both else '否'}")
        lines.append(f"[戏剧任务] {task}")
        prompt_bits = [
            "写实短剧场景定格空镜",
            "9:16 竖屏",
            size,
            f"机位：{vp}",
            f"前景：{fg}",
            f"背景：{bg}",
        ]
        if color_split:
            prompt_bits.append(f"色彩对撞：{color_split}")
        if own or other:
            prompt_bits.append(f"冲突两侧：{own}；{other}")
        if both:
            prompt_bits.append("同框冲突构图：前景一侧、背景另一侧必须同时可见，中间由分界物切开")
        if task:
            prompt_bits.append(f"画面任务：{task}")
        prompt_bits.append("主要人物不入画，背景人流只作远景剪影，保留材质、光线与空间层次")
        lines.append("[可粘贴提示词] " + "；".join(x for x in prompt_bits if x))
        lines.append(f"[约束/保持项] {PLATE_KEEP}")
        lines.append(f"[负向词] {PLATE_NEGATIVE}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) if len(blocks) > 1 else ""


def _shot_subject(shot: dict, card: dict, chars: dict[str, dict]) -> str:
    focus = _txt(shot.get("focus_char"))
    if focus and focus in chars:
        return subject_block([focus], chars)
    if focus and focus in ("ensemble", "environment"):
        return "群像/环境镜头，不锁定单一主体；人物只作空间关系的一部分"
    cast = [str(c) for c in (card.get("cast") or [])]
    return subject_block(cast, chars)


def _dialogue_text(shot: dict, chars: dict[str, dict]) -> str:
    rows = []
    for d in shot.get("dialogue") or []:
        if not isinstance(d, dict):
            continue
        spk = _txt(d.get("speaker"))
        spk_name = _name(spk, chars) if spk else ""
        text = _txt(d.get("text"))
        delivery = _txt(d.get("delivery"))
        if text:
            rows.append(f"{spk_name or spk}（{delivery}）：{text}" if delivery
                        else f"{spk_name or spk}：{text}")
    return "\n".join(rows)


def _sound_text(shot: dict) -> str:
    snd = shot.get("sound")
    if isinstance(snd, dict):
        parts = []
        if _txt(snd.get("sfx")):
            parts.append(f"音效：{_txt(snd.get('sfx'))}")
        if _txt(snd.get("ambience")):
            parts.append(f"环境音：{_txt(snd.get('ambience'))}")
        return "；".join(parts)
    return _txt(snd)


def build_shot_prompts(scene_beats: dict, card: dict, chars: dict[str, dict],
                       style: str, prev_card: dict | None = None,
                       prop_looks: dict[str, str] | None = None,
                       chained: bool = False) -> str:
    """video 模式：beats.yaml 逐镜提示词（链式场带交接行，每镜尾带锁定行）。"""
    beats = scene_beats.get("beats") if isinstance(scene_beats.get("beats"), list) else []
    if not beats:
        return ""
    g = card.get("conflict_geography") if isinstance(card.get("conflict_geography"), dict) else {}
    geo = "；".join(x for x in (
        f"我方：{_txt(g.get('own_side'))}" if _txt(g.get("own_side")) else "",
        f"对立面：{_txt(g.get('other_side'))}" if _txt(g.get("other_side")) else "",
        f"分界：{_txt(g.get('divider'))}" if _txt(g.get("divider")) else "",
        f"纵深：{_txt(g.get('depth'))}" if _txt(g.get("depth")) else "",
    ) if x)

    blocks: list[str] = ["#### 分镜提示词（逐镜）"]
    for b in beats:
        if not isinstance(b, dict):
            continue
        for sh in b.get("shots") or []:
            if not isinstance(sh, dict):
                continue
            sid = _txt(sh.get("shot_id")) or "?"
            size = _txt(sh.get("shot_size"))
            motion = _txt(sh.get("camera_motion"))
            angle = _txt(sh.get("angle"))
            dur = sh.get("duration_sec", "?")
            action = _txt(sh.get("action"))
            blocking = _txt(sh.get("blocking"))
            reason = _txt(sh.get("camera_reason"))
            power = _txt(sh.get("power_holder"))
            func = _txt(sh.get("dramatic_function"))
            lines = [f"##### {sid} · {size} / {motion} / {angle} · {dur}s"]
            lines.append("[主体]")
            lines.append(_shot_subject(sh, card, chars))
            lines.append("")
            if geo:
                lines.append("[冲突地理]")
                lines.append(geo)
                lines.append("")
            lines.append("[动作]")
            lines.append(action or "—")
            lines.append("")
            if blocking:
                lines.append("[调度]")
                lines.append(f"站位/距离/遮挡：{blocking}")
                if power:
                    lines.append(f"权力持有人：{power}")
                lines.append("")
            dlg = _dialogue_text(sh, chars)
            if dlg:
                lines.append("[台词]")
                lines.append(dlg)
                lines.append("")
            snd = _sound_text(sh)
            if snd:
                lines.append("[声音]")
                lines.append(snd)
                lines.append("")
            if reason or func:
                lines.append("[镜头意图]")
                if func:
                    lines.append(f"戏剧功能：{func}")
                if reason:
                    lines.append(f"为什么这样拍：{reason}")
                lines.append("")
            lines.append("[景别/角度/运镜]")
            lines.append(f"{size}，{angle}，{motion}；9:16 竖屏")
            lines.append("")
            lines.extend(continuity_lock_lines(card, prev_card, prop_looks, chained=chained))
            lines.append("")
            lines.append("[风格]")
            lines.append(style or "写实纪录质感")
            lines.append("")
            lines.append("[约束/保持项]")
            lines.append(KEEP)
            lines.append("")
            lines.append("[负向词]")
            lines.append(NEGATIVE)
            lines.append("")
            lines.append(locked_line(sh, card, chars, scene_beats))
            blocks.append("\n".join(lines))
    return "\n\n".join(blocks) if len(blocks) > 1 else ""


def _seq_shot_block(n: int, sh: dict, card: dict, chars: dict[str, dict],
                    scene_beats: dict, chain_head: bool, prev_exit: str) -> list[str]:
    """整段多镜头：单镜块（运镜/转场 → 主体动作 → 位置变化 → 音频 → 锁定行）。"""
    duty = SEQ_FUNCTION.get(_txt(sh.get("dramatic_function")), "advance")
    size = _txt(sh.get("shot_size")) or _txt(card.get("shot_size"))
    motion = _txt(sh.get("camera_motion")) or _txt(card.get("camera"))
    angle = _txt(sh.get("angle"))
    action = _txt(sh.get("action"))
    focus = _txt(sh.get("focus_char"))
    if focus and focus in chars:
        who = _name(focus, chars)
    elif focus in ("ensemble", "environment"):
        who = "群像/环境"
    else:
        who = "；".join(_name(str(c), chars) for c in (card.get("cast") or []))
    dlg = _dialogue_text(sh, chars).replace("\n", "；")
    snd = _sound_text(sh)
    lines = [f"[镜头 {n}:{duty}] {_txt(sh.get('shot_id')) or '?'} · "
             f"{size or '—'} · {motion or '—'} · {angle or '平视'}"]
    if chain_head and prev_exit:
        lines.append(f"首帧：{prev_exit}（上场末帧逐字交接）")
    lines.append(f"运镜/转场：{motion or '固定'}{('，' + angle) if angle else ''}；"
                 f"9:16 竖屏；入场：{_txt(sh.get('transition')) or '硬切'}")
    lines.append(f"主体动作：{who or '环境'}——{action or '—'}")
    lines.append(f"位置/空间变化：{_txt(sh.get('blocking')) or '—'}")
    audio = "() 无背景音乐"
    if snd:
        audio += f" <{snd}>"
    if dlg:
        audio += f" {{{dlg}}}"
    lines.append(f"音频：{audio}（() 音乐 <> 音效 {{}} 对白，括号分层）")
    lines.append(locked_line(sh, card, chars, scene_beats))
    return lines


def build_sequence_prompt(cards: list[dict], scenes: dict[str, dict],
                          chars: dict[str, dict], beats_scenes: dict[str, dict],
                          script_scenes: list[dict] | None = None,
                          prop_looks: dict[str, str] | None = None) -> str:
    """整集多镜头提示词（Seedance 2.0 语法；docs/scene-relations-best-practices.md 第 10.3 节）。

    - shot order 而非秒数；每镜单一职责（establish/advance/resolve）+ 单一运镜；
    - 场界用 scene_link.transition_token（四词白名单），转场词后必须接新场描述；
    - 整段以同一主音景 bed 行开头并贯穿（换根才换 bed）；链式场首帧接上场末帧；
    - 每镜尾锁定行（光照｜身份｜位置｜朝向｜屏幕方向）跨镜逐字重复。
    """
    script_scenes = script_scenes or []
    chains = chain_flags(cards, scenes)
    # 主音景 bed：按场景树根取 ambience，同根逐字一致
    bed_by_root: dict[str, str] = {}
    for sid, sc in scenes.items():
        root = scene_root(sid, scenes)
        amb = _txt((scenes.get(root) or sc).get("ambience"))
        if amb and root not in bed_by_root:
            bed_by_root[root] = amb
    head_ref = _txt(cards[0].get("scene_ref")) if cards else ""
    head_root = scene_root(head_ref, scenes)
    lines = ["[主音景 bed]（同地点逐字贯穿；换地点才换 bed）",
             bed_by_root.get(head_root, "（场景锚点缺 ambience，先补 bible/scenes.yaml）"), ""]
    n_shot = 0
    prev_root = head_root
    for idx, card in enumerate(cards):
        if not isinstance(card, dict):
            continue
        sid = str(card.get("scene_id") or "?")
        ref = _txt(card.get("scene_ref"))
        root = scene_root(ref, scenes)
        scene_beats = beats_scenes.get(sid, {})
        shots = [sh for b in (scene_beats.get("beats") or []) if isinstance(b, dict)
                 for sh in (b.get("shots") or []) if isinstance(sh, dict)]
        if not shots:
            vb = [str(x) for x in (card.get("visual_beats") or [])]
            st = card.get("staging") if isinstance(card.get("staging"), dict) else {}
            shots = [{"shot_id": f"{sid}-seq1", "shot_size": card.get("shot_size"),
                      "camera_motion": card.get("camera"), "angle": "平视",
                      "action": vb[0] if vb else _txt(card.get("scene_description")),
                      "blocking": _txt(st.get("start_positions")),
                      "dramatic_function": "establish", "dialogue": []}]
        # 场界：转场关键词 + 新场描述（规则：转场词后必须描述新场景）
        if idx > 0:
            link = card.get("scene_link") if isinstance(card.get("scene_link"), dict) else {}
            token = _txt(link.get("transition_token"))
            if token not in TRANSITION_TOKENS:
                token = POV_TOKEN_HINTS.get(_txt(link.get("pov_type")), "Cut to")
            ab = _txt(link.get("audio_bridge"))
            new_line = "；".join(x for x in (
                f"{_txt(card.get('location'))}", f"{_txt(card.get('time'))}",
                f"光线 {_txt(card.get('lighting'))}") if x)
            lines.append(f"[转场关键词] {token} → 新场：{new_line}")
            if ab and ab in AUDIO_TOKENS:
                lines.append(f"[声音桥] {AUDIO_TOKENS[ab]}")
            elif ab:
                lines.append(f"[声音桥] {ab}（非枚举值，先改成 j_cut/l_cut/continuous/none）")
            lines.append("")
        prev_exit = _txt(cards[idx - 1].get("exit_image")) if idx and isinstance(cards[idx - 1], dict) else ""
        for j, sh in enumerate(shots):
            if not isinstance(sh, dict):
                continue
            n_shot += 1
            lines.extend(_seq_shot_block(n_shot, sh, card, chars, scene_beats,
                                         chains[idx] and j == 0, prev_exit))
            lines.append("")
    style = script_scenes[0]["style"] if script_scenes else ""
    lines.append("[风格]（整段统一，逐字不变）")
    lines.append(style or "写实纪录质感")
    lines.append("")
    lines.append("[约束/保持项]")
    lines.append(KEEP)
    lines.append("")
    lines.append("[负向词]")
    lines.append(NEGATIVE)
    last_exit = _txt(cards[-1].get("exit_image")) if cards else ""
    if last_exit:
        lines.append("")
        lines.append(f"[全片末帧] {last_exit}（末镜末帧目标；供首尾帧钳制）")
    return "\n".join(lines)


# ---------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="场景提示词导出器")
    ap.add_argument("slug", help="项目目录名 projects/<slug>")
    ap.add_argument("--episode", type=int, required=True, help="集号（1 起）")
    ap.add_argument("--scene", type=int, default=None, help="只导出第 K 场（1 起）")
    ap.add_argument("--mode", choices=["image", "video", "sequence"], default="image")
    ap.add_argument("--write", action="store_true", help="写入 episodes/eNN/prompts.md")
    args = ap.parse_args(argv)

    proj = ROOT / "projects" / args.slug
    if not proj.exists():
        print(f"项目不存在: {proj}", file=sys.stderr)
        return 1

    cards_path = proj / f"episodes/e{args.episode:02d}/cards.yaml"
    cards = read_yaml(cards_path)
    if not isinstance(cards, list) or not cards:
        print(f"场景卡缺失或为空: {cards_path}", file=sys.stderr)
        return 1

    script_path = proj / f"episodes/e{args.episode:02d}/script.md"
    script_scenes = parse_script_scenes(
        script_path.read_text(encoding="utf-8") if script_path.exists() else "")

    scenes = load_scenes(proj)
    chars = load_chars(proj)
    beats_scenes = load_beats_scenes(proj, args.episode)
    prop_looks = load_props_looks(proj)

    blocks = []
    chains = chain_flags(cards, scenes)
    for idx, card in enumerate(cards):
        if args.scene is not None and not str(card.get("scene_id", "")).endswith(
                f"-sc{args.scene:02d}"):
            continue
        ref = str(card.get("scene_ref") or "")
        anchor = scenes.get(ref)
        style = script_scenes[idx]["style"] if idx < len(script_scenes) else ""
        prev_card = cards[idx - 1] if idx > 0 and isinstance(cards[idx - 1], dict) else None
        block = build_scene_prompt(card, anchor, chars, style, args.mode,
                                   prev_card=prev_card, prop_looks=prop_looks,
                                   chained=chains[idx] if idx < len(chains) else False)
        if args.mode == "image":
            plates = build_coverage_plates(card)
            if plates:
                block += "\n\n" + plates
        else:
            scene_beats = beats_scenes.get(str(card.get("scene_id") or ""), {})
            shots = build_shot_prompts(scene_beats, card, chars, style,
                                       prev_card=prev_card, prop_looks=prop_looks,
                                       chained=chains[idx] if idx < len(chains) else False)
            if shots:
                block += "\n\n" + shots
        blocks.append(block)

    if args.mode == "sequence":
        # 整集多镜头（Seedance 语法）：一条提示词覆盖全集，场界带转场关键词与声音桥
        out = (f"# 第 {args.episode} 集整段提示词（sequence · Seedance 多镜头）\n\n"
               "> 由 prompt.py 按镜头顺序拼装（shot order 而非秒数）；"
               "场界用 transition_token 转场关键词 + audio_bridge 声音桥；"
               "主音景 bed 同地点逐字贯穿；每镜尾锁定行跨镜逐字重复；"
               "链式场首帧接上场末帧（帧接力）。\n\n"
               + build_sequence_prompt(cards, scenes, chars, beats_scenes,
                                       script_scenes, prop_looks) + "\n")
    else:
        if not blocks:
            print(f"未找到第 {args.scene} 场", file=sys.stderr)
            return 1
        title = (f"# 第 {args.episode} 集提示词（{args.mode}）\n\n"
                 f"> 由 prompt.py 从场景卡 + bible/scenes.yaml + 冲突地理/调度/分镜自动拼装；"
                 f"锚点复用保证跨集一致，多角度定格空镜保证对立面同框。"
                 f"红线字段（禁写项与隐藏信息）已结构性排除。\n\n")
        out = title + "\n\n---\n\n".join(blocks) + "\n"
    print(out)

    if args.write:
        dest = script_path.parent / "prompts.md"
        dest.write_text(out, encoding="utf-8")
        print(f"已写入 {dest}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

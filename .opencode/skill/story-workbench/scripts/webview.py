#!/usr/bin/env python3
"""Story Lab 只读 Web 查看器。

用法:
    webview.py [--host 0.0.0.0] [--port 8765] [--slug cha-wu-ci-ren]

- 只读：不修改 bible/structure/episodes 等事实源，也不产生快照文件。
- 复用 status.py 的 build_dataset() 与 continuity.py 的巡检逻辑。
- 前端为 web/ 下的零依赖原生 HTML/CSS/JS，无需 npm/构建。

API:
    GET /api/health
    GET /api/projects
    GET /api/project/<slug>/overview
    GET /api/project/<slug>/episodes
    GET /api/project/<slug>/episode/<n>
    GET /api/project/<slug>/bible          # 含 scene_tree（场景树）与 props（道具登记表）
    GET /api/project/<slug>/prompt/<n>     # ?mode=image|video|sequence&scene=K 提示词（含一致性锁）
    GET /api/project/<slug>/structure
    GET /api/project/<slug>/continuity
    GET /api/project/<slug>/decisions

退出码: 0 = 正常退出；1 = 启动错误。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import threading
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[4]
WEB_DIR = HERE.parent / "web"
sys.path.insert(0, str(HERE))

import continuity as ct  # noqa: E402
import prompt as pr  # noqa: E402
import status as st  # noqa: E402
import validate as val  # noqa: E402
import yaml  # noqa: E402

CT_LOCK = threading.Lock()
SLUG_RE = re.compile(r"^[A-Za-z0-9_-]+$")


# ---------------------------------------------------------------- 工具
def json_safe(value):
    """把 YAML 解析出的 date/Path 等转成 JSON 可序列化对象。"""
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [json_safe(v) for v in value]
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value


def project_dir(slug: str) -> Path | None:
    if not SLUG_RE.match(slug or ""):
        return None
    proj = (ROOT / "projects" / slug).resolve()
    try:
        proj.relative_to((ROOT / "projects").resolve())
    except ValueError:
        return None
    return proj if proj.is_dir() else None


def project_slugs() -> list[str]:
    base = ROOT / "projects"
    if not base.is_dir():
        return []
    return sorted(p.name for p in base.iterdir()
                  if p.is_dir() and not p.name.startswith(("_", ".")) and (p / "project.yaml").exists())


def protagonist_id(data: dict) -> str:
    for c in data.get("chars") or []:
        if isinstance(c, dict) and c.get("role") == "protagonist":
            return str(c.get("id") or "")
    chars = data.get("chars") or []
    return str(chars[0].get("id") or "") if chars and isinstance(chars[0], dict) else ""


def ep_summary(e: dict, hooks_by_ep: dict) -> dict:
    h = hooks_by_ep.get(e["ep"]) or {}
    return {
        "ep": e["ep"],
        "status": st.STATUS_TEXT.get(e["status"], e["status"]),
        "raw_status": e["status"],
        "scenes": e.get("scenes", 0),
        "card_seconds": e.get("card_seconds", 0),
        "script_seconds": round(e.get("script_seconds", 0.0), 1),
        "review_total": e.get("review_total"),
        "review_threshold": e.get("review_threshold"),
        "review_verdict": e.get("review_verdict"),
        "review_round": e.get("review_round"),
        "reviewer": e.get("reviewer", ""),
        "warnings": len(e.get("warnings") or []),
        "blockers": len(e.get("blockers") or []),
        "notes": e.get("notes") or [],
        "hook": h.get("question_left_open", ""),
        "cliffhanger": h.get("cliffhanger_type", ""),
        "value_before": h.get("value_before", ""),
        "value_after": h.get("value_after", ""),
        "pinned": bool(h.get("pinned")),
    }


def movement_rows(data: dict) -> list[dict]:
    rows = []
    passed = {e["ep"] for e in data["episodes"] if e["status"] == "通过"}
    for m in data.get("movements") or []:
        if not isinstance(m, dict):
            continue
        rng = m.get("episodes") or []
        try:
            start, end = int(rng[0]), int(rng[1])
        except (TypeError, ValueError, IndexError):
            continue
        total = max(end - start + 1, 1)
        done = sum(1 for ep in range(start, end + 1) if ep in passed)
        rows.append({
            "id": m.get("id"),
            "name": m.get("name", ""),
            "goal": m.get("goal", ""),
            "start": start,
            "end": end,
            "done": done,
            "total": total,
            "percent": round(done * 100 / total, 1),
        })
    return rows


def overview_payload(proj: Path, data: dict) -> dict:
    eps = data["episodes"]
    hooks = data.get("hooks_by_ep") or {}
    passed = [e for e in eps if e["status"] == "通过"]
    written = [e for e in eps if e.get("script")]
    current = next((e["ep"] for e in eps if e["status"] != "通过"), data["n_eps"])
    last = max((e["ep"] for e in passed), default=0)
    last_ep = eps[last - 1] if last else None
    last_state = (last_ep or {}).get("state") or {}
    pid = protagonist_id(data)
    char_state = ((last_state.get("characters") or {}).get(pid) or {}) if pid else {}
    last_hook = hooks.get(last) or {}
    movement_done = sum(r["done"] for r in movement_rows(data))
    warnings = sum(len(e.get("warnings") or []) for e in eps)
    blockers = sum(len(e.get("blockers") or []) for e in eps)
    data_issues = list(dict.fromkeys(list(data.get("errors") or []) + st.health_checks(data)))

    return {
        "project": json_safe(data.get("cfg") or {}),
        "logline": st.extract_logline(data.get("premise") or ""),
        "progress": {
            "passed": len(passed),
            "written": len(written),
            "total": data["n_eps"],
            "percent": round(len(passed) * 100 / data["n_eps"], 1) if data["n_eps"] else 0,
            "movement_passed": movement_done,
            "current_ep": current,
        },
        "movements": movement_rows(data),
        "pinned": [
            {"episode": st.as_int(p.get("episode")), "kind": p.get("kind", ""), "note": p.get("note", "")}
            for p in (data.get("pinned_eps") or {}).values() if isinstance(p, dict)
        ],
        "next": [ep_summary(eps[ep - 1], hooks)
                 for ep in range(current, min(current + 3, data["n_eps"] + 1)) if 1 <= ep <= data["n_eps"]],
        "story": {
            "last_ep": last,
            "last_value": last_hook.get("value_after", ""),
            "question": last_hook.get("question_left_open", ""),
            "open_threads": last_state.get("open_threads") or [],
            "protagonist": {
                "id": pid,
                "name": char_state.get("name") or next(
                    (c.get("name", pid) for c in data.get("chars") or []
                     if isinstance(c, dict) and str(c.get("id")) == pid), pid),
                "knows": char_state.get("knows") or [],
                "believes": char_state.get("believes") or [],
                "suspects": char_state.get("suspects") or [],
            },
            "decisions": data.get("decisions", 0),
        },
        "recent": [ep_summary(e, hooks) for e in sorted(passed, key=lambda x: x["ep"], reverse=True)[:5]],
        "quality": {
            "warnings": warnings,
            "blockers": blockers,
            "data_issues": data_issues,
        },
        "threads": json_safe(st.thread_rows(data)),
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }


def episodes_payload(proj: Path, data: dict) -> dict:
    hooks = data.get("hooks_by_ep") or {}
    return {
        "project": json_safe(data.get("cfg") or {}),
        "episodes": [ep_summary(e, hooks) for e in data["episodes"]],
    }


def flatten_shots(bdata: dict | None) -> list[dict]:
    """把 beats.yaml 的 scenes->beats->shots 扁平化为 Web 渲染镜头列表。"""
    if not isinstance(bdata, dict):
        return []
    flat = []
    counter = 1
    for sc in bdata.get("scenes") or []:
        sc_id = str(sc.get("scene_id") or "")
        for b in sc.get("beats") or []:
            for sh in b.get("shots") or []:
                dlg_list = []
                for d in sh.get("dialogue") or []:
                    if isinstance(d, dict):
                        spk = str(d.get("speaker") or "")
                        txt = str(d.get("text") or "").strip()
                        deliv = str(d.get("delivery") or "").strip()
                        deliv_str = f"（{deliv}）" if deliv else ""
                        dlg_list.append(f"{spk}{deliv_str}：{txt}")
                snd = sh.get("sound") or {}
                snd_parts = []
                if isinstance(snd, dict):
                    if snd.get("sfx"):
                        snd_parts.append(f"[音效] {snd['sfx']}")
                    if snd.get("ambience"):
                        snd_parts.append(f"[环境] {snd['ambience']}")
                elif isinstance(snd, str) and snd.strip():
                    snd_parts.append(snd.strip())

                props = [str(p) for p in (sh.get("prop_ids") or [])]
                pdelta = sh.get("prop_delta")
                if isinstance(pdelta, dict) and pdelta.get("prop_id"):
                    props.append(f"{pdelta.get('prop_id')}(变:{pdelta.get('to', '')})")

                flat.append({
                    "shot_id": str(sh.get("shot_id") or f"{sc_id}-s{counter}"),
                    "scene_id": sc_id,
                    "shot_no": counter,
                    "shot_size": str(sh.get("shot_size") or "—"),
                    "camera": str(sh.get("camera_motion") or sh.get("camera") or "—"),
                    "angle": str(sh.get("angle") or "平视"),
                    "duration": int(sh.get("duration_sec") or sh.get("duration") or 0),
                    "picture": str(sh.get("action") or "").strip(),
                    "dialogue": " ".join(dlg_list),
                    "sound": " ".join(snd_parts),
                    "props": "、".join(props),
                    "transition": str(sh.get("transition") or "硬切"),
                })
                counter += 1
    return flat


def build_shooting_script(proj: Path, ep: int, bdata: dict | None, shots: list[dict]) -> str:
    """在内存中组装现场拍摄工作稿（Markdown）。"""
    if not bdata or not shots:
        return ""
    cards = val.load_yaml(proj / f"episodes/e{ep:02d}/cards.yaml") or []
    cards_by_id = {c.get("scene_id"): c for c in cards if isinstance(c, dict)}
    cfg = val.load_yaml(proj / "project.yaml") or {}
    title = cfg.get("title") or proj.name

    lines = [
        f"# 《{title}》第 {ep:02d} 集拍摄工作稿",
        "",
        f"> 目标时长：{cfg.get('seconds_per_episode', 90)} 秒 ｜ 镜头总数：{len(shots)} 镜 ｜ 总时长：{sum(s['duration'] for s in shots)} 秒",
        "",
        "---",
        ""
    ]

    shots_by_scene: dict[str, list[dict]] = {}
    for s in shots:
        shots_by_scene.setdefault(s["scene_id"], []).append(s)

    for sc_idx, sc in enumerate(bdata.get("scenes") or [], 1):
        sc_id = str(sc.get("scene_id") or f"e{ep:02d}-sc{sc_idx:02d}")
        card = cards_by_id.get(sc_id) or {}
        sc_shots = shots_by_scene.get(sc_id) or []
        sc_dur = sum(s["duration"] for s in sc_shots)

        lines.append(f"## 场景 {sc_idx}：{card.get('location', sc_id)} · {card.get('time', '白天')} （预估 {sc_dur}s）")
        lines.append(f"**在场人物**：{'、'.join(card.get('cast') or [])}  ")
        lines.append(f"**视觉基调**：景别 {card.get('shot_size', '—')} ｜ 机位 {card.get('camera', '—')} ｜ 光线 {card.get('lighting', '—')} ｜ 色板 {card.get('palette', '—')}  ")
        lines.append("")
        lines.append(f"**【场景环境】**：{str(card.get('scene_description') or '').strip()}")
        lines.append("")
        lines.append("| 镜号 | 景别 / 机位 / 视角 | 时长 | 画面内容 (Action) | 对白 (Dialogue) | 音效 | 道具 |")
        lines.append("|---|---|---|---|---|---|---|")
        for s in sc_shots:
            cam_str = f"{s['shot_size']} / {s['camera']} / {s['angle']}"
            dlg_escaped = s["dialogue"].replace("|", "\\|")
            pic_escaped = s["picture"].replace("|", "\\|")
            lines.append(f"| #{s['shot_no']:02d} | {cam_str} | {s['duration']}s | {pic_escaped} | {dlg_escaped or '—'} | {s['sound'] or '—'} | {s['props'] or '—'} |")
        lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def episode_payload(proj: Path, data: dict, n: int) -> dict | None:
    if n < 1 or n > data["n_eps"]:
        return None
    e = data["episodes"][n - 1]
    hooks = data.get("hooks_by_ep") or {}
    script_path = proj / f"episodes/e{n:02d}/script.md"
    beats_path = proj / f"episodes/e{n:02d}/beats.yaml"

    bdata = val.load_yaml(beats_path) if beats_path.exists() else None
    flat_shots = flatten_shots(bdata)
    shooting_text = build_shooting_script(proj, n, bdata, flat_shots)

    return {
        "project": json_safe(data.get("cfg") or {}),
        "summary": ep_summary(e, hooks),
        "hook": json_safe(hooks.get(n) or {}),
        "cards": json_safe(e.get("cards") or []),
        "script": script_path.read_text(encoding="utf-8") if script_path.exists() else "",
        "beats": json_safe(bdata or {}),
        "shots": json_safe(flat_shots or []),
        "shooting": shooting_text,
        "state": json_safe(e.get("state") or {}),
        "review": json_safe(e.get("review") or {}),
        "character_names": {
            str(c.get("id")): c.get("name") or str(c.get("id"))
            for c in (data.get("chars") or []) if isinstance(c, dict)
        },
    }


def scene_tree_payload(proj: Path) -> list[dict]:
    """bible/scenes.yaml 场景树（parent 整体/局部关系，C30）→ 嵌套 children 输出。

    只读事实源；无 scenes.yaml 时返回空列表。
    """
    data = pr.read_yaml(proj / "bible/scenes.yaml")
    scenes = [s for s in ((data or {}).get("scenes") or []) if isinstance(s, dict)] \
        if isinstance(data, dict) else []
    by_id = {str(s.get("id") or ""): {
        "id": str(s.get("id") or ""),
        "name": str(s.get("name") or ""),
        "aliases": [str(a) for a in (s.get("aliases") or [])],
        "space": str(s.get("space") or ""),
        "lighting_anchor": str(s.get("lighting_anchor") or ""),
        "palette_core": [str(x) for x in (s.get("palette_core") or [])],
        "children": [],
    } for s in scenes if str(s.get("id") or "")}
    roots: list[dict] = []
    for s in scenes:
        sid = str(s.get("id") or "")
        if not sid or sid not in by_id:
            continue
        parent = str(s.get("parent") or "")
        if parent and parent in by_id and parent != sid:
            by_id[parent]["children"].append(by_id[sid])
        else:
            roots.append(by_id[sid])
    return roots


def props_table_payload(proj: Path) -> list[dict]:
    """bible/props.yaml（道具唯一事实源，C30）→ 表格行；人物名回退为 id。"""
    data = pr.read_yaml(proj / "bible/props.yaml")
    props = [p for p in ((data or {}).get("props") or []) if isinstance(p, dict)] \
        if isinstance(data, dict) else []
    return [{
        "id": str(p.get("id") or ""),
        "name": str(p.get("name") or ""),
        "aliases": [str(a) for a in (p.get("aliases") or [])],
        "owner_char": str(p.get("owner_char") or ""),
        "owner_scene": str(p.get("owner_scene") or ""),
        "look": str(p.get("look") or ""),
    } for p in props]


def prompt_payload(proj: Path, n: int, mode: str, scene: int | None) -> dict | None:
    """生成第 n 集提示词（复用 prompt.py；含一致性锁）。集号越界时返回 None。"""
    if n < 1:
        return None
    cards_path = proj / f"episodes/e{n:02d}/cards.yaml"
    cards = pr.read_yaml(cards_path)
    if not isinstance(cards, list) or not cards:
        return None
    script_path = proj / f"episodes/e{n:02d}/script.md"
    script_scenes = pr.parse_script_scenes(
        script_path.read_text(encoding="utf-8") if script_path.exists() else "")
    scenes = pr.load_scenes(proj)
    chars = pr.load_chars(proj)
    beats_scenes = pr.load_beats_scenes(proj, n)
    prop_looks = pr.load_props_looks(proj)

    if mode == "sequence":
        # 整集多镜头（Seedance 语法）：场界转场关键词 + 声音桥 + 主音景 bed + 锁定行
        md = pr.build_sequence_prompt([c for c in cards if isinstance(c, dict)],
                                      scenes, chars, beats_scenes,
                                      script_scenes, prop_looks)
        title = (f"# 第 {n} 集整段提示词（sequence · Seedance 多镜头）\n\n"
                 "> 由 prompt.py 按镜头顺序拼装（shot order 而非秒数）；"
                 "场界用 transition_token 转场关键词 + audio_bridge 声音桥；"
                 "主音景 bed 同地点逐字贯穿；每镜尾锁定行跨镜逐字重复；"
                 "链式场首帧接上场末帧（帧接力）。")
        return {"episode": n, "mode": mode, "scene": scene,
                "markdown": title + "\n\n" + md + "\n"}

    chains = pr.chain_flags(cards, scenes)
    blocks = []
    for idx, card in enumerate(cards):
        if not isinstance(card, dict):
            continue
        if scene is not None and not str(card.get("scene_id", "")).endswith(
                f"-sc{scene:02d}"):
            continue
        anchor = scenes.get(str(card.get("scene_ref") or ""))
        style = script_scenes[idx]["style"] if idx < len(script_scenes) else ""
        prev_card = cards[idx - 1] if idx > 0 and isinstance(cards[idx - 1], dict) else None
        block = pr.build_scene_prompt(card, anchor, chars, style, mode,
                                      prev_card=prev_card, prop_looks=prop_looks,
                                      chained=chains[idx] if idx < len(chains) else False)
        if mode == "image":
            plates = pr.build_coverage_plates(card)
            if plates:
                block += "\n\n" + plates
        else:
            scene_beats = beats_scenes.get(str(card.get("scene_id") or ""), {})
            shots = pr.build_shot_prompts(scene_beats, card, chars, style,
                                          prev_card=prev_card, prop_looks=prop_looks,
                                          chained=chains[idx] if idx < len(chains) else False)
            if shots:
                block += "\n\n" + shots
        blocks.append(block)
    if not blocks:
        return None
    title = (f"# 第 {n} 集提示词（{mode}）\n\n"
             "> 由 prompt.py 从场景卡 + bible/scenes.yaml + 冲突地理/调度/分镜自动拼装；"
             "锚点复用保证跨集一致，多角度定格空镜保证对立面同框。"
             "红线字段（禁写项与隐藏信息）已结构性排除。")
    return {"episode": n, "mode": mode, "scene": scene,
            "markdown": title + "\n\n---\n\n".join(blocks) + "\n"}


def bible_payload(proj: Path, data: dict) -> dict:
    return {
        "project": json_safe(data.get("cfg") or {}),
        "premise": data.get("premise") or "",
        "world": st.read_text(proj / "bible/world.md"),
        "voice": st.read_text(proj / "bible/voice.md"),
        "characters": json_safe(data.get("chars") or []),
        "relations": json_safe(data.get("relations") or []),
        "scene_tree": json_safe(scene_tree_payload(proj)),
        "props": json_safe(props_table_payload(proj)),
    }


def structure_payload(proj: Path, data: dict) -> dict:
    return {
        "project": json_safe(data.get("cfg") or {}),
        "movements": movement_rows(data),
        "pinned": [
            {"episode": st.as_int(p.get("episode")), "kind": p.get("kind", ""), "note": p.get("note", "")}
            for p in (data.get("pinned_eps") or {}).values() if isinstance(p, dict)
        ],
        "hooks": json_safe(data.get("hooks") or []),
        "threads": json_safe(st.thread_rows(data)),
    }


def continuity_payload(proj: Path, data: dict) -> dict:
    with CT_LOCK:
        ct.issues.clear()
        cdata = ct.collect(proj)
        ct.check_value_chain(cdata)
        ct.check_episodes(cdata)
        issues = list(ct.issues)
        latest = cdata.get("latest", 0)
    eps = []
    for e in data["episodes"]:
        if not e.get("script"):
            continue
        state = e.get("state") or {}
        chars = state.get("characters") or {}
        eps.append({
            "ep": e["ep"],
            "script_seconds": round(e.get("script_seconds", 0.0), 1),
            "review_total": e.get("review_total"),
            "review_threshold": e.get("review_threshold"),
            "review_verdict": e.get("review_verdict"),
            "locations": [{"id": cid, "location": (c or {}).get("location", "—")}
                          for cid, c in chars.items() if isinstance(c, dict)],
            "props": len(state.get("props") or {}),
            "open_threads": state.get("open_threads") or [],
        })
    return {
        "project": json_safe(data.get("cfg") or {}),
        "latest": latest,
        "blockers": [i for i in issues if i.get("level") == "BLOCKER"],
        "warnings": [i for i in issues if i.get("level") == "WARN"],
        "issues": issues,
        "episodes": eps,
    }


def decisions_payload(proj: Path) -> dict:
    path = proj / "decisions.jsonl"
    rows = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                rows.append({"raw": line})
    rows.reverse()
    return {"total": len(rows), "decisions": json_safe(rows)}


# ---------------------------------------------------------------- 受限写操作与事务回滚
ALLOWED_CARD_FIELDS = {
    "location", "time", "shot_size", "camera", "lighting", "palette",
    "scene_description", "objective", "obstacle", "turn",
    "value_before", "value_after", "visual_beats",
    "must_happen", "must_not_happen", "information_delta", "props",
    "scene_ref", "estimated_seconds",
    # 场景视角声明（C29；保存仍过 validate 硬闸门）
    "pov_level", "pov_note",
    # S5.5 场景戏剧化 / C26 冲突地理
    "scene_question", "conflict", "power_before", "power_after",
    "staging", "conflict_carrier", "entry_image", "exit_image",
    "turning_image", "scene_function", "camera_plan",
    "conflict_geography", "coverage_angles",
}


def save_with_validation_and_rollback(
    file_path: Path,
    new_content: str,
    validate_fn,
) -> tuple[bool, list[dict], str]:
    """带有 .bak 备份与硬闸门校验回滚的安全写入。"""
    existed = file_path.exists()
    bak_path = file_path.with_suffix(file_path.suffix + ".bak")
    if existed:
        bak_path.write_text(file_path.read_text(encoding="utf-8"), encoding="utf-8")

    try:
        file_path.write_text(new_content, encoding="utf-8")
        code, issues = validate_fn()
        blockers = [i for i in issues if i.get("level") == "BLOCKER"]
        warns = [i for i in issues if i.get("level") == "WARN"]
        if blockers:
            if existed and bak_path.exists():
                file_path.write_text(bak_path.read_text(encoding="utf-8"), encoding="utf-8")
            elif not existed and file_path.exists():
                file_path.unlink()
            return False, blockers, "硬闸门校验未通过，已自动回滚还原"
        return True, warns, "保存成功并通过校验"
    except Exception as exc:  # noqa: BLE001
        if existed and bak_path.exists():
            file_path.write_text(bak_path.read_text(encoding="utf-8"), encoding="utf-8")
        elif not existed and file_path.exists():
            file_path.unlink()
        return False, [{"level": "BLOCKER", "rule": "WRITE-ERR", "msg": str(exc), "loc": str(file_path)}], f"写入异常: {exc}"


def record_decision(proj: Path, stage: str, action: str, details: dict, author: str = "web-editor") -> None:
    """在 decisions.jsonl 中追加不可篡改的决策审计日志。"""
    f = proj / "decisions.jsonl"
    record = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "stage": stage,
        "action": action,
        "author": author,
        **details,
    }
    with f.open("a", encoding="utf-8") as fp:
        fp.write(json.dumps(record, ensure_ascii=False) + "\n")


def api_handle_card_edit(proj: Path, data: dict) -> tuple[int, dict]:
    try:
        ep = int(data.get("episode", 0))
    except (TypeError, ValueError):
        return 400, {"ok": False, "error": "集号 episode 必须为有效正整数"}
    if ep < 1:
        return 400, {"ok": False, "error": "集号 episode 必须大于等于 1"}

    scene_id = str(data.get("scene_id") or "").strip()
    if not scene_id:
        return 400, {"ok": False, "error": "必须指定 scene_id"}

    fields = data.get("fields")
    if not isinstance(fields, dict) or not fields:
        return 400, {"ok": False, "error": "fields 必须为非空键值对字典"}

    disallowed = [k for k in fields if k not in ALLOWED_CARD_FIELDS]
    if disallowed:
        return 400, {
            "ok": False,
            "error": f"字段不合规，不允许修改核心标识或结构键: {disallowed}",
            "allowed": sorted(ALLOWED_CARD_FIELDS),
        }

    cards_file = proj / f"episodes/e{ep:02d}/cards.yaml"
    if not cards_file.exists():
        return 404, {"ok": False, "error": f"场景卡文件不存在: episodes/e{ep:02d}/cards.yaml"}

    cards = val.load_yaml(cards_file)
    if not isinstance(cards, list):
        return 500, {"ok": False, "error": "cards.yaml 结构异常，期望列表"}

    target_card = None
    for c in cards:
        if isinstance(c, dict) and str(c.get("scene_id") or c.get("id")) == scene_id:
            target_card = c
            break

    if not target_card:
        return 404, {"ok": False, "error": f"未在第 {ep} 集中找到场景卡: {scene_id}"}

    target_card.update(fields)
    new_yaml = yaml.safe_dump(cards, allow_unicode=True, sort_keys=False)

    ok, issues, msg = save_with_validation_and_rollback(
        cards_file,
        new_yaml,
        lambda: val.validate_project(proj, stage="cards", episode=ep),
    )
    if not ok:
        return 400, {"ok": False, "error": msg, "blockers": issues}

    record_decision(
        proj,
        stage="cards",
        action="card_edit",
        details={"episode": ep, "scene_id": scene_id, "delta": fields},
        author=str(data.get("author") or "web-editor"),
    )
    return 200, {"ok": True, "message": "场景卡更新成功并留痕", "warns": issues}


def api_handle_review_issue(proj: Path, data: dict) -> tuple[int, dict]:
    try:
        ep = int(data.get("episode", 0))
    except (TypeError, ValueError):
        return 400, {"ok": False, "error": "集号 episode 必须为有效正整数"}
    if ep < 1:
        return 400, {"ok": False, "error": "集号 episode 必须大于等于 1"}

    issue = data.get("issue")
    if not isinstance(issue, dict) or not issue:
        return 400, {"ok": False, "error": "issue 必须为包含批注信息的字典"}

    review_file = proj / f"episodes/e{ep:02d}/review.yaml"
    if not review_file.exists():
        return 404, {"ok": False, "error": f"评审文件不存在: episodes/e{ep:02d}/review.yaml，需先完成 S7 评审"}

    rev = val.load_yaml(review_file)
    if not isinstance(rev, dict):
        return 500, {"ok": False, "error": "review.yaml 结构异常，期望字典"}

    issues_list = rev.setdefault("issues", [])
    if not isinstance(issues_list, list):
        issues_list = []
        rev["issues"] = issues_list

    code = issue.get("code")
    matched = False
    if code:
        for idx, exist_iss in enumerate(issues_list):
            if isinstance(exist_iss, dict) and exist_iss.get("code") == code:
                issues_list[idx] = issue
                matched = True
                break
    if not matched:
        issues_list.append(issue)

    if issue.get("severity") in ("blocker", "BLOCKER"):
        if rev.get("verdict") == "approved":
            rev["verdict"] = "needs_revision"
            fix = rev.setdefault("fix_top3", [])
            if isinstance(fix, list):
                fix.append(f"解决批注: {issue.get('evidence', code or '新blocker')}")

    new_yaml = yaml.safe_dump(rev, allow_unicode=True, sort_keys=False)

    ok, res_issues, msg = save_with_validation_and_rollback(
        review_file,
        new_yaml,
        lambda: val.validate_project(proj, stage="review", episode=ep),
    )
    if not ok:
        return 400, {"ok": False, "error": msg, "blockers": res_issues}

    record_decision(
        proj,
        stage="review",
        action="add_review_issue",
        details={"episode": ep, "issue": issue},
        author=str(data.get("author") or "web-editor"),
    )
    return 200, {"ok": True, "message": "批注已成功记录并留痕", "warns": res_issues}


def api_handle_decision(proj: Path, data: dict) -> tuple[int, dict]:
    stage = str(data.get("stage") or "").strip()
    action = str(data.get("action") or "").strip()
    if not stage or not action:
        return 400, {"ok": False, "error": "决策记录必须包含非空的 stage 与 action 字段"}

    author = str(data.get("author") or "web-editor")
    record_decision(proj, stage=stage, action=action, details=data, author=author)
    return 200, {"ok": True, "message": "决策记录已成功留痕"}


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    server_version = "StoryLabWeb/1.0"

    def log_message(self, fmt, *args):  # noqa: A003
        sys.stderr.write("[web] %s - %s\n" % (self.address_string(), fmt % args))

    def send_json(self, obj, status: int = 200) -> None:
        body = json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path: Path, content_type: str) -> None:
        body = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        try:
            if path.startswith("/api/"):
                self.handle_api(path)
                return
            self.handle_static(path)
        except BrokenPipeError:
            pass
        except Exception as exc:  # noqa: BLE001
            self.send_json({"error": str(exc)}, 500)

    def do_POST(self):  # noqa: N802
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        try:
            length = int(self.headers.get("Content-Length", 0))
            raw_body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
            payload = json.loads(raw_body) if raw_body.strip() else {}
        except Exception as exc:  # noqa: BLE001
            self.send_json({"ok": False, "error": f"JSON 请求体解析失败: {exc}"}, 400)
            return

        parts = [p for p in path.split("/") if p]
        # ['api', 'project', slug, action]
        if len(parts) >= 4 and parts[0] == "api" and parts[1] == "project":
            slug, action = parts[2], parts[3]
            proj = project_dir(slug)
            if not proj:
                self.send_json({"ok": False, "error": f"项目不存在: {slug}"}, 404)
                return

            if action == "card_edit":
                code, resp = api_handle_card_edit(proj, payload)
                self.send_json(resp, code)
                return
            if action == "review_issue":
                code, resp = api_handle_review_issue(proj, payload)
                self.send_json(resp, code)
                return
            if action == "decision":
                code, resp = api_handle_decision(proj, payload)
                self.send_json(resp, code)
                return
            self.send_json({"ok": False, "error": f"未知可写接口: {action}"}, 404)
            return

        self.send_json({"ok": False, "error": f"未知 POST 请求接口: {path}"}, 404)

    def handle_api(self, path: str) -> None:
        parts = [p for p in path.split("/") if p]
        # ['api', ...]
        if path == "/api/health":
            self.send_json({"ok": True, "root": str(ROOT),
                            "projects": project_slugs(),
                            "time": datetime.now().isoformat(timespec="seconds")})
            return
        if path == "/api/projects":
            items = []
            for slug in project_slugs():
                proj = project_dir(slug)
                if not proj:
                    continue
                errs: list[str] = []
                cfg = st.read_yaml(proj / "project.yaml", errs) or {}
                items.append({
                    "slug": slug,
                    "title": cfg.get("title") or slug,
                    "genre": cfg.get("genre") or "",
                    "episodes": st.as_int(cfg.get("episodes")),
                    "seconds_per_episode": st.as_int(cfg.get("seconds_per_episode")),
                    "errors": errs,
                })
            self.send_json({"projects": items})
            return
        if len(parts) >= 4 and parts[1] == "project":
            slug, action = parts[2], parts[3]
            proj = project_dir(slug)
            if not proj:
                self.send_json({"error": f"项目不存在: {slug}"}, 404)
                return
            data = st.build_dataset(proj)
            if action == "overview":
                self.send_json(overview_payload(proj, data))
            elif action == "episodes":
                self.send_json(episodes_payload(proj, data))
            elif action == "episode":
                n = st.as_int(parts[4]) if len(parts) >= 5 else 0
                payload = episode_payload(proj, data, n)
                if payload is None:
                    self.send_json({"error": f"集号超出范围: {n}"}, 404)
                else:
                    self.send_json(payload)
            elif action == "bible":
                self.send_json(bible_payload(proj, data))
            elif action == "prompt":
                # GET /api/project/<slug>/prompt/<n>?mode=image|video|sequence&scene=K
                n = st.as_int(parts[4]) if len(parts) >= 5 else 0
                qs = parse_qs(urlparse(self.path).query)
                mode = (qs.get("mode") or ["image"])[0]
                if mode not in ("image", "video", "sequence"):
                    mode = "image"
                scene = st.as_int((qs.get("scene") or [""])[0]) or None
                p = prompt_payload(proj, n, mode, scene)
                if p is None:
                    self.send_json({"error": f"未生成到提示词（集号 {n} 或场号越界/卡片缺失）"}, 404)
                else:
                    self.send_json(p)
            elif action == "structure":
                self.send_json(structure_payload(proj, data))
            elif action == "continuity":
                self.send_json(continuity_payload(proj, data))
            elif action == "decisions":
                self.send_json(decisions_payload(proj))
            else:
                self.send_json({"error": f"未知接口: {action}"}, 404)
            return
        self.send_json({"error": "未知接口"}, 404)

    def handle_static(self, path: str) -> None:
        rel = path.lstrip("/") or "index.html"
        target = (WEB_DIR / rel).resolve()
        try:
            target.relative_to(WEB_DIR.resolve())
        except ValueError:
            self.send_json({"error": "非法路径"}, 403)
            return
        if not target.is_file():
            target = WEB_DIR / "index.html"
        ext = target.suffix.lower()
        ctypes = {
            ".html": "text/html; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".svg": "image/svg+xml",
            ".png": "image/png",
            ".ico": "image/x-icon",
            ".json": "application/json; charset=utf-8",
        }
        self.send_file(target, ctypes.get(ext, "application/octet-stream"))


def main() -> int:
    ap = argparse.ArgumentParser(description="Story Lab 只读 Web 查看器")
    ap.add_argument("--host", default="0.0.0.0", help="监听地址（默认 0.0.0.0）")
    ap.add_argument("--port", type=int, default=8765, help="监听端口（默认 8765）")
    ap.add_argument("--slug", default="", help="默认打开的项目 slug（可选）")
    args = ap.parse_args()

    if not WEB_DIR.is_dir():
        print(f"前端目录不存在: {WEB_DIR}", file=sys.stderr)
        return 1
    if not project_slugs():
        print(f"未找到项目: {ROOT / 'projects'}", file=sys.stderr)
        return 1

    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print("Story Lab Web Viewer")
    print(f"  项目根: {ROOT}")
    print(f"  前端:   {WEB_DIR}")
    print(f"  监听:   http://{args.host}:{args.port}")
    if args.slug:
        print(f"  默认:   {args.slug}")
    print("  Ctrl+C 退出")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

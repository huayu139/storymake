#!/usr/bin/env python3
"""Story Lab 工业级多格式交付导出器。

用法:
    export.py <slug> [--episode N] --kind shooting|storyboard|props [--format md|csv|json] [--out DIR]

产物与格式:
    - shooting (md): 拍摄工作稿（场景描述 + 分镜表 + 台词 + 道具）
    - storyboard (csv/json): 标准分镜表（UTF-8 BOM，固定 13 列契约，Excel 打开不乱码）
    - props (md): 道具/美术清单（按场汇总道具、状态、持有人、跨镜头变迁）

退出码: 0 = 导出成功；1 = 参数或源数据错误。
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

import yaml

# 本脚本位于 .opencode/skill/story-workbench/scripts/
ROOT = Path(__file__).resolve().parents[4]

CSV_HEADERS = [
    "shot_id", "scene_id", "shot_no", "shot_size", "camera", "angle",
    "duration", "picture", "dialogue", "sound", "props", "visual_beat", "transition"
]


def load_yaml(path: Path):
    if not path.exists():
        return None
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[ERROR] 无法解析 YAML: {path} ({e})", file=sys.stderr)
        return None


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


# ---------------------------------------------------------------- 数据抽取
def collect_episode_shots(proj: Path, ep: int) -> tuple[dict, list[dict]]:
    """读取单集的 beats.yaml 与 cards.yaml，抽取扁平镜头列表。"""
    beats_file = proj / f"episodes/e{ep:02d}/beats.yaml"
    cards_file = proj / f"episodes/e{ep:02d}/cards.yaml"
    bdata = load_yaml(beats_file) or {}
    cdata = load_yaml(cards_file) or []

    cards_by_id = {c.get("scene_id"): c for c in cdata if isinstance(c, dict)}
    shots_flat: list[dict] = []
    shot_counter = 1

    for sc in bdata.get("scenes") or []:
        if not isinstance(sc, dict):
            continue
        sc_id = str(sc.get("scene_id") or "")
        card = cards_by_id.get(sc_id) or {}
        card_vbeats = card.get("visual_beats") or []
        vb_str = "；".join(str(v) for v in card_vbeats)

        for b in sc.get("beats") or []:
            if not isinstance(b, dict):
                continue
            b_action = str(b.get("action") or "")

            for sh in b.get("shots") or []:
                if not isinstance(sh, dict):
                    continue
                sh_id = str(sh.get("shot_id") or f"e{ep:02d}-s{shot_counter:02d}")
                dur = int(sh.get("duration_sec") or 0)
                sz = str(sh.get("shot_size") or "")
                cam = str(sh.get("camera_motion") or "")
                ang = str(sh.get("angle") or "平视")
                pic = str(sh.get("action") or b_action).replace("\n", " ").strip()
                trans = str(sh.get("transition") or "硬切")

                # 台词拼接
                dlgs = sh.get("dialogue") or []
                dlg_parts = []
                for d in dlgs:
                    if isinstance(d, dict):
                        spk = str(d.get("speaker") or "")
                        txt = str(d.get("text") or "").strip()
                        deliv = str(d.get("delivery") or "").strip()
                        deliv_str = f"（{deliv}）" if deliv else ""
                        dlg_parts.append(f"{spk}{deliv_str}：{txt}")
                dlg_str = " ".join(dlg_parts)

                # 音效拼接
                snd = sh.get("sound") or {}
                snd_parts = []
                if isinstance(snd, dict):
                    if snd.get("sfx"):
                        snd_parts.append(f"[音效] {snd['sfx']}")
                    if snd.get("ambience"):
                        snd_parts.append(f"[环境] {snd['ambience']}")
                elif isinstance(snd, str) and snd.strip():
                    snd_parts.append(snd.strip())
                snd_str = " ".join(snd_parts)

                # 道具
                props = sh.get("prop_ids") or []
                pdelta = sh.get("prop_delta")
                props_list = [str(p) for p in props]
                if isinstance(pdelta, dict) and pdelta.get("prop_id"):
                    pid = str(pdelta.get("prop_id"))
                    p_to = str(pdelta.get("to") or "")
                    props_list.append(f"{pid}(变:{p_to})")
                props_str = "|".join(props_list)

                shots_flat.append({
                    "shot_id": sh_id,
                    "scene_id": sc_id,
                    "shot_no": shot_counter,
                    "shot_size": sz,
                    "camera": cam,
                    "angle": ang,
                    "duration": dur,
                    "picture": pic,
                    "dialogue": dlg_str,
                    "sound": snd_str,
                    "props": props_str,
                    "visual_beat": vb_str,
                    "transition": trans,
                    "raw_shot": sh,
                })
                shot_counter += 1

    return bdata, shots_flat


# ---------------------------------------------------------------- 1. 分镜表导出
def generate_storyboard_csv_text(shots: list[dict]) -> str:
    """生成 UTF-8 CSV 文本（调用者可加 BOM）。"""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_HEADERS, extrasaction="ignore")
    writer.writeheader()
    for s in shots:
        writer.writerow(s)
    return buf.getvalue()


def export_storyboard_csv(shots: list[dict], out_file: Path) -> None:
    """输出 UTF-8 with BOM CSV 分镜表。"""
    out_file.parent.mkdir(parents=True, exist_ok=True)
    text = generate_storyboard_csv_text(shots)
    with out_file.open("w", encoding="utf-8-sig", newline="") as fp:
        fp.write(text)
    print(f"[OK] 导出分镜表 (CSV): {out_file} ({len(shots)} 镜)")


def export_storyboard_json(shots: list[dict], out_file: Path) -> None:
    """输出结构化 JSON 分镜表。"""
    out_file.parent.mkdir(parents=True, exist_ok=True)
    data = [{k: v for k, v in s.items() if k != "raw_shot"} for s in shots]
    out_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] 导出分镜表 (JSON): {out_file} ({len(shots)} 镜)")


# ---------------------------------------------------------------- 2. 拍摄稿导出 (Markdown)
def generate_shooting_script_text(proj: Path, ep: int, bdata: dict, shots: list[dict]) -> str:
    """生成 Markdown 拍摄工作稿文本。"""
    cards = load_yaml(proj / f"episodes/e{ep:02d}/cards.yaml") or []
    cards_by_id = {c.get("scene_id"): c for c in cards if isinstance(c, dict)}
    cfg = load_yaml(proj / "project.yaml") or {}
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
        if sc.get("screen_direction"):
            lines.append(f"**运动轴线**：{sc.get('screen_direction')} ｜ **视线**：{sc.get('eyeline', '—')}  ")
        lines.append("")
        lines.append(f"**【场景环境】**：{str(card.get('scene_description') or '').strip()}")
        lines.append("")
        geo = card.get("conflict_geography")
        if isinstance(geo, dict):
            lines.append(
                "**【冲突地理】**：我方 "
                f"{str(geo.get('own_side') or '—').strip()} ｜ 对立面 "
                f"{str(geo.get('other_side') or '—').strip()} ｜ 分界 "
                f"{str(geo.get('divider') or '—').strip()} ｜ 纵深 "
                f"{str(geo.get('depth') or '—').strip()} ｜ 色彩 "
                f"{str(geo.get('color_split') or '—').strip()}"
            )
            lines.append("")
        angles = card.get("coverage_angles")
        if isinstance(angles, list) and angles:
            lines.append("**【多角度覆盖】**：")
            for a in angles:
                if not isinstance(a, dict):
                    continue
                both = "同框" if a.get("shows_both") is True else "单侧"
                lines.append(
                    f"- `{str(a.get('id') or '—')}` · {str(a.get('shot_size') or '—')} · "
                    f"{str(a.get('viewpoint') or '—')}（{both}）：前景 "
                    f"{str(a.get('foreground') or '—')}；背景 {str(a.get('background') or '—')}；"
                    f"任务 {str(a.get('task') or '—')}"
                )
            lines.append("")

        lines.append("| 镜号 | 景别 / 机位 / 视角 | 时长 | 画面内容 (Action) | 对白 (Dialogue) / 情绪 | 音效 (Sound) | 道具 |")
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


def export_shooting_script(proj: Path, ep: int, bdata: dict, shots: list[dict], out_file: Path) -> None:
    """输出 Markdown 拍摄工作稿。"""
    out_file.parent.mkdir(parents=True, exist_ok=True)
    text = generate_shooting_script_text(proj, ep, bdata, shots)
    out_file.write_text(text, encoding="utf-8")
    print(f"[OK] 导出拍摄稿 (Markdown): {out_file}")


# ---------------------------------------------------------------- 3. 道具清单导出
def generate_props_manifest_text(proj: Path, ep: int | None) -> str:
    """生成道具清单 Markdown 文本。"""
    cfg = load_yaml(proj / "project.yaml") or {}
    title = cfg.get("title") or proj.name
    n_eps = int(cfg.get("episodes", 1))

    eps_range = [ep] if ep is not None else range(1, n_eps + 1)
    props_map: dict[str, dict] = {}

    for e in eps_range:
        cards = load_yaml(proj / f"episodes/e{e:02d}/cards.yaml") or []
        for c in cards if isinstance(cards, list) else []:
            sc_id = str(c.get("scene_id") or "")
            for p in c.get("props") or []:
                if not isinstance(p, dict) or not p.get("id"):
                    continue
                pid = str(p["id"])
                pname = str(p.get("name") or pid)
                state = str(p.get("state") or "")
                holder = str(p.get("holder") or "")
                if pid not in props_map:
                    props_map[pid] = {
                        "id": pid, "name": pname,
                        "first_seen": f"e{e:02d}", "scenes": [],
                        "states": []
                    }
                props_map[pid]["scenes"].append(f"e{e:02d}-{sc_id}")
                if state:
                    props_map[pid]["states"].append(f"e{e:02d}: {state} (持有: {holder or '无'})")

    scope_name = f"第 {ep:02d} 集" if ep is not None else "全季"
    lines = [
        f"# 《{title}》{scope_name}道具/美术资产清单",
        "",
        f"> 汇总范围：{scope_name} ｜ 涉及道具：{len(props_map)} 件",
        "",
        "| 道具 ID | 名称 | 首次出场 | 涉及场次 | 状态变迁轨迹 |",
        "|---|---|---|---|---|"
    ]

    for pid, pinfo in sorted(props_map.items()):
        scenes_str = "、".join(set(pinfo["scenes"]))
        states_str = " → ".join(pinfo["states"]) if pinfo["states"] else "初始状态"
        lines.append(f"| `{pid}` | {pinfo['name']} | {pinfo['first_seen']} | {scenes_str} | {states_str} |")

    lines.append("")
    return "\n".join(lines)


def export_props_manifest(proj: Path, ep: int | None, out_file: Path) -> None:
    """按集或全季汇总道具清单。"""
    out_file.parent.mkdir(parents=True, exist_ok=True)
    text = generate_props_manifest_text(proj, ep)
    out_file.write_text(text, encoding="utf-8")
    print(f"[OK] 导出道具清单: {out_file}")


# ---------------------------------------------------------------- main
def main() -> int:
    ap = argparse.ArgumentParser(description="Story Lab 工业级多格式交付导出器")
    ap.add_argument("slug", help="故事项目 slug (如 cha-wu-ci-ren)")
    ap.add_argument("--episode", type=int, default=None, help="集数（可选，不传则导出全季汇总）")
    ap.add_argument("--kind", required=True, choices=["shooting", "storyboard", "props", "all"],
                    help="导出种类: shooting (拍摄稿), storyboard (分镜表), props (道具清单), all (全部)")
    ap.add_argument("--format", default=None, choices=["md", "csv", "json", "all"],
                    help="格式: md, csv, json, all（默认根据 kind 自动选择）")
    ap.add_argument("--out", default=None, help="输出目录（默认 projects/<slug>/exports/）")
    args = ap.parse_args()

    proj = ROOT / "projects" / args.slug
    if not proj.is_dir():
        print(f"[ERROR] 项目不存在: {proj}", file=sys.stderr)
        return 1

    out_dir = Path(args.out) if args.out else (proj / "exports")
    ensure_dir(out_dir)

    cfg = load_yaml(proj / "project.yaml") or {}
    n_eps = int(cfg.get("episodes", 1))

    # 0. 全部导出 (all)
    if args.kind == "all":
        eps = [args.episode] if args.episode else range(1, n_eps + 1)
        for ep in eps:
            bdata, shots = collect_episode_shots(proj, ep)
            if shots:
                export_shooting_script(proj, ep, bdata, shots, out_dir / f"e{ep:02d}-shooting.md")
                export_storyboard_csv(shots, out_dir / f"e{ep:02d}-storyboard.csv")
                export_storyboard_json(shots, out_dir / f"e{ep:02d}-storyboard.json")
        export_props_manifest(proj, args.episode, out_dir / (f"e{args.episode:02d}-props.md" if args.episode else "season-props.md"))
        return 0

    # 1. 拍摄稿导出 (shooting)
    if args.kind == "shooting":
        fmt = args.format or "md"
        if fmt != "md":
            print("[ERROR] shooting 仅支持 --format md", file=sys.stderr)
            return 1
        eps = [args.episode] if args.episode else range(1, n_eps + 1)
        for ep in eps:
            bdata, shots = collect_episode_shots(proj, ep)
            if not shots:
                print(f"[WARN] e{ep:02d} 暂无有效分镜数据，跳过拍摄稿导出")
                continue
            out_file = out_dir / f"e{ep:02d}-shooting.md"
            export_shooting_script(proj, ep, bdata, shots, out_file)
        return 0

    # 2. 分镜表导出 (storyboard)
    if args.kind == "storyboard":
        fmt = args.format or "csv"
        if fmt not in ("csv", "json"):
            print("[ERROR] storyboard 仅支持 --format csv|json", file=sys.stderr)
            return 1
        if args.episode is not None:
            _, shots = collect_episode_shots(proj, args.episode)
            out_file = out_dir / f"e{args.episode:02d}-storyboard.{fmt}"
            if fmt == "csv":
                export_storyboard_csv(shots, out_file)
            else:
                export_storyboard_json(shots, out_file)
        else:
            all_shots: list[dict] = []
            for ep in range(1, n_eps + 1):
                _, s_list = collect_episode_shots(proj, ep)
                all_shots.extend(s_list)
            out_file = out_dir / f"season-storyboard.{fmt}"
            if fmt == "csv":
                export_storyboard_csv(all_shots, out_file)
            else:
                export_storyboard_json(all_shots, out_file)
        return 0

    # 3. 道具清单导出 (props)
    if args.kind == "props":
        fmt = args.format or "md"
        if fmt != "md":
            print("[ERROR] props 仅支持 --format md", file=sys.stderr)
            return 1
        out_name = f"e{args.episode:02d}-props.md" if args.episode else "season-props.md"
        out_file = out_dir / out_name
        export_props_manifest(proj, args.episode, out_file)
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())

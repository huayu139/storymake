#!/usr/bin/env python3
"""Story Lab 质量趋势分析（只读；`--write` 仅生成派生快照）。

定位：把逐集评审、时长与决策记录汇总成趋势，用来回答“最近几集是不是在变差”。
数据来源全部是事实源文件，本脚本不修改任何事实源；`--write` 只覆盖
`projects/<slug>/ANALYTICS.md`（派生快照，可随时删除）。

用法:
    python analytics.py <slug>                 # 终端趋势报告
    python analytics.py <slug> --window 5      # 退化告警窗口，默认 3
    python analytics.py <slug> --json          # 机器可读
    python analytics.py <slug> --write         # 另写 ANALYTICS.md

退出码: 0 = 成功；1 = 用法/项目错误。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[4]
PROJECTS = ROOT / "projects"

sys.path.insert(0, str(Path(__file__).resolve().parent))
import status  # noqa: E402  复用状态看板的数据集，避免重复解析

DEFAULT_WINDOW = 3
# 单集剧本估算时长相对目标时长的允许偏差，与 status.episode_info 保持一致。
DURATION_TOLERANCE = 0.15
# 最近窗口均分比上一窗口低多少分算“退化”。
TOTAL_DROP_ALERT = 2.0


def as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def read_decisions(proj: Path) -> list[dict]:
    path = proj / "decisions.jsonl"
    items: list[dict] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (FileNotFoundError, UnicodeDecodeError):
        return items
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(item, dict):
            items.append(item)
    return items


def dimension_scores(review: dict | None) -> dict[str, int]:
    if not isinstance(review, dict):
        return {}
    scores = review.get("scores")
    if not isinstance(scores, dict):
        return {}
    out: dict[str, int] = {}
    for name, value in scores.items():
        if isinstance(value, dict) and value.get("score") is not None:
            out[str(name)] = as_int(value.get("score"))
        elif isinstance(value, (int, float)):
            out[str(name)] = as_int(value)
    return out


def episode_row(info: dict, target: int) -> dict:
    review = info.get("review")
    dims = dimension_scores(review)
    total = info.get("review_total")
    if total is None and dims:
        total = sum(dims.values())
    script_seconds = float(info.get("script_seconds") or 0.0)
    deviation = None
    if info.get("script") and target > 0 and script_seconds:
        deviation = (script_seconds - target) / target * 100
    return {
        "episode": info.get("ep"),
        "status": info.get("status"),
        "verdict": info.get("review_verdict"),
        "round": info.get("review_round"),
        "total": as_int(total) if total is not None else None,
        "threshold": info.get("review_threshold"),
        "dimensions": dims,
        "dimension_avg": round(sum(dims.values()) / len(dims), 2) if dims else None,
        "blockers": len(info.get("blockers") or []),
        "warnings": len(info.get("warnings") or []),
        "script_seconds": round(script_seconds, 1) if script_seconds else 0.0,
        "card_seconds": as_int(info.get("card_seconds")),
        "target_seconds": target,
        "deviation_pct": round(deviation, 1) if deviation is not None else None,
        "duration_flag": bool(info.get("duration_over")),
        "notes": list(info.get("notes") or []),
    }


def mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 2) if values else None


def load_yaml(path: Path):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, UnicodeDecodeError, yaml.YAMLError):
        return None


def pacing_row(proj: Path, episode: int) -> dict | None:
    """读取单集 beats.yaml，抽出节奏指标；缺分镜返回 None。"""
    data = load_yaml(proj / f"episodes/e{episode:02d}/beats.yaml")
    if not isinstance(data, dict):
        return None
    scenes = [s for s in (data.get("scenes") or []) if isinstance(s, dict)]
    beats = [b for s in scenes for b in (s.get("beats") or []) if isinstance(b, dict)]
    shots = [sh for b in beats for sh in (b.get("shots") or []) if isinstance(sh, dict)]
    if not beats and not shots:
        return None

    seconds = 0.0
    dialogue = 0
    for shot in shots:
        try:
            seconds += float(shot.get("duration_sec") or 0)
        except (TypeError, ValueError):
            pass
        cues = shot.get("dialogue")
        if isinstance(cues, list):
            dialogue += len([cue for cue in cues if isinstance(cue, dict)])

    reveals = 0
    hooks = 0
    turns = 0
    knowledge = 0
    for beat in beats:
        purpose = str(beat.get("purpose") or "")
        move = str(beat.get("conflict_move") or "")
        kind = str(beat.get("beat_type") or "")
        if purpose == "reveal" or move == "reveal":
            reveals += 1
        if kind == "hook":
            hooks += 1
        if kind == "turn" or move in {"turn", "counter"}:
            turns += 1
        delta = beat.get("knowledge_delta")
        if isinstance(delta, dict):
            audience = delta.get("audience")
            characters = delta.get("characters")
            has_audience = isinstance(audience, list) and any(str(a).strip() for a in audience)
            has_chars = isinstance(characters, dict) and any(
                isinstance(v, list) and any(str(x).strip() for x in v)
                for v in characters.values())
            if has_audience or has_chars:
                knowledge += 1

    return {
        "episode": episode,
        "scenes": len(scenes),
        "beats": len(beats),
        "shots": len(shots),
        "seconds": round(seconds, 1),
        "avg_shot": round(seconds / len(shots), 2) if shots else 0,
        "dialogue": dialogue,
        "reveals": reveals,
        "hooks": hooks,
        "turns": turns,
        "knowledge": knowledge,
    }


def pacing_windows(rows: list[dict], size: int = 10) -> list[dict]:
    grouped: dict[int, list[dict]] = {}
    for row in rows:
        grouped.setdefault((row["episode"] - 1) // size, []).append(row)
    windows = []
    for key in sorted(grouped):
        items = sorted(grouped[key], key=lambda row: row["episode"])
        first, last = items[0]["episode"], items[-1]["episode"]
        shots = sum(item["shots"] for item in items)
        seconds = sum(item["seconds"] for item in items)
        windows.append({
            "range": f"e{first:02d}–e{last:02d}",
            "episodes": len(items),
            "avg_beats": round(sum(item["beats"] for item in items) / len(items), 1),
            "avg_shots": round(shots / len(items), 1),
            "avg_shot": round(seconds / shots, 2) if shots else 0,
            "dialogue": sum(item["dialogue"] for item in items),
            "reveals": sum(item["reveals"] for item in items),
            "hooks": sum(item["hooks"] for item in items),
            "turns": sum(item["turns"] for item in items),
            "knowledge": sum(item["knowledge"] for item in items),
        })
    return windows


def build_report(proj: Path, window: int = DEFAULT_WINDOW) -> dict:
    data = status.build_dataset(proj)
    target = as_int(data.get("target"), 90)
    rows = [episode_row(info, target) for info in data.get("episodes") or []]

    pacing_rows = [row for row in (
        pacing_row(proj, as_int(info.get("ep"))) for info in data.get("episodes") or []
    ) if row]
    windows = pacing_windows(pacing_rows)

    reviewed = [row for row in rows if row["total"] is not None]
    dims: dict[str, list[int]] = {}
    for row in reviewed:
        for name, score in row["dimensions"].items():
            dims.setdefault(name, []).append(score)
    dimension_means = {name: mean([float(s) for s in scores]) for name, scores in dims.items()}

    totals = [float(row["total"]) for row in reviewed]
    recent = reviewed[-window:] if window > 0 else []
    previous = reviewed[-2 * window:-window] if window > 0 else []
    recent_mean = mean([float(row["total"]) for row in recent])
    previous_mean = mean([float(row["total"]) for row in previous])

    decisions = read_decisions(proj)
    by_stage = Counter(str(item.get("stage") or "?") for item in decisions)
    by_action = Counter(str(item.get("action") or "?") for item in decisions)
    force_pass = [
        item for item in decisions
        if "force" in str(item.get("action") or "").lower()
    ]

    alerts: list[dict] = []
    if recent_mean is not None and previous_mean is not None:
        if previous_mean - recent_mean >= TOTAL_DROP_ALERT:
            alerts.append({
                "code": "ANALYTICS-SCORE-DROP",
                "level": "warn",
                "message": (
                    f"最近 {len(recent)} 集均分 {recent_mean}，"
                    f"较前 {len(previous)} 集 {previous_mean} 下降 "
                    f"{round(previous_mean - recent_mean, 2)} 分"
                ),
            })
    blocker_eps = [row["episode"] for row in reviewed if row["blockers"] > 0]
    if blocker_eps:
        alerts.append({
            "code": "ANALYTICS-BLOCKERS",
            "level": "warn",
            "message": "仍有未解决 blocker：" + "、".join(f"e{ep:02d}" for ep in blocker_eps),
        })
    if force_pass:
        alerts.append({
            "code": "ANALYTICS-FORCE-PASS",
            "level": "warn",
            "message": f"存在 {len(force_pass)} 次强制通过决策，需回看原因",
        })
    flagged = [row["episode"] for row in reviewed if row["duration_flag"]]
    if flagged:
        alerts.append({
            "code": "ANALYTICS-DURATION",
            "level": "info",
            "message": (
                f"剧本估算时长偏离目标超过 {int(DURATION_TOLERANCE * 100)}%："
                + "、".join(f"e{ep:02d}" for ep in flagged)
            ),
        })
    round_up = [row["episode"] for row in reviewed if as_int(row["round"]) > 1]
    if round_up:
        alerts.append({
            "code": "ANALYTICS-REWORK",
            "level": "info",
            "message": "评审超过 1 轮：" + "、".join(f"e{ep:02d}" for ep in round_up),
        })
    no_reveal = [item["range"] for item in windows if item["reveals"] == 0]
    if no_reveal:
        alerts.append({
            "code": "ANALYTICS-PACING",
            "level": "info",
            "message": "这些区间没有揭示节拍，信息释放可能停滞：" + "、".join(no_reveal),
        })
    long_shot = [item["range"] for item in windows if item["avg_shot"] > 6]
    if long_shot:
        alerts.append({
            "code": "ANALYTICS-PACING",
            "level": "info",
            "message": "这些区间平均镜头超过 6 秒，节奏可能偏慢：" + "、".join(long_shot),
        })

    return {
        "slug": proj.name,
        "episodes": rows,
        "written": sum(1 for row in rows if row["script_seconds"]),
        "reviewed": len(reviewed),
        "target_seconds": target,
        "totals": {
            "mean": mean(totals),
            "min": min(totals) if totals else None,
            "max": max(totals) if totals else None,
            "recent": recent_mean,
            "previous": previous_mean,
            "window": window,
        },
        "dimensions": dimension_means,
        "pacing": {"episodes": pacing_rows, "windows": windows},
        "decisions": {
            "count": len(decisions),
            "by_stage": dict(by_stage),
            "by_action": dict(by_action),
            "force_pass": len(force_pass),
        },
        "alerts": alerts,
        "notes": list(data.get("errors") or []),
    }


# ---------------------------------------------------------------- 输出
def fmt(value: Any, suffix: str = "") -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        text = f"{value:.1f}".rstrip("0").rstrip(".")
    else:
        text = str(value)
    return text + suffix


def render(report: dict) -> str:
    lines = [
        f"# 质量趋势 · {report['slug']}",
        "",
        f"- 已写剧本：{report['written']} / {len(report['episodes'])} 集",
        f"- 已评审：{report['reviewed']} 集",
    ]
    totals = report["totals"]
    if totals["mean"] is not None:
        lines.append(
            f"- 评审总分：均 {fmt(totals['mean'])}，"
            f"区间 {fmt(totals['min'])}–{fmt(totals['max'])}"
        )
    if totals["recent"] is not None:
        compare = "—" if totals["previous"] is None else fmt(totals["previous"])
        lines.append(
            f"- 最近 {totals['window']} 集均分：{fmt(totals['recent'])}"
            f"（上一窗口 {compare}）"
        )
    lines.append("")

    rows = [row for row in report["episodes"] if row["script_seconds"] or row["total"] is not None]
    unwritten = len(report["episodes"]) - len(rows)
    lines.append("## 逐集")
    lines.append("")
    if not rows:
        lines.append("- 暂无已写集。")
        lines.append("")
    else:
        lines.append("| 集 | 状态 | verdict | 轮次 | 总分 | 8 维均分 | blocker | warning | 时长偏差 |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
    for row in rows:
        deviation = "—" if row["deviation_pct"] is None else f"{row['deviation_pct']:+.1f}%"
        lines.append(
            f"| e{row['episode']:02d} | {row['status']} | {fmt(row['verdict'])} | "
            f"{fmt(row['round'])} | {fmt(row['total'])} | {fmt(row['dimension_avg'])} | "
            f"{row['blockers']} | {row['warnings']} | {deviation} |"
        )
    if unwritten:
        lines.append("")
        lines.append(f"未写：{unwritten} 集（不在上表展开）。")
    lines.append("")

    windows = report["pacing"]["windows"]
    lines.append("## 节奏曲线（每 10 集）")
    lines.append("")
    if not windows:
        lines.append("- 暂无分镜数据（缺 beats.yaml）。")
    else:
        lines.append("| 区间 | 集数 | 平均节拍 | 平均镜头 | 平均镜头秒 | 台词行 | 揭示 | 钩子 | 反转 | 信息增量 |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|")
        for item in windows:
            lines.append(
                f"| {item['range']} | {item['episodes']} | {item['avg_beats']} | "
                f"{item['avg_shots']} | {item['avg_shot']} | {item['dialogue']} | "
                f"{item['reveals']} | {item['hooks']} | {item['turns']} | {item['knowledge']} |"
            )
    lines.append("")

    if report["dimensions"]:
        lines.append("## 维度均分")
        lines.append("")
        lines.append("| 维度 | 均分 |")
        lines.append("|---|---|")
        for name, value in report["dimensions"].items():
            lines.append(f"| {name} | {fmt(value)} |")
        lines.append("")

    decisions = report["decisions"]
    lines.append("## 决策")
    lines.append("")
    lines.append(f"- 记录数：{decisions['count']}；强制通过：{decisions['force_pass']}")
    if decisions["by_stage"]:
        lines.append("- 按阶段：" + "、".join(
            f"{k}={v}" for k, v in decisions["by_stage"].items()))
    if decisions["by_action"]:
        lines.append("- 按动作：" + "、".join(
            f"{k}={v}" for k, v in decisions["by_action"].items()))
    lines.append("")

    lines.append("## 告警（advisory）")
    lines.append("")
    if not report["alerts"]:
        lines.append("- 无")
    for item in report["alerts"]:
        lines.append(f"- [{item['level']}] {item['code']}：{item['message']}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Story Lab 质量趋势分析（只读；--write 仅写派生快照）")
    parser.add_argument("slug", help="项目 slug")
    parser.add_argument("--window", type=int, default=DEFAULT_WINDOW,
                        help=f"退化告警窗口，默认 {DEFAULT_WINDOW}")
    parser.add_argument("--write", action="store_true", help="写入 ANALYTICS.md")
    parser.add_argument("--json", action="store_true", help="机器可读输出")
    args = parser.parse_args()

    proj = PROJECTS / args.slug
    if not proj.is_dir():
        print(f"[ERROR] 项目不存在：{proj}", file=sys.stderr)
        return 1
    if args.window < 1:
        print("[ERROR] --window 必须 >= 1", file=sys.stderr)
        return 1

    report = build_report(proj, window=args.window)
    text = render(report)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(text)

    if args.write:
        out = proj / "ANALYTICS.md"
        out.write_text(text, encoding="utf-8")
        print(f"\n已写入 {out.relative_to(ROOT)}（派生快照，可随时删除）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

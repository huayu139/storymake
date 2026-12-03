#!/usr/bin/env python3
"""Story Lab 市场档案汇总（只读；`--write` 仅生成派生快照）。

定位：把 `ideation/research-*.yaml` 里的手工市场数据汇总成一份可拍板的档案，
回答“这个方向现在值不值得做”。不抓取任何外部数据，也不修改事实源。

用法:
    python market.py <slug>                 # 终端输出市场档案
    python market.py <slug> --write         # 另写 MARKET.md（派生快照）
    python market.py <slug> --json          # 机器可读
    python market.py <slug> --stale-months 6

退出码: 0 = 成功；1 = 用法/项目错误。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[4]
PROJECTS = ROOT / "projects"

DEFAULT_STALE_MONTHS = 6


def read_yaml(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, UnicodeDecodeError, yaml.YAMLError):
        return None


def clean(value: Any) -> str:
    return str(value or "").strip()


def month_index(value: str) -> int | None:
    """把 YYYY-MM 转成可比较的月序号；非法返回 None。"""
    try:
        year, month = value.split("-")
        return int(year) * 12 + int(month)
    except (ValueError, AttributeError):
        return None


def months_old(as_of: str, today: date | None = None) -> int | None:
    index = month_index(as_of)
    if index is None:
        return None
    current = today or date.today()
    return current.year * 12 + current.month - index


def benchmarks_of(market: dict) -> list[dict]:
    items = market.get("benchmarks")
    if not isinstance(items, list):
        return []
    out = []
    for item in items:
        if isinstance(item, dict) and clean(item.get("title")):
            out.append({
                "title": clean(item.get("title")),
                "platform": clean(item.get("platform")),
                "signal": clean(item.get("signal")),
                "source": clean(item.get("source")),
                "url": clean(item.get("url")),
            })
    return out


def findings_of(raw: dict) -> list[dict]:
    items = raw.get("findings")
    if not isinstance(items, list):
        return []
    out = []
    for item in items:
        if not isinstance(item, dict):
            continue
        claim = clean(item.get("claim"))
        source = clean(item.get("source"))
        if not claim:
            continue
        confidence = clean(item.get("confidence")).lower() or "unknown"
        out.append({"claim": claim, "source": source, "confidence": confidence})
    return out


def build_report(proj: Path, stale_months: int = DEFAULT_STALE_MONTHS) -> dict:
    ideation = proj / "ideation"
    files = sorted(ideation.glob("research-*.yaml")) if ideation.is_dir() else []
    directions: list[dict] = []
    alerts: list[dict] = []
    all_benchmarks: list[dict] = []
    all_findings: list[dict] = []

    for path in files:
        raw = read_yaml(path)
        if not isinstance(raw, dict):
            alerts.append({
                "code": "MARKET-BAD-FILE",
                "level": "warn",
                "message": f"{path.name} 无法解析为对象，已跳过",
            })
            continue
        market = raw.get("market") if isinstance(raw.get("market"), dict) else {}
        as_of = clean(market.get("as_of"))
        benchmarks = benchmarks_of(market)
        findings = findings_of(raw)
        age = months_old(as_of)
        if not market:
            alerts.append({
                "code": "MARKET-MISSING",
                "level": "warn",
                "message": f"{path.name} 未填 market 档案（as_of/platform/genre/benchmarks）",
            })
        elif age is not None and age > stale_months:
            alerts.append({
                "code": "MARKET-STALE",
                "level": "info",
                "message": f"{path.name} 数据截至 {as_of}，已超过 {stale_months} 个月，建议复核",
            })
        if not benchmarks:
            alerts.append({
                "code": "MARKET-NO-BENCHMARK",
                "level": "warn",
                "message": f"{path.name} 没有有效对标（benchmarks ≥2 更稳）",
            })
        if not findings:
            alerts.append({
                "code": "MARKET-NO-FINDING",
                "level": "warn",
                "message": f"{path.name} 没有有效 findings，结论缺少证据",
            })
        high = sum(1 for item in findings if item["confidence"] == "high")
        if findings and high == 0:
            alerts.append({
                "code": "MARKET-LOW-CONFIDENCE",
                "level": "info",
                "message": f"{path.name} 没有 high 置信度证据，结论宜谨慎",
            })

        direction = clean(raw.get("direction")) or path.stem
        directions.append({
            "file": path.name,
            "direction": direction,
            "as_of": as_of,
            "age_months": age,
            "platform": clean(market.get("platform")),
            "genre": clean(market.get("genre")),
            "benchmarks": benchmarks,
            "findings": findings,
            "verdict": clean(raw.get("verdict")),
        })
        all_benchmarks.extend(benchmarks)
        all_findings.extend(findings)

    sources = sorted({item["source"] for item in all_findings if item["source"]})
    if not files:
        alerts.append({
            "code": "MARKET-NONE",
            "level": "warn",
            "message": "没有调研文件（ideation/research-*.yaml），市场档案为空",
        })

    return {
        "slug": proj.name,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "stale_months": stale_months,
        "directions": directions,
        "benchmarks": all_benchmarks,
        "findings": all_findings,
        "sources": sources,
        "coverage": {
            "research_files": len(files),
            "directions": len(directions),
            "benchmarks": len(all_benchmarks),
            "findings": len(all_findings),
            "sources": len(sources),
        },
        "alerts": alerts,
    }


# ---------------------------------------------------------------- 输出
def md_cell(value: Any) -> str:
    return clean(value).replace("|", "／") or "—"


def render(report: dict) -> str:
    lines = [
        f"# 市场档案 · {report['slug']}",
        "",
        "> 数据来源：`ideation/research-*.yaml` 的手工记录；本文件是派生快照，可随时删除重建。",
        "",
        f"- 调研文件：{report['coverage']['research_files']} 份",
        f"- 方向：{report['coverage']['directions']} 个",
        f"- 对标：{report['coverage']['benchmarks']} 条",
        f"- 证据：{report['coverage']['findings']} 条 / 来源 {report['coverage']['sources']} 个",
        "",
        "## 方向总览",
        "",
        "| 方向 | 数据截至 | 平台 | 赛道 | 对标数 | 证据数 | 结论 |",
        "|---|---|---|---|---|---|---|",
    ]
    for item in report["directions"]:
        lines.append(
            f"| {md_cell(item['direction'])} | {md_cell(item['as_of'])} | "
            f"{md_cell(item['platform'])} | {md_cell(item['genre'])} | "
            f"{len(item['benchmarks'])} | {len(item['findings'])} | "
            f"{md_cell(item['verdict'])} |"
        )
    if not report["directions"]:
        lines.append("| — | — | — | — | 0 | 0 | — |")
    lines.append("")

    lines.append("## 对标")
    lines.append("")
    if report["benchmarks"]:
        lines.append("| 作品/账号 | 平台 | 信号 | 来源 |")
        lines.append("|---|---|---|---|")
        seen = set()
        for item in report["benchmarks"]:
            key = (item["title"], item["platform"], item["source"])
            if key in seen:
                continue
            seen.add(key)
            lines.append(
                f"| {md_cell(item['title'])} | {md_cell(item['platform'])} | "
                f"{md_cell(item['signal'])} | {md_cell(item['source'])} |"
            )
    else:
        lines.append("- 暂无可核对对标。")
    lines.append("")

    lines.append("## 证据")
    lines.append("")
    if report["findings"]:
        lines.append("| 结论 | 来源 | 置信度 |")
        lines.append("|---|---|---|")
        for item in report["findings"][:30]:
            lines.append(
                f"| {md_cell(item['claim'])} | {md_cell(item['source'])} | "
                f"{md_cell(item['confidence'])} |"
            )
        if len(report["findings"]) > 30:
            lines.append(f"| …其余 {len(report['findings']) - 30} 条见源文件 | — | — |")
    else:
        lines.append("- 暂无有效证据。")
    lines.append("")

    lines.append("## 缺口与提醒（advisory）")
    lines.append("")
    if not report["alerts"]:
        lines.append("- 无")
    for item in report["alerts"]:
        lines.append(f"- [{item['level']}] {item['code']}：{item['message']}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Story Lab 市场档案汇总（只读；--write 仅写派生快照）")
    parser.add_argument("slug", help="项目 slug")
    parser.add_argument("--write", action="store_true", help="写入 MARKET.md")
    parser.add_argument("--json", action="store_true", help="机器可读输出")
    parser.add_argument("--stale-months", type=int, default=DEFAULT_STALE_MONTHS,
                        help=f"数据过期阈值，默认 {DEFAULT_STALE_MONTHS} 个月")
    args = parser.parse_args()

    proj = PROJECTS / args.slug
    if not proj.is_dir():
        print(f"[ERROR] 项目不存在：{proj}", file=sys.stderr)
        return 1
    if args.stale_months < 1:
        print("[ERROR] --stale-months 必须 >= 1", file=sys.stderr)
        return 1

    report = build_report(proj, stale_months=args.stale_months)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        text = render(report)
        print(text)
        if args.write:
            out = proj / "MARKET.md"
            out.write_text(text, encoding="utf-8")
            print(f"\n已写入 {out.relative_to(ROOT)}（派生快照，可随时删除）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

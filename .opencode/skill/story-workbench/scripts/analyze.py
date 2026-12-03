#!/usr/bin/env python3
"""Story Lab 长文拆稿与文风分析（只读报告）。

定位：把已有小说/剧本稿拆成“可拍候选”，供人确认后再进入 S1–S6。
本脚本不写 `bible/`、`structure/`、`episodes/`；`--write` 只生成派生快照
`projects/<slug>/ANALYSIS.md`，随时可删。

用法:
    python analyze.py <slug> --file <稿件路径>            # 终端报告
    python analyze.py <slug> --file <稿件路径> --write    # 另写 ANALYSIS.md
    python analyze.py <slug> --file <稿件路径> --json     # 机器可读
    python analyze.py <slug> --file episodes/e01/script.md

退出码: 0 = 成功；1 = 用法/文件错误。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[4]
PROJECTS = ROOT / "projects"

CJK_RE = re.compile(r"[\u4e00-\u9fff]")
SENTENCE_RE = re.compile(r"[^。！？!?…\n]+[。！？!?…]*")
CHAPTER_PATTERNS = (
    re.compile(r"(?m)^\s*(第[0-9一二三四五六七八九十百千零两]+[章节回幕][^\n]*)$"),
    re.compile(r"(?m)^\s*(Chapter\s+\d+[^\n]*)$", re.IGNORECASE),
)
HEADING_RE = re.compile(r"(?m)^\s*#{1,3}\s+(.+)$")
SCENE_TITLE_RE = re.compile(r"(?m)^\s*##\s*场景\s*\d*\s*[：:]\s*(.+)$")
LOCATION_RE = re.compile(r"地点[:：]\s*([^｜|\n]+)")
PROP_LIST_RE = re.compile(r"物件[:：]\s*([^｜|\n]+)")
CAST_RE = re.compile(r"【人物】\s*([^｜|\s]+)")
SPEAKER_RE = re.compile(r"^\s*([\u4e00-\u9fffA-Za-z0-9·]{1,12})\s*[：:]")
ATTR_RE = re.compile(
    r"(?:^|[，。！？\s“\"」』])(?:对|向|朝|跟|和|被|让|给)?"
    r"([\u4e00-\u9fff]{2,4})(?:说道|说|问道|问|喊道|喊|叫道|开口|冷笑|低声)"
    r"[：:，,]?\s*[“\"「]"
)

STOP_LABELS = {
    "时间", "地点", "景别", "机位", "光线", "色调", "物件", "风格", "站位",
    "距离", "权力", "支点", "走位", "开篇", "上承", "关系", "空间", "转场",
    "承接", "重定位", "人物", "场景", "调度", "场接", "节拍", "集", "备注",
    "说明", "注意", "本章", "前情", "摘要",
}
STOP_NAMES = {
    "他", "她", "它", "他们", "她们", "我们", "你们", "我", "你", "自己",
    "有人", "众人", "所有人", "对方", "男人", "女人", "老人", "孩子", "大家",
    "两人", "二人", "三人", "旁人", "众人", "没人", "谁", "什么",
}
CONFIDENCE_WORDS = ("high", "medium", "low")


# ---------------------------------------------------------------- 读文件
def resolve_file(proj: Path, value: str) -> Path:
    raw = Path(value).expanduser()
    candidates = [raw] if raw.is_absolute() else [proj / raw, ROOT / raw, Path.cwd() / raw]
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(f"稿件不存在：{value}")


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="ignore")


def load_yaml(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, UnicodeDecodeError, yaml.YAMLError):
        return None


def clean(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def cjk_len(text: str) -> int:
    return len(CJK_RE.findall(text))


# ---------------------------------------------------------------- 章节
def build_segments(text: str, matches: list[re.Match], label: str) -> list[dict]:
    segments: list[dict] = []
    if matches and matches[0].start() > 0:
        head = text[:matches[0].start()].strip()
        if head:
            segments.append({"title": "开篇", "body": head, "kind": label})
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        title = clean(match.group(1))[:60] or f"{label} {index + 1}"
        segments.append({"title": title, "body": text[start:end].strip(), "kind": label})
    return segments


def split_chapters(text: str, chunk_chars: int = 3000) -> list[dict]:
    for pattern in CHAPTER_PATTERNS:
        matches = list(pattern.finditer(text))
        if len(matches) >= 2:
            return build_segments(text, matches, "章节")
    headings = list(HEADING_RE.finditer(text))
    if len(headings) >= 2:
        return build_segments(text, headings, "标题")
    # 无标题：按字数切段，保证长文也能得到结构视图。
    segments = []
    for index in range(0, len(text), chunk_chars):
        body = text[index:index + chunk_chars].strip()
        if body:
            segments.append({
                "title": f"片段 {len(segments) + 1}",
                "body": body,
                "kind": "片段",
            })
    return segments


# ---------------------------------------------------------------- 人物/场景/道具
def known_characters(proj: Path) -> list[dict]:
    out = []
    for path in sorted((proj / "bible/characters").glob("*.yaml")):
        data = load_yaml(path)
        if not isinstance(data, dict):
            continue
        name = clean(data.get("name")) or clean(data.get("id")) or path.stem
        aliases = [clean(a) for a in (data.get("aliases") or []) if clean(a)]
        out.append({"name": name, "aliases": aliases, "file": path.name})
    return out


def known_props(proj: Path) -> list[dict]:
    data = load_yaml(proj / "bible/props.yaml")
    items = data.get("props") if isinstance(data, dict) else data
    out = []
    for item in items or []:
        if not isinstance(item, dict):
            continue
        name = clean(item.get("name")) or clean(item.get("id"))
        if not name:
            continue
        aliases = [clean(a) for a in (item.get("aliases") or []) if clean(a)]
        out.append({"name": name, "aliases": aliases})
    return out


def speaker_ok(name: str) -> bool:
    """台词标签过滤：排除“他答/她问”这类叙述归因与场景字段。"""
    name = clean(name)
    if not name or name in STOP_NAMES or name in STOP_LABELS:
        return False
    if name[0] in "他她它我你您":
        return False
    return not any(ch in name for ch in ("说", "道", "问", "答", "喊", "叫", "笑", "叹"))


def add_counter(counter: dict, name: str, chapter: int, sample: str = "", source: str = "") -> None:
    name = clean(name)
    if not name or name in STOP_NAMES or name in STOP_LABELS:
        return
    if not 1 <= len(name) <= 12:
        return
    item = counter.setdefault(name, {
        "name": name, "count": 0, "first": chapter, "samples": [], "sources": set(),
    })
    item["count"] += 1
    item["first"] = min(item["first"], chapter)
    if source:
        item["sources"].add(source)
    if sample and sample not in item["samples"] and len(item["samples"]) < 3:
        item["samples"].append(sample[:60])


def extract_characters(segments: list[dict], text: str, project_chars: list[dict]) -> list[dict]:
    counter: dict[str, dict] = {}
    for index, seg in enumerate(segments, 1):
        for line in seg["body"].splitlines():
            cast = CAST_RE.search(line)
            if cast:
                add_counter(counter, cast.group(1), index, source="人物标注")
            speaker = SPEAKER_RE.match(line)
            if speaker and speaker_ok(speaker.group(1)):
                rest = line[speaker.end():].strip()
                add_counter(counter, speaker.group(1), index, sample=rest, source="台词标签")
            for attr in ATTR_RE.finditer(line):
                add_counter(counter, attr.group(1), index, source="叙述")

    # 已有人物卡：按全文出现次数补强，避免小说稿没有台词标签时漏人。
    for item in project_chars:
        for name in [item["name"], *item["aliases"]]:
            count = text.count(name)
            if count <= 0:
                continue
            target = counter.setdefault(name, {
                "name": name, "count": 0, "first": 1, "samples": [], "sources": set(),
            })
            target["count"] += count
            target["sources"].add("人物卡命中")

    rows = []
    for item in counter.values():
        item["sources"] = sorted(item["sources"])
        rows.append(item)
    return sorted(rows, key=lambda row: (-row["count"], row["name"]))


def extract_scenes(segments: list[dict], text: str) -> list[dict]:
    counter: Counter = Counter()
    titles = []
    for title in SCENE_TITLE_RE.findall(text):
        name = clean(title)
        titles.append(name)
        counter[name] += 1
    for location in LOCATION_RE.findall(text):
        name = clean(location)
        # 场景标题通常比“地点”更完整（含时间/子地点），避免同一场重复登记。
        if any(name in title for title in titles):
            continue
        counter[name] += 1
    return [{"name": name, "count": count} for name, count in counter.most_common() if name]


def extract_props(text: str, project_props: list[dict]) -> list[dict]:
    rows = []
    for item in project_props:
        count = sum(text.count(name) for name in [item["name"], *item["aliases"]])
        if count:
            rows.append({"name": item["name"], "count": count, "source": "道具登记"})
    listed: Counter = Counter()
    for group in PROP_LIST_RE.findall(text):
        for part in re.split(r"[、，,/／]", group):
            name = clean(part)
            if name:
                listed[name] += 1
    known = {row["name"] for row in rows}
    for name, count in listed.most_common():
        if name not in known:
            rows.append({"name": name, "count": count, "source": "场景物件"})
    return sorted(rows, key=lambda row: (-row["count"], row["name"]))


# ---------------------------------------------------------------- 文风
def split_sentences(text: str) -> list[str]:
    return [clean(item) for item in SENTENCE_RE.findall(text) if cjk_len(item) >= 2]


def load_words(proj: Path) -> dict:
    skill = Path(__file__).resolve().parent.parent
    cliches = load_yaml(skill / "config/cliches.json") or {}
    fuzzy = load_yaml(skill / "config/fuzzy-words.json") or {}
    terms = []
    for word in cliches.get("ai_isms") or []:
        terms.append(("AI 腔", clean(word)))
    for item in cliches.get("banned") or []:
        if isinstance(item, dict):
            terms.append(("套路", clean(item.get("name"))))
    for word in fuzzy.get("fuzzy_words") or []:
        terms.append(("模糊词", clean(word)))
    for word in fuzzy.get("psych_words") or []:
        terms.append(("心理词", clean(word)))
    return {"terms": [(kind, word) for kind, word in terms if word]}


def word_hits(text: str, terms: list[tuple[str, str]]) -> list[dict]:
    rows = []
    for kind, word in terms:
        count = text.count(word)
        if not count:
            continue
        first_line = 0
        for index, line in enumerate(text.splitlines(), 1):
            if word in line:
                first_line = index
                break
        rows.append({"kind": kind, "word": word, "count": count, "line": first_line})
    return sorted(rows, key=lambda row: (-row["count"], row["kind"], row["word"]))


def style_stats(text: str, segments: list[dict]) -> dict:
    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    sentences = split_sentences(text)
    dialogue_lines = []
    for line in text.splitlines():
        if "“" in line or "”" in line or SPEAKER_RE.match(line):
            dialogue_lines.append(line)
    dialogue_text = "\n".join(dialogue_lines)
    starters = Counter()
    for sentence in sentences:
        head = sentence[:2]
        if cjk_len(head) >= 2:
            starters[head] += 1
    grams = Counter()
    for match in re.finditer(r"[\u4e00-\u9fff]{4}", text):
        grams[match.group(0)] += 1
    repeated = [(gram, count) for gram, count in grams.most_common(200) if count >= 4][:8]
    return {
        "chars": len(text),
        "cjk_chars": cjk_len(text),
        "paragraphs": len(paragraphs),
        "sentences": len(sentences),
        "avg_sentence_cjk": round(
            sum(cjk_len(s) for s in sentences) / len(sentences), 1) if sentences else 0,
        "dialogue_lines": len(dialogue_lines),
        "dialogue_ratio": round(
            cjk_len(dialogue_text) / cjk_len(text) * 100, 1) if cjk_len(text) else 0,
        "top_starters": starters.most_common(8),
        "repeated_grams": repeated,
    }


def speaker_voices(text: str) -> list[dict]:
    voices: dict[str, list[str]] = {}
    for line in text.splitlines():
        speaker = SPEAKER_RE.match(line)
        if not speaker or not speaker_ok(speaker.group(1)):
            continue
        content = clean(line[speaker.end():])
        if cjk_len(content) < 2:
            continue
        voices.setdefault(speaker.group(1), []).append(content)
    rows = []
    for name, lines in voices.items():
        avg = round(sum(cjk_len(item) for item in lines) / len(lines), 1)
        rows.append({
            "name": name,
            "lines": len(lines),
            "avg_cjk": avg,
            "samples": lines[:3],
        })
    return sorted(rows, key=lambda row: (-row["lines"], row["name"]))


def hook_stats(segments: list[dict]) -> dict:
    hooked = 0
    questions = 0
    details = []
    for index, seg in enumerate(segments, 1):
        lines = [line.strip() for line in seg["body"].splitlines() if line.strip()]
        tail = lines[-1] if lines else ""
        question = tail.count("？") + tail.count("?")
        questions += question
        is_hook = question > 0 or "……" in tail or "..." in tail or tail.endswith(("”", '"'))
        if is_hook:
            hooked += 1
        details.append({
            "index": index,
            "title": seg["title"],
            "tail": tail[:80],
            "hook": is_hook,
        })
    return {
        "chapters": len(segments),
        "hooked": hooked,
        "ratio": round(hooked / len(segments) * 100, 1) if segments else 0,
        "questions": questions,
        "details": details,
    }


def release_markers(text: str) -> dict:
    words = ("原来", "真相", "其实", "发现", "意识到", "秘密", "竟然")
    counts = {word: text.count(word) for word in words}
    total = sum(counts.values())
    cjk = cjk_len(text)
    return {
        "counts": counts,
        "total": total,
        "per_1000": round(total / cjk * 1000, 2) if cjk else 0,
    }


# ---------------------------------------------------------------- 组装
def analyze(proj: Path, path: Path) -> dict:
    text = read_text(path)
    segments = [seg for seg in split_chapters(text) if cjk_len(seg["body"]) > 0]
    characters = extract_characters(segments, text, known_characters(proj))
    scenes = extract_scenes(segments, text)
    props = extract_props(text, known_props(proj))
    style = style_stats(text, segments)
    hooks = hook_stats(segments)
    hits = word_hits(text, load_words(proj)["terms"])
    return {
        "slug": proj.name,
        "file": str(path),
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "chapters": [
            {
                "index": index,
                "title": seg["title"],
                "kind": seg["kind"],
                "cjk_chars": cjk_len(seg["body"]),
                "dialogue_lines": sum(
                    1 for line in seg["body"].splitlines()
                    if "“" in line or "”" in line or SPEAKER_RE.match(line)),
            }
            for index, seg in enumerate(segments, 1)
        ],
        "characters": characters,
        "scenes": scenes,
        "props": props,
        "style": style,
        "voices": speaker_voices(text),
        "hooks": hooks,
        "release": release_markers(text),
        "word_hits": hits,
    }


# ---------------------------------------------------------------- 输出
def md_cell(value: Any) -> str:
    return clean(value).replace("|", "／") or "—"


def render(report: dict) -> str:
    style = report["style"]
    hooks = report["hooks"]
    release = report["release"]
    lines = [
        f"# 拆稿分析 · {report['slug']}",
        "",
        f"> 来源：`{report['file']}`；本文件是只读派生报告，不写事实源，可随时删除。",
        "",
        "## 概览",
        "",
        f"- 汉字数：{style['cjk_chars']}（总字符 {style['chars']}）",
        f"- 段落：{style['paragraphs']}；句子：{style['sentences']}；平均句长：{style['avg_sentence_cjk']} 字",
        f"- 对白行：{style['dialogue_lines']}；对白占比：{style['dialogue_ratio']}%",
        f"- 章节/片段：{hooks['chapters']}；章末钩子比例：{hooks['ratio']}%",
        f"- 信息释放词频：{release['total']} 次（每千字 {release['per_1000']}）",
        "",
        "## 章节",
        "",
        "| # | 标题 | 类型 | 汉字 | 对白行 |",
        "|---|---|---|---|---|",
    ]
    for item in report["chapters"]:
        lines.append(
            f"| {item['index']} | {md_cell(item['title'])} | {item['kind']} | "
            f"{item['cjk_chars']} | {item['dialogue_lines']} |"
        )
    lines.append("")

    lines.append("## 人物候选")
    lines.append("")
    if report["characters"]:
        lines.append("| 名称 | 次数 | 首现 | 来源 | 台词样本 |")
        lines.append("|---|---|---|---|---|")
        for item in report["characters"][:30]:
            sample = " / ".join(item["samples"][:2])
            lines.append(
                f"| {md_cell(item['name'])} | {item['count']} | {item['first']} | "
                f"{md_cell('、'.join(item['sources']))} | {md_cell(sample)} |"
            )
        if len(report["characters"]) > 30:
            lines.append(f"| …其余 {len(report['characters']) - 30} 人 | — | — | — | — |")
    else:
        lines.append("- 未识别到人物候选（可补台词标签或人物标注）。")
    lines.append("")

    lines.append("## 场景候选")
    lines.append("")
    if report["scenes"]:
        lines.append("| 场景 | 次数 |")
        lines.append("|---|---|")
        for item in report["scenes"][:20]:
            lines.append(f"| {md_cell(item['name'])} | {item['count']} |")
    else:
        lines.append("- 未识别到场景标记（小说稿没有显式场景属正常）。")
    lines.append("")

    lines.append("## 道具候选")
    lines.append("")
    if report["props"]:
        lines.append("| 道具 | 次数 | 来源 |")
        lines.append("|---|---|---|")
        for item in report["props"][:20]:
            lines.append(f"| {md_cell(item['name'])} | {item['count']} | {md_cell(item['source'])} |")
    else:
        lines.append("- 未识别到已登记道具或场景物件。")
    lines.append("")

    lines.append("## 钩子与信息释放")
    lines.append("")
    lines.append(f"- 章末钩子：{hooks['hooked']} / {hooks['chapters']}（{hooks['ratio']}%）")
    lines.append(f"- 章末问句：{hooks['questions']} 处")
    lines.append("- 信息释放词频：" + "、".join(
        f"{word}={count}" for word, count in release["counts"].items() if count) if release["total"] else "- 信息释放词频：无")
    lines.append("")
    hooked = [item for item in hooks["details"] if item["hook"]]
    if hooked:
        lines.append("章末钩子样本：")
        for item in hooked[:5]:
            lines.append(f"- 第 {item['index']} 段《{item['title']}》：{md_cell(item['tail'])}")
        lines.append("")

    lines.append("## 文风")
    lines.append("")
    lines.append(f"- 平均句长：{style['avg_sentence_cjk']} 字；对白占比：{style['dialogue_ratio']}%")
    if style["top_starters"]:
        lines.append("- 高频句首：" + "、".join(f"{word}×{count}" for word, count in style["top_starters"]))
    if style["repeated_grams"]:
        lines.append("- 高频片段（可能是人名/口头禅/重复表达）：" + "、".join(
            f"{word}×{count}" for word, count in style["repeated_grams"]))
    lines.append("")

    if report["voices"]:
        lines.append("### 角色台词句长")
        lines.append("")
        lines.append("| 角色 | 台词行 | 平均字数 | 样本 |")
        lines.append("|---|---|---|---|")
        for item in report["voices"][:20]:
            lines.append(
                f"| {md_cell(item['name'])} | {item['lines']} | {item['avg_cjk']} | "
                f"{md_cell(' / '.join(item['samples'][:2]))} |"
            )
        lines.append("")

    lines.append("## 禁用词与套路命中")
    lines.append("")
    if report["word_hits"]:
        lines.append("| 类型 | 词 | 次数 | 首行 |")
        lines.append("|---|---|---|---|")
        for item in report["word_hits"][:30]:
            lines.append(
                f"| {md_cell(item['kind'])} | {md_cell(item['word'])} | "
                f"{item['count']} | {item['line']} |"
            )
    else:
        lines.append("- 未命中 `cliches.json` / `fuzzy-words.json`。")
    lines.append("")

    lines.append("## 改编清单（人工确认后再写事实源）")
    lines.append("")
    lines.append("- [ ] 确认主线与主角欲望，写入 `bible/premise.md`")
    lines.append("- [ ] 确认人物候选，按模板补 `want/fear/secret/lie/wound/voice_samples`")
    lines.append("- [ ] 确认关系边与权力差，写入 `bible/relations.yaml`")
    lines.append("- [ ] 确认场景锚点与道具登记，写入 `bible/scenes.yaml` / `props.yaml`")
    lines.append("- [ ] 确认章节→集数映射，再进入 S4 结构 / S5 场景卡")
    lines.append("- [ ] 本报告中的所有名称与判断均需人工复核，脚本不自动立项")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Story Lab 长文拆稿与文风分析（只读；--write 仅写派生快照）")
    parser.add_argument("slug", help="项目 slug")
    parser.add_argument("--file", required=True, help="稿件路径（项目内相对路径或绝对路径）")
    parser.add_argument("--write", action="store_true", help="写入 ANALYSIS.md")
    parser.add_argument("--json", action="store_true", help="机器可读输出")
    args = parser.parse_args()

    proj = PROJECTS / args.slug
    if not proj.is_dir():
        print(f"[ERROR] 项目不存在：{proj}", file=sys.stderr)
        return 1
    try:
        path = resolve_file(proj, args.file)
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1
    if path.stat().st_size > 5 * 1024 * 1024:
        print("[ERROR] 稿件超过 5MB，请先分卷", file=sys.stderr)
        return 1

    report = analyze(proj, path)
    text = render(report)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(text)
        if args.write:
            out = proj / "ANALYSIS.md"
            out.write_text(text, encoding="utf-8")
            print(f"\n已写入 {out.relative_to(ROOT)}（派生快照，可随时删除）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

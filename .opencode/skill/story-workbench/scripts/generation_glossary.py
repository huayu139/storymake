#!/usr/bin/env python3
"""英文生成派生层导出器：generation/eNN.glossary.yaml → exports/eNN/glossary.json。

用法:
    generation_glossary.py <slug> --episode N [--write] [--check]

- 读取 projects/<slug>/generation/eNN.glossary.yaml（英文源，可人工确认）。
- 合并 projects/<slug>/episodes/eNN/publish.yaml 的发布物料：
  下游 00-story-import 从 glossary **顶层**读取 cover_text/post_copy/hashtags/
  comment_pin/cta/hook_type/question_left_open，因此这里做扁平化。
- 记录源文件 sha256 到 generated_from，便于判断派生层是否过期。
- 默认只打印摘要；--write 写 projects/<slug>/exports/eNN/glossary.json；
  --check 比对磁盘产物是否与重新生成一致（不一致退出码 2）。

设计原则:
- 通用：不硬编码任何剧情、角色、道具或场景；全部从项目文件读取。
- 幂等：同一份输入重复导出，输出字节一致。
- 只读事实源：本脚本只写 exports/ 下的派生产物，不改 bible/episodes。

退出码: 0 成功；1 用法/文件错误；2 --check 发现过期。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import yaml

# 本脚本位于 .opencode/skill/story-workbench/scripts/generation_glossary.py
ROOT = Path(__file__).resolve().parents[4]

# publish.yaml 字段 → glossary 顶层键（下游实际读取的位置）
PUBLISH_TO_GLOSSARY = {
    "cover_text": "cover_text",
    "post_copy": "post_copy",
    "hashtags": "hashtags",
    "comment_pin": "comment_pin",
    "cta": "cta",
    "hook_type": "hook_type",
    # 下游用 question_left_open 作为 release.next_episode_hint
    "next_episode_hint": "question_left_open",
}

# 参与 generated_from 哈希的源文件（存在才纳入）
SOURCE_GLOBS = (
    "bible/characters/*.yaml",
    "bible/scenes.yaml",
    "bible/props.yaml",
    "bible/relations.yaml",
    "structure/hooks.yaml",
)


def read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def collect_sources(proj: Path, episode: int, glossary_path: Path) -> list[Path]:
    """收集参与哈希的源文件，保持稳定顺序。"""
    sources: list[Path] = [glossary_path]
    for pattern in SOURCE_GLOBS:
        sources.extend(sorted(proj.glob(pattern)))
    for name in (
        f"episodes/e{episode:02d}/cards.yaml",
        f"episodes/e{episode:02d}/beats.yaml",
        f"episodes/e{episode:02d}/state.yaml",
        f"episodes/e{episode:02d}/publish.yaml",
        f"episodes/e{episode:02d}/script.md",
    ):
        path = proj / name
        if path.is_file():
            sources.append(path)
    # 去重并保持顺序
    seen: set[str] = set()
    ordered: list[Path] = []
    for path in sources:
        key = str(path.resolve())
        if key in seen:
            continue
        seen.add(key)
        ordered.append(path)
    return ordered


def build_glossary(proj: Path, episode: int) -> dict[str, Any]:
    glossary_path = proj / f"generation/e{episode:02d}.glossary.yaml"
    if not glossary_path.is_file():
        raise FileNotFoundError(
            f"缺少英文派生层源文件: {rel(glossary_path)}\n"
            f"请先创建 generation/e{episode:02d}.glossary.yaml"
        )
    data = read_yaml(glossary_path)
    if not isinstance(data, dict):
        raise ValueError(f"{rel(glossary_path)} 顶层必须是对象")

    # 发布物料：publish.yaml 是唯一来源，扁平化到 glossary 顶层
    publish_path = proj / f"episodes/e{episode:02d}/publish.yaml"
    if publish_path.is_file():
        publish = read_yaml(publish_path)
        if isinstance(publish, dict):
            for src_key, dst_key in PUBLISH_TO_GLOSSARY.items():
                if src_key in publish and publish[src_key] not in (None, "", [], {}):
                    data[dst_key] = publish[src_key]
            # 保留一份镜像，便于人工阅读；下游忽略该键
            data["release"] = {
                "title": publish.get("title", ""),
                "cover_text": publish.get("cover_text", ""),
                "post_copy": publish.get("post_copy", ""),
                "hashtags": publish.get("hashtags", []),
                "comment_pin": publish.get("comment_pin", ""),
                "cta": publish.get("cta", ""),
                "next_episode_hint": publish.get("next_episode_hint", ""),
            }

    # 源文件哈希（相对路径 + sha256），用于判断派生层是否过期
    data["generated_from"] = [
        {"path": rel(path), "sha256": sha256(path)}
        for path in collect_sources(proj, episode, glossary_path)
    ]
    return data


def dump(data: dict[str, Any]) -> str:
    """稳定序列化：sort_keys 保证幂等。"""
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="英文生成派生层导出器")
    ap.add_argument("slug", help="项目目录名 projects/<slug>")
    ap.add_argument("--episode", type=int, required=True, help="集号（1 起）")
    ap.add_argument("--write", action="store_true", help="写入 exports/eNN/glossary.json")
    ap.add_argument("--check", action="store_true", help="只校验磁盘产物是否最新")
    args = ap.parse_args(argv)

    proj = ROOT / "projects" / args.slug
    if not proj.is_dir():
        print(f"项目不存在: {proj}", file=sys.stderr)
        return 1

    try:
        data = build_glossary(proj, args.episode)
    except (FileNotFoundError, ValueError, yaml.YAMLError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    text = dump(data)
    out_path = proj / f"exports/e{args.episode:02d}/glossary.json"

    if args.check:
        if not out_path.is_file():
            print(f"缺少产物: {rel(out_path)}", file=sys.stderr)
            return 2
        if out_path.read_text(encoding="utf-8") != text:
            print(f"产物已过期: {rel(out_path)}", file=sys.stderr)
            return 2
        print(f"OK — {rel(out_path)} 是最新的")
        return 0

    # 摘要
    chars = data.get("characters") or {}
    props = data.get("props") or {}
    scenes = data.get("scenes") or {}
    print(f"项目: {args.slug}  第 {args.episode} 集")
    print(f"角色 {len(chars)} / 道具 {len(props)} / 场景 {len(scenes)}")
    print(f"音效映射 {len(data.get('sfx') or {})} / 环境音映射 {len(data.get('ambience') or {})}")
    release_keys = [k for k in ("cover_text", "post_copy", "hashtags", "comment_pin", "cta") if data.get(k)]
    print(f"发布物料: {', '.join(release_keys) or '未提供'}")
    print(f"源文件 {len(data.get('generated_from') or [])} 个")

    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
        print(f"已写入 {rel(out_path)}")
    else:
        print("（未加 --write，仅打印摘要）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

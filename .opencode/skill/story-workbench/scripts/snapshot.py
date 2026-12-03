#!/usr/bin/env python3
"""Story Lab 项目快照与回滚（派生备份，不是事实源）。

定位：`projects/<slug>/.snapshots/` 下保存事实源的时间点副本；快照可随时删除，
回滚前会自动再留一份 `pre-restore` 快照，避免误操作丢内容。

用法:
    python snapshot.py <slug>                       # 创建快照
    python snapshot.py <slug> --label 改e01之前
    python snapshot.py <slug> --list
    python snapshot.py <slug> --restore <id> --yes  # 回滚（先自动留档）
    python snapshot.py <slug> --list --json

退出码: 0 = 成功；1 = 用法/项目/校验错误。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[4]
PROJECTS = ROOT / "projects"

SNAPSHOT_DIR = ".snapshots"
MANIFEST = "manifest.json"
ARCHIVE = "snapshot.tar.gz"
SCHEMA_VERSION = 1

# 纳入快照的事实源：只收创作事实，不收回滚产物、缓存与导出。
TOP_FILES = ("project.yaml", "decisions.jsonl")
TOP_DIRS = ("bible", "structure", "episodes", "ideation")
EXCLUDE_NAMES = {"PROJECT.md", "STATUS.md", "CONTINUITY.md", "ANALYTICS.md", "MARKET.md", "ANALYSIS.md"}
EXCLUDE_PARTS = {".index", ".snapshots", "exports", "__pycache__"}

ID_RE = re.compile(r"^[^/\\]+$")


# ---------------------------------------------------------------- 工具
def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def safe_label(label: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", (label or "").lower())
    return text.strip("-")[:24]


def sha256_of(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
            size += len(chunk)
    return digest.hexdigest(), size


def collect_files(proj: Path) -> list[Path]:
    files: list[Path] = []
    for name in TOP_FILES:
        path = proj / name
        if path.is_file():
            files.append(path)
    for name in TOP_DIRS:
        base = proj / name
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(proj)
            if any(part in EXCLUDE_PARTS for part in rel.parts):
                continue
            if path.name in EXCLUDE_NAMES or path.suffix in {".pyc", ".pyo"}:
                continue
            files.append(path)
    return sorted(files, key=lambda p: p.relative_to(proj).as_posix())


def snapshots_root(proj: Path) -> Path:
    return proj / SNAPSHOT_DIR


def resolve_snapshot(proj: Path, snapshot_id: str) -> Path:
    """严格校验快照 id，防止路径穿越。"""
    if not snapshot_id or not ID_RE.match(snapshot_id) or snapshot_id in {".", ".."}:
        raise ValueError(f"非法快照 id：{snapshot_id!r}")
    root = snapshots_root(proj).resolve()
    target = (root / snapshot_id).resolve()
    if target.parent != root:
        raise ValueError(f"快照不在项目目录内：{snapshot_id!r}")
    return target


# ---------------------------------------------------------------- 创建
def create_snapshot(proj: Path, label: str = "") -> dict:
    files = collect_files(proj)
    if not files:
        raise ValueError("没有可快照的事实源文件（project.yaml/bible/structure/episodes 均为空）")

    root = snapshots_root(proj)
    root.mkdir(parents=True, exist_ok=True)
    suffix = safe_label(label)
    base = stamp() + (f"-{suffix}" if suffix else "")
    snapshot_id = base
    counter = 2
    while (root / snapshot_id).exists():
        snapshot_id = f"{base}-{counter}"
        counter += 1

    target = root / snapshot_id
    target.mkdir(parents=True)
    archive = target / ARCHIVE
    entries: list[dict[str, Any]] = []
    try:
        with tarfile.open(archive, "w:gz") as tar:
            for path in files:
                rel = path.relative_to(proj).as_posix()
                digest, size = sha256_of(path)
                entries.append({"path": rel, "sha256": digest, "size": size})
                tar.add(path, arcname=rel)
    except OSError as exc:
        shutil.rmtree(target, ignore_errors=True)
        raise ValueError(f"写入快照失败：{exc}") from exc

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "id": snapshot_id,
        "slug": proj.name,
        "label": label,
        "created_at": utc_now(),
        "archive": ARCHIVE,
        "files": entries,
        "file_count": len(entries),
        "total_bytes": sum(item["size"] for item in entries),
        "archive_bytes": archive.stat().st_size,
    }
    (target / MANIFEST).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


# ---------------------------------------------------------------- 列表
def list_snapshots(proj: Path) -> list[dict]:
    root = snapshots_root(proj)
    if not root.is_dir():
        return []
    items: list[dict] = []
    for folder in root.iterdir():
        if not folder.is_dir() or folder.name.startswith("."):
            continue
        manifest_path = folder / MANIFEST
        if not manifest_path.is_file():
            continue
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if isinstance(data, dict) and data.get("id"):
            items.append(data)
    return sorted(items, key=lambda item: str(item.get("created_at", "")), reverse=True)


# ---------------------------------------------------------------- 回滚
def _validate_archive(archive: Path) -> list[str]:
    allowed = set(TOP_FILES) | set(TOP_DIRS)
    names: list[str] = []
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            name = Path(member.name)
            if name.is_absolute() or ".." in name.parts:
                raise ValueError(f"快照包含非法路径：{member.name}")
            if not name.parts or name.parts[0] not in allowed:
                raise ValueError(f"快照包含非事实源路径：{member.name}")
            if member.issym() or member.islnk():
                raise ValueError(f"快照包含链接，已拒绝：{member.name}")
            names.append(member.name)
    return names


def restore_snapshot(proj: Path, snapshot_id: str, *, confirmed: bool) -> dict:
    target = resolve_snapshot(proj, snapshot_id)
    archive = target / ARCHIVE
    manifest_path = target / MANIFEST
    if not archive.is_file() or not manifest_path.is_file():
        raise ValueError(f"快照不完整：{snapshot_id}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    if not confirmed:
        raise PermissionError(
            f"回滚会覆盖当前事实源；确认后加 --yes 重试（快照 {snapshot_id}，"
            f"{manifest.get('file_count', '?')} 个文件）"
        )

    _validate_archive(archive)

    # 回滚前先留档，失败也能找回当前状态。
    pre = create_snapshot(proj, label="pre-restore")

    root = snapshots_root(proj)
    temp = root / f".restore-{stamp()}"
    temp.mkdir(parents=True)
    try:
        with tarfile.open(archive, "r:gz") as tar:
            tar.extractall(temp, filter="data")

        # 只替换纳入快照的事实源，其余文件原样保留。
        for name in TOP_FILES:
            path = proj / name
            if path.is_file():
                path.unlink()
        for name in TOP_DIRS:
            path = proj / name
            if path.is_dir():
                shutil.rmtree(path)

        restored = 0
        for name in (*TOP_FILES, *TOP_DIRS):
            source = temp / name
            if not source.exists():
                continue
            destination = proj / name
            if source.is_dir():
                shutil.move(str(source), str(destination))
                restored += sum(1 for item in destination.rglob("*") if item.is_file())
            else:
                shutil.move(str(source), str(destination))
                restored += 1
        return {
            "restored_from": snapshot_id,
            "pre_restore_snapshot": pre["id"],
            "files_restored": restored,
        }
    finally:
        shutil.rmtree(temp, ignore_errors=True)


# ---------------------------------------------------------------- 输出
def render_list(items: list[dict]) -> str:
    if not items:
        return "暂无快照。"
    lines = [f"共 {len(items)} 个快照（新→旧）："]
    for item in items:
        label = f" · {item.get('label')}" if item.get("label") else ""
        size = int(item.get("archive_bytes") or 0) / 1024
        lines.append(
            f"- {item.get('id')}{label}  "
            f"{item.get('file_count', '?')} 个文件 / {size:.1f} KB / {item.get('created_at', '')}"
        )
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Story Lab 项目快照与回滚（派生备份，可随时删除）")
    parser.add_argument("slug", help="项目 slug")
    parser.add_argument("--create", action="store_true", help="创建快照（默认动作）")
    parser.add_argument("--label", default="", help="快照备注")
    parser.add_argument("--list", action="store_true", help="列出快照")
    parser.add_argument("--restore", default="", metavar="ID", help="回滚到指定快照")
    parser.add_argument("--yes", action="store_true", help="确认回滚覆盖当前事实源")
    parser.add_argument("--json", action="store_true", help="机器可读输出")
    args = parser.parse_args()

    proj = PROJECTS / args.slug
    if not proj.is_dir():
        print(f"[ERROR] 项目不存在：{proj}", file=sys.stderr)
        return 1

    try:
        if args.list:
            items = list_snapshots(proj)
            if args.json:
                print(json.dumps({"snapshots": items}, ensure_ascii=False, indent=2))
            else:
                print(render_list(items))
            return 0

        if args.restore:
            report = restore_snapshot(proj, args.restore, confirmed=args.yes)
            if args.json:
                print(json.dumps(report, ensure_ascii=False, indent=2))
            else:
                print(
                    f"已回滚到 {report['restored_from']}（{report['files_restored']} 个文件）；"
                    f"回滚前状态已留档：{report['pre_restore_snapshot']}"
                )
            return 0

        manifest = create_snapshot(proj, label=args.label)
        if args.json:
            print(json.dumps(manifest, ensure_ascii=False, indent=2))
        else:
            print(
                f"快照已创建：{manifest['id']}（{manifest['file_count']} 个文件 / "
                f"{manifest['archive_bytes'] / 1024:.1f} KB）"
            )
        return 0
    except PermissionError as exc:
        print(f"[CONFIRM] {exc}", file=sys.stderr)
        return 1
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

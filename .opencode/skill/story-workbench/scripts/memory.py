#!/usr/bin/env python3
"""Story Lab 记忆检索索引（FTS5/BM25）。

定位：派生缓存，不是事实源。索引文件放在 `projects/<slug>/.index/memory.db`，
随时可删除重建；检索结果只提供 `ref` 与片段，最终仍以原文件为准。

用法:
    python memory.py <slug>                      # 增量同步并输出统计
    python memory.py <slug> --rebuild            # 全量重建索引
    python memory.py <slug> --query "七号柜"      # 检索
    python memory.py <slug> --query "老魏" --episode 1 --kind character
    python memory.py <slug> --query "工牌" --limit 5 --json

退出码: 0 = 成功；1 = 用法/项目/数据库错误。
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import yaml

ROOT = Path(__file__).resolve().parents[4]
PROJECTS = ROOT / "projects"

DB_REL = Path(".index") / "memory.db"
SCHEMA_VERSION = 2

# 索引范围：只收事实源与可丢弃选题层；快照/导出/快照文档一律不收。
INCLUDE_PATTERNS = (
    "project.yaml",
    "decisions.jsonl",
    "bible/**/*.yaml",
    "bible/**/*.md",
    "structure/**/*.yaml",
    "episodes/**/*.yaml",
    "episodes/**/*.md",
    "ideation/**/*.yaml",
)
EXCLUDE_PARTS = {".index", ".snapshots", "exports", "__pycache__"}
EXCLUDE_NAMES = {"PROJECT.md", "STATUS.md", "CONTINUITY.md", "ANALYTICS.md", "MARKET.md", "ANALYSIS.md"}


# ---------------------------------------------------------------- 基础读写
def load_yaml(path: Path) -> Any:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except yaml.YAMLError:
        return None


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (FileNotFoundError, UnicodeDecodeError):
        return ""


def flatten(value: Any) -> list[str]:
    """把 YAML/JSON 结构压成可检索的文本行（保留字段名，便于定位）。"""
    lines: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if str(key).startswith("_"):
                continue
            if isinstance(item, (dict, list)):
                lines.append(f"{key}:")
                lines.extend(flatten(item))
            else:
                lines.append(f"{key}: {item}")
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, (dict, list)):
                lines.extend(flatten(item))
            elif str(item).strip():
                lines.append(str(item))
    elif value is not None and str(value).strip():
        lines.append(str(value))
    return lines


def as_list(value: Any) -> list:
    """把「单键包列表」或裸列表统一成列表。"""
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for item in value.values():
            if isinstance(item, list):
                return item
    return []


def episode_of(ref: str) -> int | None:
    m = re.search(r"episodes/e(\d+)/", ref)
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------- 文档切分
def _doc(kind: str, ref: str, title: str, lines: Iterable[str],
         episode: int | None = None, meta: dict | None = None) -> dict:
    text = "\n".join(line for line in lines if str(line).strip())
    return {
        "kind": kind,
        "ref": ref,
        "title": title,
        "text": text,
        "episode": episode,
        "meta": meta or {},
    }


def split_markdown_sections(text: str) -> list[tuple[str, str]]:
    """按 `## 标题` 切分 Markdown；无标题时整篇作为一节。"""
    sections: list[tuple[str, list[str]]] = []
    title = "正文"
    buf: list[str] = []
    for line in text.splitlines():
        if line.startswith("## "):
            if buf:
                sections.append((title, buf))
            title = line[3:].strip() or "正文"
            buf = [line]
        else:
            buf.append(line)
    if buf:
        sections.append((title, buf))
    return [(name, "\n".join(lines)) for name, lines in sections]


def docs_for_file(proj: Path, rel: str) -> list[dict]:
    """把一个事实源文件切成若干检索文档。"""
    path = proj / rel
    episode = episode_of(rel)
    name = path.name
    out: list[dict] = []

    if name == "project.yaml":
        data = load_yaml(path) or {}
        return [_doc("project", rel, str(data.get("title") or "项目"), flatten(data))]

    if name == "decisions.jsonl":
        for index, line in enumerate(read_text(path).splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            title = f"{item.get('stage', '?')}/{item.get('action', '?')}"
            out.append(_doc("decision", rel, title, flatten(item),
                            episode=episode, meta={"line": index}))
        return out

    if path.suffix == ".md":
        text = read_text(path)
        if rel.endswith("premise.md"):
            for title, body in split_markdown_sections(text):
                out.append(_doc("premise", rel, title, [body]))
            return out or [_doc("premise", rel, "立意", [text])]
        if rel.endswith("world.md"):
            return [_doc("world", rel, "世界规则", [text])]
        if rel.endswith("voice.md"):
            return [_doc("voice", rel, "文风与禁用词", [text])]
        if name == "script.md":
            for title, body in split_markdown_sections(text):
                out.append(_doc("script", rel, title, [body], episode=episode))
            return out or [_doc("script", rel, "剧本", [text], episode=episode)]
        return [_doc("text", rel, name, [text], episode=episode)]

    data = load_yaml(path)
    if data is None:
        return []

    if name == "beats.yaml" and isinstance(data, dict):
        scenes = data.get("scenes") or []
        for scene in scenes:
            if not isinstance(scene, dict):
                continue
            scene_id = str(scene.get("scene_id") or "?")
            scene_lines = flatten({k: v for k, v in scene.items() if k != "beats"})
            out.append(_doc(
                "beat_scene", rel, f"{scene_id} 场景",
                scene_lines, episode=episode, meta={"scene_id": scene_id},
            ))
            for beat in scene.get("beats") or []:
                if not isinstance(beat, dict):
                    continue
                beat_id = str(beat.get("beat_id") or "?")
                beat_lines = flatten({k: v for k, v in beat.items() if k != "shots"})
                for shot in beat.get("shots") or []:
                    if not isinstance(shot, dict):
                        continue
                    shot_id = str(shot.get("shot_id") or "?")
                    out.append(_doc(
                        "shot", rel, f"{shot_id} {shot.get('shot_size') or ''}".strip(),
                        [*beat_lines, *flatten(shot)], episode=episode,
                        meta={"scene_id": scene_id, "beat_id": beat_id, "shot_id": shot_id},
                    ))
        return out

    if name == "cards.yaml":
        for index, card in enumerate(as_list(data), 1):
            if not isinstance(card, dict):
                continue
            scene_id = str(card.get("scene_id") or f"card-{index}")
            out.append(_doc(
                "card", rel, f"{scene_id} {card.get('location') or ''}".strip(),
                flatten(card), episode=episode, meta={"scene_id": scene_id},
            ))
        return out

    if rel.startswith("bible/characters/"):
        if isinstance(data, dict):
            title = f"{data.get('id') or path.stem} {data.get('name') or ''}".strip()
            out.append(_doc("character", rel, title, flatten(data),
                            meta={"id": data.get("id") or path.stem}))
        return out

    if rel.startswith("bible/relations"):
        for index, item in enumerate(as_list(data), 1):
            if isinstance(item, dict):
                title = f"{item.get('from') or '?'} → {item.get('to') or '?'}"
                out.append(_doc("relation", rel, title, flatten(item), meta={"index": index}))
        return out

    if rel.startswith("bible/scenes"):
        for index, item in enumerate(as_list(data), 1):
            if isinstance(item, dict):
                title = str(item.get("id") or item.get("scene_ref") or f"scene-{index}")
                out.append(_doc("scene", rel, title, flatten(item), meta={"index": index}))
        return out

    if rel.startswith("bible/props"):
        for index, item in enumerate(as_list(data), 1):
            if isinstance(item, dict):
                title = str(item.get("name") or item.get("id") or f"prop-{index}")
                out.append(_doc("prop", rel, title, flatten(item), meta={"index": index}))
        return out

    if name == "movements.yaml" and isinstance(data, dict):
        for index, item in enumerate(data.get("movements") or [], 1):
            if isinstance(item, dict):
                title = str(item.get("name") or item.get("id") or f"movement-{index}")
                out.append(_doc("movement", rel, title, flatten(item), meta={"index": index}))
        for item in data.get("pinned_episodes") or []:
            if isinstance(item, dict):
                title = f"钉死集 {item.get('episode')}"
                out.append(_doc("hook", rel, title, flatten(item),
                                episode=int(item.get("episode") or 0) or None))
        return out

    if name in {"hooks.yaml", "threads.yaml"}:
        kind = "hook" if name == "hooks.yaml" else "thread"
        for index, item in enumerate(as_list(data), 1):
            if not isinstance(item, dict):
                continue
            title = str(item.get("id") or item.get("title") or f"{kind}-{index}")
            ep = item.get("episode") or item.get("plant_episode") or episode
            try:
                ep = int(ep) if ep is not None else None
            except (TypeError, ValueError):
                ep = episode
            out.append(_doc(kind, rel, title, flatten(item), episode=ep))
        return out

    if name == "state.yaml":
        return [_doc("state", rel, f"第 {episode or '?'} 集状态", flatten(data), episode=episode)]

    if name == "review.yaml":
        title = f"第 {episode or '?'} 集评审"
        return [_doc("review", rel, title, flatten(data), episode=episode)]

    if rel.startswith("ideation/"):
        if "research" in name:
            findings = data.get("findings") if isinstance(data, dict) else None
            for index, item in enumerate(findings or [], 1):
                if not isinstance(item, dict):
                    continue
                title = str(item.get("claim") or f"finding-{index}")[:40]
                out.append(_doc("research", rel, title, flatten(item),
                                meta={"source": item.get("source", "")}))
            if not out and isinstance(data, dict):
                out.append(_doc("research", rel, name, flatten(data)))
            return out
        ideas = data.get("ideas") if isinstance(data, dict) else None
        for index, item in enumerate(ideas or [], 1):
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or item.get("id") or f"idea-{index}")
            out.append(_doc("idea", rel, title, flatten(item)))
        return out

    # 兜底：整文件一条
    return [_doc("doc", rel, name, flatten(data), episode=episode)]


def scan_files(proj: Path) -> dict[str, tuple[float, int]]:
    """返回 {相对路径: (mtime, size)}，只收索引范围内的文件。"""
    found: dict[str, tuple[float, int]] = {}
    for pattern in INCLUDE_PATTERNS:
        for path in proj.glob(pattern):
            if not path.is_file():
                continue
            rel = path.relative_to(proj).as_posix()
            if any(part in EXCLUDE_PARTS for part in Path(rel).parts):
                continue
            if path.name in EXCLUDE_NAMES:
                continue
            try:
                stat = path.stat()
            except OSError:
                continue
            found[rel] = (stat.st_mtime, stat.st_size)
    return found


# ---------------------------------------------------------------- 数据库
def db_path(proj: Path) -> Path:
    return proj / DB_REL


def connect(proj: Path) -> sqlite3.Connection:
    path = db_path(proj)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)"
    )
    version = conn.execute(
        "SELECT value FROM meta WHERE key='schema_version'"
    ).fetchone()
    if version and int(version[0]) != SCHEMA_VERSION:
        # 索引是派生缓存：版本升级直接清空，不做迁移。
        conn.execute("DROP TABLE IF EXISTS docs_fts")
        conn.execute("DROP TABLE IF EXISTS docs")
        conn.execute("DROP TABLE IF EXISTS files")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS files (path TEXT PRIMARY KEY, mtime REAL, size INTEGER)"
    )
    # 普通表承载元数据与原文，FTS 作为外部内容索引（便于 LIKE 回退与精确过滤）。
    conn.execute(
        "CREATE TABLE IF NOT EXISTS docs ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT,"
        " doc_key TEXT UNIQUE,"
        " kind TEXT NOT NULL,"
        " episode INTEGER,"
        " ref TEXT NOT NULL,"
        " title TEXT NOT NULL DEFAULT '',"
        " text TEXT NOT NULL DEFAULT '',"
        " meta TEXT NOT NULL DEFAULT '{}')"
    )
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5("
            "title, text, content='docs', content_rowid='id', tokenize='trigram')"
        )
    except sqlite3.OperationalError:
        # 极老 SQLite 无 trigram：退化为 unicode61，仍可工作但中文子串召回较差。
        conn.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5("
            "title, text, content='docs', content_rowid='id', tokenize='unicode61')"
        )
    conn.execute(
        "INSERT OR REPLACE INTO meta(key, value) VALUES ('schema_version', ?)",
        (str(SCHEMA_VERSION),),
    )
    conn.commit()
    return conn


def _insert_docs(conn: sqlite3.Connection, docs: list[dict]) -> int:
    for index, item in enumerate(docs):
        doc_key = f"{item['kind']}:{item['ref']}:{index}"
        conn.execute(
            "INSERT OR REPLACE INTO docs(doc_key, kind, episode, ref, title, text, meta)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                doc_key,
                item["kind"],
                item["episode"],
                item["ref"],
                item["title"],
                item["text"],
                json.dumps(item["meta"], ensure_ascii=False),
            ),
        )
    return len(docs)


def sync(proj: Path, rebuild: bool = False) -> dict:
    """增量同步索引；rebuild=True 时清空重建。"""
    conn = connect(proj)
    try:
        if rebuild:
            conn.execute("DELETE FROM docs")
            conn.execute("DELETE FROM files")
            known: dict[str, tuple[float, int]] = {}
        else:
            known = {
                row[0]: (row[1], row[2])
                for row in conn.execute("SELECT path, mtime, size FROM files")
            }

        current = scan_files(proj)
        removed = [path for path in known if path not in current]
        for rel in removed:
            conn.execute("DELETE FROM docs WHERE ref = ?", (rel,))
            conn.execute("DELETE FROM files WHERE path = ?", (rel,))

        indexed = 0
        changed = 0
        for rel, (mtime, size) in current.items():
            if known.get(rel) == (mtime, size):
                continue
            changed += 1
            docs = docs_for_file(proj, rel)
            conn.execute("DELETE FROM docs WHERE ref = ?", (rel,))
            indexed += _insert_docs(conn, docs)
            conn.execute(
                "INSERT OR REPLACE INTO files(path, mtime, size) VALUES (?, ?, ?)",
                (rel, mtime, size),
            )

        # 外部内容 FTS：批量变更后统一重建，保证与 docs 表一致。
        conn.execute("INSERT INTO docs_fts(docs_fts) VALUES('rebuild')")
        conn.commit()
        total_docs = conn.execute("SELECT count(*) FROM docs").fetchone()[0]
        total_files = conn.execute("SELECT count(*) FROM files").fetchone()[0]
        return {
            "db": str(db_path(proj)),
            "files": total_files,
            "docs": total_docs,
            "changed_files": changed,
            "indexed_docs": indexed,
            "removed_files": len(removed),
            "rebuilt": rebuild,
            "synced_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
    finally:
        conn.close()


# ---------------------------------------------------------------- 检索
def _fts_query(text: str) -> str:
    """把用户输入转成安全的 FTS5 查询：按空白拆分并加引号（AND 语义）。"""
    terms = [term.replace('"', " ") for term in text.split()]
    terms = [term.strip() for term in terms if term.strip()]
    return " ".join(f'"{term}"' for term in terms) or '""'


def search(proj: Path, query: str, *, kind: str = "", episode: int | None = None,
           limit: int = 8) -> list[dict]:
    conn = connect(proj)
    try:
        known_any = conn.execute("SELECT count(*) FROM files").fetchone()[0]
    finally:
        conn.close()
    if not known_any:
        sync(proj)

    conn = connect(proj)
    try:
        where: list[str] = []
        params: list[Any] = []
        if kind:
            where.append("d.kind = ?")
            params.append(kind)
        if episode is not None:
            where.append("d.episode = ?")
            params.append(episode)
        clause = (" AND " + " AND ".join(where)) if where else ""

        text = query.strip()
        if len(text) >= 3:
            sql = (
                "SELECT d.id, d.kind, d.episode, d.ref, d.title,"
                " snippet(docs_fts, 1, '[', ']', '…', 24) AS snip,"
                " bm25(docs_fts) AS rank"
                " FROM docs_fts JOIN docs d ON d.id = docs_fts.rowid"
                " WHERE docs_fts MATCH ?" + clause +
                " ORDER BY rank ASC LIMIT ?"
            )
            params = [_fts_query(text), *params, limit]
            rows = conn.execute(sql, params).fetchall()
        else:
            sql = (
                "SELECT id, kind, episode, ref, title, text, 0.0 AS rank"
                " FROM docs WHERE text LIKE ?" + clause.replace("d.", "") +
                " ORDER BY length(text) ASC LIMIT ?"
            )
            params = [f"%{text}%", *params, limit]
            rows = []
            for row in conn.execute(sql, params):
                text_body = row[5] or ""
                pos = text_body.find(text)
                start = max(0, pos - 40)
                snippet = ("…" if start else "") + text_body[start:start + 120] + "…"
                rows.append((row[0], row[1], row[2], row[3], row[4], snippet, row[6]))

        results = []
        for row in rows:
            results.append({
                "id": row[0],
                "kind": row[1],
                "episode": int(row[2]) if row[2] is not None else None,
                "ref": row[3],
                "title": row[4],
                "snippet": (row[5] or "").replace("\n", " ").strip(),
                "score": round(-float(row[6] or 0.0), 4),
            })
        return results
    finally:
        conn.close()


def stats(proj: Path) -> dict:
    conn = connect(proj)
    try:
        rows = conn.execute(
            "SELECT kind, count(*) FROM docs GROUP BY kind ORDER BY kind"
        ).fetchall()
        return {
            "db": str(db_path(proj)),
            "kinds": {kind: count for kind, count in rows},
            "docs": sum(count for _, count in rows),
            "files": conn.execute("SELECT count(*) FROM files").fetchone()[0],
        }
    finally:
        conn.close()


# ---------------------------------------------------------------- 输出
def render_sync(info: dict) -> str:
    action = "重建" if info["rebuilt"] else "增量同步"
    return (
        f"索引{action}完成：{info['files']} 个文件 / {info['docs']} 条文档"
        f"（变更 {info['changed_files']}，删除 {info['removed_files']}）\n"
        f"数据库：{info['db']}"
    )


def render_results(query: str, rows: list[dict]) -> str:
    if not rows:
        return f"未命中：{query}"
    lines = [f"查询「{query}」命中 {len(rows)} 条："]
    for index, row in enumerate(rows, 1):
        episode = f" e{row['episode']:02d}" if row["episode"] else ""
        lines.append(f"{index}. [{row['kind']}]{episode} {row['ref']} · {row['title']}")
        if row["snippet"]:
            lines.append(f"   {row['snippet']}")
    return "\n".join(lines)


# ---------------------------------------------------------------- 入口
def main() -> int:
    parser = argparse.ArgumentParser(
        description="Story Lab 记忆检索索引（派生缓存，可随时删除重建）")
    parser.add_argument("slug", help="项目 slug")
    parser.add_argument("--query", "-q", default="", help="检索词")
    parser.add_argument("--kind", default="", help="限定文档类型，如 character/shot/card")
    parser.add_argument("--episode", type=int, default=None, help="限定集数")
    parser.add_argument("--limit", type=int, default=8, help="返回条数，默认 8")
    parser.add_argument("--rebuild", action="store_true", help="全量重建索引")
    parser.add_argument("--stats", action="store_true", help="只输出索引统计")
    parser.add_argument("--json", action="store_true", help="机器可读输出")
    args = parser.parse_args()

    proj = PROJECTS / args.slug
    if not proj.is_dir():
        print(f"[ERROR] 项目不存在：{proj}", file=sys.stderr)
        return 1

    try:
        if args.query:
            sync(proj, rebuild=args.rebuild)
            rows = search(proj, args.query, kind=args.kind,
                          episode=args.episode, limit=max(1, args.limit))
            if args.json:
                print(json.dumps({"query": args.query, "results": rows},
                                 ensure_ascii=False, indent=2))
            else:
                print(render_results(args.query, rows))
            return 0

        info = sync(proj, rebuild=args.rebuild)
        if args.stats or args.json:
            payload = {**info, "kinds": stats(proj)["kinds"]}
            if args.json:
                print(json.dumps(payload, ensure_ascii=False, indent=2))
            else:
                kinds = payload["kinds"]
                detail = "、".join(f"{k}={v}" for k, v in kinds.items()) or "无"
                print(render_sync(info))
                print(f"类型分布：{detail}")
        else:
            print(render_sync(info))
        return 0
    except sqlite3.Error as exc:
        print(f"[ERROR] 索引数据库错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""场景树与道具关联：构建期建议与安全写入（C30）。

构建剧本/场景卡时自动生成三类结构关系：
1. 场景树（bible/scenes.yaml 的 parent：整体/局部包含关系）——只校验 + 挂载建议，不代写 parent；
2. 道具登记（bible/props.yaml：道具唯一事实源）——未登记道具给出登记建议，--write 安全写入；
3. 人物-道具关联（props_owned ↔ owner_char）——双向不一致提醒。

规则见 references/continuity-rules.md C30、docs/scene-relations-best-practices.md 第 7 章。
所有建议只是候选；归属与父子关系由人确认。

用法：
  python relations_tree.py <slug>            # 只读建议
  python relations_tree.py <slug> --write    # 安全写入（props 登记 + 唯一命中 scene_ref）
  python relations_tree.py <slug> --json     # 机器可读建议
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


def clean(text) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def norm(text) -> str:
    s = re.sub(r"[（(].*?[)）]", "", str(text or ""))
    return re.sub(r"[\s·,，、/→\-—:：]+", "", s)


def bigrams(text: str) -> set[str]:
    s = re.sub(r"[\s\W_]+", "", text or "")
    return {s[i:i + 2] for i in range(len(s) - 1) if s[i:i + 2] not in STOP_BIGRAMS}


def yaml_scalar(value) -> str:
    return json.dumps(str(value), ensure_ascii=False)


def load_scene_list(proj: Path) -> list[dict]:
    data = load_yaml(proj / "bible/scenes.yaml")
    if isinstance(data, dict):
        return [s for s in (data.get("scenes") or []) if isinstance(s, dict)]
    return []


def load_props(proj: Path) -> list[dict]:
    data = load_yaml(proj / "bible/props.yaml")
    if isinstance(data, dict):
        return [p for p in (data.get("props") or []) if isinstance(p, dict)]
    return []


def load_chars(proj: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    d = proj / "bible/characters"
    if d.is_dir():
        for f in sorted(d.glob("*.yaml")):
            data = load_yaml(f)
            if isinstance(data, dict) and data.get("id"):
                out[str(data["id"])] = data
    return out


def load_all_cards(proj: Path) -> dict[str, list]:
    """{ep_dir_name: cards}，全部集的场景卡。"""
    out: dict[str, list] = {}
    ep_root = proj / "episodes"
    if not ep_root.is_dir():
        return out
    for d in sorted(ep_root.iterdir()):
        cards = load_yaml(d / "cards.yaml")
        if isinstance(cards, list) and cards:
            out[d.name] = [c for c in cards if isinstance(c, dict)]
    return out


def check_tree(scene_list: list[dict]) -> list[str]:
    """树结构硬校验：parent 存在、无环、别名跨节点不重复。"""
    errors: list[str] = []
    ids = {str(s.get("id") or "").strip() for s in scene_list if str(s.get("id") or "").strip()}
    parents: dict[str, str] = {}
    for s in scene_list:
        sid = str(s.get("id") or "").strip()
        pa = str(s.get("parent") or "").strip()
        if pa and sid:
            if pa not in ids:
                errors.append(f"场景「{sid}」parent「{pa}」不存在")
            else:
                parents[sid] = pa
    for start in parents:
        seen = {start}
        cur = start
        while cur in parents:
            cur = parents[cur]
            if cur in seen:
                errors.append(f"场景 parent 成环：{' -> '.join(sorted(seen | {cur}))}")
                break
            seen.add(cur)
    owner_of_alias: dict[str, str] = {}
    for s in scene_list:
        sid = str(s.get("id") or "").strip()
        for nm in [str(s.get("name") or "")] + [str(a) for a in (s.get("aliases") or [])]:
            nm = nm.strip()
            if not nm:
                continue
            if nm in owner_of_alias and owner_of_alias[nm] != sid:
                errors.append(f"别名「{nm}」同时挂在 {owner_of_alias[nm]} 与 {sid}（跨节点重复）")
            owner_of_alias[nm] = sid
    return errors


def node_alias_index(scene_list: list[dict]) -> dict[str, str]:
    """归一化别名 → 节点 id（精确匹配用）。"""
    idx: dict[str, str] = {}
    for s in scene_list:
        sid = str(s.get("id") or "").strip()
        for nm in [str(s.get("name") or "")] + [str(a) for a in (s.get("aliases") or [])]:
            n = norm(nm)
            if n and n not in idx:
                idx[n] = sid
    return idx


def match_node(location: str, scene_list: list[dict],
               alias_idx: dict[str, str]) -> tuple[str | None, list[str]]:
    """location → (唯一命中节点, 候选列表)。精确归一命中优先，其次 2-gram 唯一重叠。"""
    n = norm(location)
    if n and n in alias_idx:
        return alias_idx[n], []
    cands: list[str] = []
    for s in scene_list:
        sid = str(s.get("id") or "").strip()
        pool = " ".join([str(s.get("name") or "")] + [str(a) for a in (s.get("aliases") or [])])
        if bigrams(location) & bigrams(pool):
            cands.append(sid)
    if len(cands) == 1:
        return cands[0], []
    return None, cands


def candidate_parents(scene_list: list[dict], exclude: str) -> list[str]:
    """新场景的候选父节点：全部现有节点 id（由人挑）。"""
    return [str(s.get("id") or "").strip() for s in scene_list
            if str(s.get("id") or "").strip() and str(s.get("id") or "").strip() != exclude]


def ancestors(sid: str, parents: dict[str, str]) -> set[str]:
    out: set[str] = set()
    cur = sid
    while cur in parents:
        cur = parents[cur]
        out.add(cur)
    return out


def build_report(proj: Path) -> dict:
    scene_list = load_scene_list(proj)
    props = load_props(proj)
    chars = load_chars(proj)
    cards_by_ep = load_all_cards(proj)

    tree_errors = check_tree(scene_list)
    alias_idx = node_alias_index(scene_list)
    ids = {str(s.get("id") or "").strip() for s in scene_list if str(s.get("id") or "").strip()}
    parents = {str(s.get("id") or "").strip(): str(s.get("parent") or "").strip()
               for s in scene_list if str(s.get("parent") or "").strip()}
    prop_by_id = {str(p.get("id") or "").strip(): p for p in props
                  if str(p.get("id") or "").strip()}
    owner_char_by_prop = {pid: clean(p.get("owner_char")) for pid, p in prop_by_id.items()}

    # ---- 场景挂载 ----
    mounts: list[dict] = []
    for ep, cards in cards_by_ep.items():
        for c in cards:
            sid = str(c.get("scene_id") or "?")
            sr = clean(c.get("scene_ref"))
            loc = clean(c.get("location"))
            hit, cands = match_node(loc, scene_list, alias_idx) if loc else (None, [])
            if sr and sr not in ids:
                mounts.append({"episode": ep, "scene_id": sid, "issue": "scene_ref 未命中树节点",
                               "scene_ref": sr, "hit": hit, "candidates": cands})
            elif not sr and hit and hit != sr:
                mounts.append({"episode": ep, "scene_id": sid, "issue": "缺 scene_ref（唯一命中）",
                               "location": loc, "hit": hit, "candidates": []})
            elif not sr and not hit:
                mounts.append({"episode": ep, "scene_id": sid, "issue": "缺 scene_ref（无唯一命中，需建树节点）",
                               "location": loc, "hit": None,
                               "candidates": candidate_parents(scene_list, "")})

    # ---- 道具登记 ----
    prop_suggests: list[dict] = []
    for ep, cards in cards_by_ep.items():
        for c in cards:
            sid = str(c.get("scene_id") or "?")
            sr = clean(c.get("scene_ref"))
            for p in c.get("props") or []:
                if not isinstance(p, dict):
                    continue
                pid = clean(p.get("id"))
                if not pid:
                    continue
                if pid in prop_by_id:
                    reg_os = clean(prop_by_id[pid].get("owner_scene"))
                    if reg_os and sr and reg_os != sr and reg_os not in ancestors(sr, parents):
                        prop_suggests.append({"episode": ep, "scene_id": sid, "prop_id": pid,
                                              "issue": f"owner_scene「{reg_os}」不在本场景「{sr}」或其子树",
                                              "suggest_owner_scene": sr})
                    continue
                holder = clean(p.get("holder"))
                suggest_char = holder if holder in chars else ""
                prop_suggests.append({"episode": ep, "scene_id": sid, "prop_id": pid,
                                      "name": clean(p.get("name")) or pid,
                                      "issue": "未登记 bible/props.yaml",
                                      "suggest_owner_scene": sr,
                                      "suggest_owner_char": suggest_char,
                                      "note": "look（外观锚点）需人工补写"})

    # ---- 人物-道具双向 ----
    owned_by_char: dict[str, list[str]] = {}
    for cid, ch in chars.items():
        owned_by_char[cid] = [clean(x) for x in (ch.get("props_owned") or []) if clean(x)]
    char_prop_issues: list[str] = []
    for cid, ch in chars.items():
        for pid in owned_by_char[cid]:
            if pid not in prop_by_id:
                char_prop_issues.append(f"人物「{cid}」props_owned「{pid}」未登记")
            elif owner_char_by_prop.get(pid, "") != cid:
                char_prop_issues.append(
                    f"人物「{cid}」props_owned「{pid}」与 owner_char「{owner_char_by_prop.get(pid, '') or '空'}」不一致")
    for pid, oc in owner_char_by_prop.items():
        if oc and pid not in owned_by_char.get(oc, []):
            char_prop_issues.append(f"道具「{pid}」owner_char「{oc}」未回写人物卡 props_owned")
    for cid, ch in chars.items():
        sig = clean(ch.get("signature"))
        for pid, names in ((pid, [clean(p.get("name"))] + [clean(a) for a in (p.get("aliases") or [])])
                           for pid, p in prop_by_id.items()):
            hit = next((nm for nm in names if nm and nm in sig), None)
            if hit and owner_char_by_prop.get(pid, "") not in ("", cid):
                char_prop_issues.append(
                    f"WARN 人物「{cid}」signature 提到「{hit}」，但 owner_char 是「{owner_char_by_prop[pid]}」")

    return {"tree_errors": tree_errors, "mounts": mounts,
            "prop_suggests": prop_suggests, "char_prop_issues": char_prop_issues}


def write_props(proj: Path, suggests: list[dict]) -> int:
    """安全写入 props.yaml：只补未登记道具，不覆盖任何已有内容。返回新增条数。"""
    existing = load_props(proj)
    known_ids = {clean(p.get("id")) for p in existing}
    add: list[dict] = []
    chars = load_chars(proj)
    for s in suggests:
        pid = s.get("prop_id")
        if pid and pid not in known_ids and not s.get("issue", "").startswith("owner_scene"):
            if pid in known_ids:
                continue
            known_ids.add(pid)
            # owner_char 仅在人物卡 props_owned 已含该道具时回写（避免制造 C30-char-prop 不一致）；
            # 否则留空由人确认（候选已在建议输出中打印）
            cand_char = s.get("suggest_owner_char") or ""
            safe_char = cand_char if pid in (chars.get(cand_char, {}).get("props_owned") or []) else ""
            add.append({
                "id": pid,
                "name": s.get("name") or pid,
                "aliases": [s.get("name")] if s.get("name") and s.get("name") != pid else [],
                "owner_char": safe_char,
                "owner_scene": s.get("suggest_owner_scene") or "",
                "look": "",
            })
    if not add:
        return 0
    path = proj / "bible/props.yaml"
    lines = ["# 道具登记表（道具唯一事实源；规则见 references/continuity-rules.md C30）",
             "# look（外观锚点）为空表示待人工补写；owner_scene/owner_char 由人确认。", "", "props:"]
    # 重写整文件：已有条目原样保留（逐字段回写），新条目追加在后
    def _entry(d: dict) -> list[str]:
        out = ["  - id: " + yaml_scalar(d.get("id") or "")]
        for k in ("name", "owner_char", "owner_scene", "look"):
            out.append(f"    {k}: {yaml_scalar(d.get(k) or '')}")
        aliases = [str(a) for a in (d.get("aliases") or []) if str(a).strip()]
        if aliases:
            out.append("    aliases: [" + ", ".join(yaml_scalar(a) for a in aliases) + "]")
        return out

    for p in existing:
        lines.extend(_entry(p))
    for p in add:
        lines.extend(_entry(p))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(add)


def write_scene_refs(proj: Path, mounts: list[dict]) -> int:
    """安全写入：cards.yaml 缺 scene_ref 且有唯一命中 → 补写。返回补写条数。"""
    fixed = 0
    for m in mounts:
        if not m.get("hit") or m.get("scene_ref"):
            continue
        ep, sid = m["episode"], m["scene_id"]
        path = proj / "episodes" / ep / "cards.yaml"
        text = path.read_text(encoding="utf-8")
        pat = re.compile(rf"(?m)^([ \t]*-[ \t]+scene_id:[ \t]*{re.escape(sid)}\n(?:[ \t]+[^\n]*\n)*?)([ \t]+scene_ref:)")
        if re.search(rf"(?m)^[ \t]*-[ \t]+scene_id:[ \t]*{re.escape(sid)}\n", text) \
                and not re.search(
                    rf"(?m)^[ \t]*-[ \t]+scene_id:[ \t]*{re.escape(sid)}\n(?:[ \t]+[^\n]*\n)*?[ \t]+scene_ref:",
                    text):
            m2 = re.search(rf"(?m)^([ \t]*-[ \t]+scene_id:[ \t]*{re.escape(sid)}\n)", text)
            if m2:
                indent = re.match(r"([ \t]*)-", m2.group(1)).group(1) + "  "
                insert = m2.end()
                text = text[:insert] + f"{indent}scene_ref: {m['hit']}\n" + text[insert:]
                path.write_text(text, encoding="utf-8")
                fixed += 1
    return fixed


def main() -> int:
    ap = argparse.ArgumentParser(description="场景树与道具关联建议（C30）")
    ap.add_argument("slug")
    ap.add_argument("--write", action="store_true",
                    help="安全写入：props.yaml 补登记 + cards.yaml 补唯一命中 scene_ref")
    ap.add_argument("--json", action="store_true", help="输出机器可读建议")
    args = ap.parse_args()

    proj = PROJECTS / args.slug
    if not proj.exists():
        print(f"项目不存在: {proj}", file=sys.stderr)
        return 1

    report = build_report(proj)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"场景树与道具关联建议（{args.slug}）")
        if report["tree_errors"]:
            print("\n== 树结构错误（必须修复）")
            for e in report["tree_errors"]:
                print(f"  ✗ {e}")
        else:
            print("\n== 树结构：OK（parent 引用存在、无环、别名无跨节点重复）")
        print("\n== 场景挂载")
        if not report["mounts"]:
            print("  全部 scene_ref 命中树节点")
        for m in report["mounts"]:
            cands = ", ".join(m.get("candidates") or []) or "无"
            print(f"  [{m['episode']}/{m['scene_id']}] {m['issue']}"
                  f"{'，命中 ' + m['hit'] if m.get('hit') else ''}；候选父节点：{cands}")
        print("\n== 道具登记")
        if not report["prop_suggests"]:
            print("  卡片道具全部已登记且归属一致")
        for s in report["prop_suggests"]:
            print(f"  [{s['episode']}/{s['scene_id']}] {s['prop_id']}：{s['issue']}"
                  + (f"；建议 owner_scene={s.get('suggest_owner_scene')}" if s.get("suggest_owner_scene") else "")
                  + (f"；建议 owner_char={s.get('suggest_owner_char')}" if s.get("suggest_owner_char") else "")
                  + ("；look 待人工补写" if s.get("note") else ""))
        print("\n== 人物-道具关联")
        if not report["char_prop_issues"]:
            print("  props_owned 与 owner_char 双向一致")
        for e in report["char_prop_issues"]:
            print(f"  {e}")
        print("\n注意：parent / owner_scene / owner_char / look 只是候选，写盘前请人工确认。")

    if not args.write:
        return 0

    n_props = write_props(proj, report["prop_suggests"])
    n_refs = write_scene_refs(proj, report["mounts"])
    print(f"\n--write 完成：props.yaml 新增 {n_props} 条；cards.yaml 补 scene_ref {n_refs} 处。")
    print("look 外观锚点为空时请人工补写；parent 父子关系请人工维护（脚本不代写）。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

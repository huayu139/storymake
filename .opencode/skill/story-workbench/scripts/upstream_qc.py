#!/usr/bin/env python3
"""上游交付 QC（U-* / DLG-* / FRAME-* / OTS-* / CHAR-* / AXIS-* / PROP-* / AUD-* / SUB-* / PKG-*）。

纯数据校验：只读 beats/cards/人物卡/project 与可选交付包，不写任何文件。
规则编号与 `docs/qc-upstream-mapping.md` 一一对应；词表/枚举全部来自
`config/upstream-qc.json`，本模块不硬编码任何具体剧情。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

SKILL_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = SKILL_DIR / "config" / "upstream-qc.json"
CJK_RE = re.compile(r"[\u4e00-\u9fff]")


def load_config() -> dict:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def _norm(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value).strip()


def _cjk_len(text: str) -> int:
    return len(CJK_RE.findall(text or ""))


def _load_yaml(path: Path):
    if not path.exists():
        return None
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — 解析错误由 validate.py 的 YAML-PARSE 负责
        return None


def _load_json(path: Path):
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _shots(scene: dict) -> list[dict]:
    out: list[dict] = []
    for beat in scene.get("beats") or []:
        if not isinstance(beat, dict):
            continue
        for shot in beat.get("shots") or []:
            if isinstance(shot, dict):
                out.append(shot)
    return out


def _dialogue(shot: dict) -> list[dict]:
    return [d for d in (shot.get("dialogue") or [])
            if isinstance(d, dict) and _norm(d.get("text"))]


def _audio(shot: dict) -> dict:
    for key in ("audio", "sound"):
        value = shot.get(key)
        if isinstance(value, dict):
            return value
    return {}


def _prop_deltas(shot: dict) -> list[dict]:
    value = shot.get("prop_delta")
    if isinstance(value, dict):
        return [value]
    if isinstance(value, list):
        return [p for p in value if isinstance(p, dict)]
    return []


def _pd_bounds(pd: dict) -> tuple[str, str]:
    start = pd.get("start", pd.get("from"))
    end = pd.get("end", pd.get("to"))
    return _norm(start), _norm(end)


def _char_index(chars: dict[str, dict], extras: list[dict] | None = None) -> dict[str, str]:
    index: dict[str, str] = {}
    for cid, card in (chars or {}).items():
        if not isinstance(card, dict):
            continue
        index[cid] = cid
        for key in ("name", "aliases"):
            value = card.get(key)
            if isinstance(value, list):
                for item in value:
                    if _norm(item):
                        index[_norm(item)] = cid
            elif _norm(value):
                index[_norm(value)] = cid
    for extra in extras or []:
        if isinstance(extra, dict):
            name = _norm(extra.get("name"))
            if name:
                index.setdefault(name, name)
    return index


class _QC:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.issues: list[dict] = []

    def flag(self, rule: str, msg: str, loc: str = "", level: str = "BLOCKER") -> None:
        self.issues.append({"rule": rule, "msg": msg, "loc": loc, "level": level})

    # ---------------------------------------------------------------- 基础判定
    def is_cu(self, shot: dict) -> bool:
        return _norm(shot.get("shot_size")) in set(self.cfg["shot_size_cu"])

    def is_ots(self, shot: dict) -> bool:
        return _norm(shot.get("angle")) in set(self.cfg["ots_angles"])

    # ---------------------------------------------------------------- 主流程
    def run(self, proj: Path, ep: int, chars: dict[str, dict],
            extras: list[dict] | None = None) -> tuple[list[dict], dict]:
        f_beats = proj / f"episodes/e{ep:02d}/beats.yaml"
        f_cards = proj / f"episodes/e{ep:02d}/cards.yaml"
        data = _load_yaml(f_beats)
        cards_raw = _load_yaml(f_cards)
        if not isinstance(data, dict):
            return [], {}
        scenes = [s for s in (data.get("scenes") or []) if isinstance(s, dict)]
        cards = [c for c in (cards_raw or []) if isinstance(c, dict)]
        cards_by_id = {_norm(c.get("scene_id")): c for c in cards}
        chars = chars or {}
        idx = _char_index(chars, extras)
        loc = str(f_beats)

        self.check_structure(data, scenes, loc)
        self.check_knowledge(scenes, loc)
        self.check_visual_info(cards, scenes, loc)
        self.check_beats_and_shots(data, scenes, cards_by_id, idx, chars, loc)
        self.check_dialogue_and_frames(scenes, cards_by_id, idx, chars, loc)
        self.check_props(scenes, loc)
        self.check_audio_language(data, proj, ep, scenes, loc)
        self.check_subtitles(data, proj, ep, scenes, loc)
        self.check_package(data, proj, ep, loc)

        stats = self.stats()
        # 交付包自检报告与实际重算对账
        claimed = _load_json(proj / f"exports/e{ep:02d}/delivery/selfcheck.json")
        if isinstance(claimed, dict):
            for key, actual in stats.items():
                try:
                    value = int(claimed.get(key))
                except (TypeError, ValueError):
                    continue
                if value != actual:
                    self.flag("SELFCHECK-ZERO",
                              f"selfcheck.json 的 {key}={value} ≠ 实际 {actual}", loc)
        if any(stats.values()):
            detail = " ".join(f"{k}={v}" for k, v in stats.items())
            self.flag("SELFCHECK-ZERO",
                      f"上游自检未清零：{detail}（交付前必须全部为 0）", loc)
        return self.issues, stats

    # ---------------------------------------------------------------- A 结构
    def check_structure(self, data: dict, scenes: list[dict], loc: str) -> None:
        turns = 0
        for scene in scenes:
            for beat in scene.get("beats") or []:
                if not isinstance(beat, dict):
                    continue
                if beat.get("beat_type") == "turn" or beat.get("conflict_move") == "turn":
                    turns += 1
        if turns != 1:
            self.flag("U1-ONE-TURN",
                      f"全集转折节拍数={turns}，必须恰好 1 个（一个欲望+一个障碍+一次反转）", loc)

        turn_shots = [_norm(s.get("turning_shot_id")) for s in scenes
                      if _norm(s.get("turning_shot_id"))]
        shot_ids = {_norm(sh.get("shot_id")) for sc in scenes for sh in _shots(sc)}
        if len(turn_shots) != 1:
            self.flag("U1-ONE-TURN",
                      f"场景 turning_shot_id 数量={len(turn_shots)}，必须恰好 1 个", loc)
        elif turn_shots[0] not in shot_ids:
            self.flag("U1-ONE-TURN",
                      f"turning_shot_id「{turn_shots[0]}」未命中任何镜头", loc)

        # 每拍必须有可见状态变化
        verbs = self.cfg["state_change_verbs"]
        for scene in scenes:
            for beat in scene.get("beats") or []:
                if not isinstance(beat, dict):
                    continue
                changed = False
                for shot in _shots({"beats": [beat]}):
                    for pd in _prop_deltas(shot):
                        start, end = _pd_bounds(pd)
                        if start and end and start != end:
                            changed = True
                action = _norm(beat.get("action"))
                if not changed and not any(v in action for v in verbs):
                    self.flag("U2-BEAT-DELTA",
                              f"{beat.get('beat_id')} 无可见状态变化（prop_delta.start==end 且动作无状态动词）",
                              loc)

        # 解释性节拍
        explain_total = 0
        for scene in scenes:
            prev_explain = False
            for beat in scene.get("beats") or []:
                if not isinstance(beat, dict):
                    continue
                purpose = _norm(beat.get("purpose"))
                if purpose not in self.cfg["purpose_enum"]:
                    self.flag("U6-EXPLAIN",
                              f"{beat.get('beat_id')} 缺合法 purpose（{'/'.join(self.cfg['purpose_enum'])}）",
                              loc)
                    prev_explain = False
                    continue
                is_explain = purpose == self.cfg["explain_purpose"]
                if is_explain and prev_explain:
                    self.flag("U6-EXPLAIN",
                              f"{beat.get('beat_id')} 与上一拍连续解释性内容（每集最多 1 拍）", loc)
                explain_total += int(is_explain)
                prev_explain = is_explain
        if explain_total > 1:
            self.flag("U6-EXPLAIN", f"全集解释性节拍 {explain_total} 拍，超过 1 拍上限", loc)

        # 前 3 秒视觉钩子
        flat = [sh for sc in scenes for sh in _shots(sc)]
        if flat:
            first = flat[0]
            if _dialogue(first):
                self.flag("U5-HOOK", "第 1 个镜头出现台词，前 3 秒必须用画面钩子", loc)
            if int(first.get("duration_sec") or 0) > 4:
                self.flag("U5-HOOK",
                          f"第 1 个镜头 {first.get('duration_sec')}s 超过 4s，前 3 秒钩子失效", loc)
            if not _norm(first.get("action")):
                self.flag("U5-HOOK", "第 1 个镜头缺可见动作", loc)

    # ---------------------------------------------------------------- 29 信息差
    def check_knowledge(self, scenes: list[dict], loc: str) -> None:
        """规则 29：信息差必须登记，且悬念不能空转。

        - 有 reveal 镜头的场景必须有 `knowledge`（观众已知 / 各角色已知）；
        - `knowledge.audience` 不能为空；
        - 进入"观众领先"状态后，连续揭示拍必须有 `knowledge_delta` 推进。
        """
        max_stall = int(self.cfg.get("knowledge_max_stall_beats") or 1)
        suspense_purposes = set(self.cfg.get("knowledge_suspense_purposes") or ["reveal"])
        for scene in scenes:
            sid = _norm(scene.get("scene_id")) or "?"
            has_reveal = any(
                _norm(shot.get("dramatic_function")) in suspense_purposes
                for shot in _shots(scene)
            )
            knowledge = scene.get("knowledge")
            if not isinstance(knowledge, dict):
                if has_reveal:
                    self.flag("K29-MISSING",
                              f"场景 {sid} 有揭示镜头但缺 knowledge（观众/角色各知道什么）", loc)
                continue
            audience = knowledge.get("audience")
            audience_known = {_norm(item) for item in (audience or []) if _norm(item)} \
                if isinstance(audience, list) else set()
            if not audience_known:
                self.flag("K29-AUDIENCE", f"场景 {sid} 的 knowledge.audience 为空（观众必须先知道点什么）", loc)
            chars = knowledge.get("characters")
            char_known: set[str] = set()
            if chars is not None and not isinstance(chars, dict):
                self.flag("K29-CHARS", f"场景 {sid} 的 knowledge.characters 必须是「角色id -> 列表」", loc)
            elif isinstance(chars, dict):
                for items in chars.values():
                    for item in items or []:
                        if _norm(item):
                            char_known.add(_norm(item))

            suspense = audience_known - char_known
            stale = 0
            for beat in scene.get("beats") or []:
                if not isinstance(beat, dict):
                    continue
                delta = beat.get("knowledge_delta") or {}
                adds = []
                if isinstance(delta, dict):
                    adds = [_norm(x) for x in (delta.get("audience") or []) if _norm(x)]
                if adds:
                    audience_known |= set(adds)
                    stale = 0
                    continue
                purpose = _norm(beat.get("purpose"))
                if suspense and purpose in suspense_purposes:
                    stale += 1
                    if stale > max_stall:
                        self.flag("K29-STALL",
                                  f"场景 {sid} 的 {beat.get('beat_id')} 连续 {stale} 拍揭示但无新增信息", loc)
                        stale = 0
                else:
                    stale = 0

    # ---------------------------------------------------------------- 3 信息视觉化
    def check_visual_info(self, cards: list[dict], scenes: list[dict], loc: str) -> None:
        shot_ids = {_norm(sh.get("shot_id")) for sc in scenes for sh in _shots(sc)}
        for card in cards:
            info = card.get("information_delta")
            if not isinstance(info, dict):
                continue
            keys = [k for k, v in info.items()
                    if k not in ("hidden", "visualized_in") and _norm(v)]
            if not keys:
                continue
            visual = info.get("visualized_in")
            if not isinstance(visual, list) or not visual:
                self.flag("U3-VISUAL-INFO",
                          f"场景 {card.get('scene_id')} 的关键信息缺 visualized_in（关键信息必须有对应画面）",
                          loc)
                continue
            for sid in visual:
                if _norm(sid) not in shot_ids:
                    self.flag("U3-VISUAL-INFO",
                              f"场景 {card.get('scene_id')} 的 visualized_in「{sid}」未命中镜头", loc)

    # ---------------------------------------------------------------- B 节拍/镜头
    def check_beats_and_shots(self, data: dict, scenes: list[dict],
                              cards_by_id: dict[str, dict], idx: dict[str, str],
                              chars: dict[str, dict], loc: str) -> None:
        cfg = self.cfg
        flat: list[dict] = [sh for sc in scenes for sh in _shots(sc)]

        # 揭示 → 主角反应
        for i, shot in enumerate(flat):
            if shot.get("dramatic_function") != "reveal":
                continue
            scene = self.scene_of(scenes, shot)
            card = cards_by_id.get(_norm(scene.get("scene_id")), {}) if scene else {}
            protagonist = _norm(card.get("pov") or (scene or {}).get("pov"))
            if not protagonist or protagonist == "camera":
                protagonist = _norm(shot.get("focus_char"))
            if i + 1 >= len(flat):
                self.flag("U4-REVEAL-REACTION",
                          f"{shot.get('shot_id')} 揭示后没有反应镜头", loc)
                continue
            nxt = flat[i + 1]
            nxt_focus = _norm(nxt.get("focus_char"))
            if protagonist and nxt_focus and idx.get(nxt_focus, nxt_focus) != idx.get(protagonist, protagonist):
                self.flag("U4-REVEAL-REACTION",
                          f"{shot.get('shot_id')} 揭示后下一镜焦点是「{nxt_focus}」不是主角「{protagonist}」",
                          loc)
            if not self.is_cu(nxt):
                self.flag("U4-REVEAL-REACTION",
                          f"{shot.get('shot_id')} 揭示后下一镜景别「{nxt.get('shot_size')}」不是 CU/ECU",
                          loc)

        # 对话回合与镜头
        for scene in scenes:
            beats = [b for b in (scene.get("beats") or []) if isinstance(b, dict)]
            for beat in beats:
                shots = _shots({"beats": [beat]})
                dlg_positions = [(i, sh) for i, sh in enumerate(shots) if _dialogue(sh)]
                for (i, _sh), (j, _sh2) in zip(dlg_positions, dlg_positions[1:]):
                    if j == i + 1:
                        self.flag("DLG-SPLIT",
                                  f"{beat.get('beat_id')} 连续两个台词镜头跨镜（同一回合必须在一个镜头内）",
                                  loc)
                for _i, shot in dlg_positions:
                    speakers = {self.speaker_id(d.get("speaker"), idx)
                                for d in _dialogue(shot)}
                    if len(speakers) > 1 and not self.is_ots(shot):
                        self.flag("DLG-SPLIT",
                                  f"{shot.get('shot_id')} 非 OTS 镜头出现多说话人（仅 OTS 同框允许 A→B）",
                                  loc)

        # 台词时长/字数/景别/画外
        for scene in scenes:
            card = cards_by_id.get(_norm(scene.get("scene_id")), {})
            cast = {self.speaker_id(x, idx) for x in (card.get("cast") or [])}
            for beat in scene.get("beats") or []:
                if not isinstance(beat, dict):
                    continue
                for shot in _shots({"beats": [beat]}):
                    dialogue = _dialogue(shot)
                    dur = int(shot.get("duration_sec") or 0)
                    sid = _norm(shot.get("shot_id"))
                    if dialogue:
                        if not (cfg["dialogue_duration_min"] <= dur <= cfg["dialogue_duration_max"]):
                            self.flag("DLG-DUR",
                                      f"{sid} 台词镜 {dur}s 不在 6–8s 区间", loc)
                        if not self.is_cu(shot) and not self.is_ots(shot):
                            self.flag("DLG-SIZE",
                                      f"{sid} 台词镜景别「{shot.get('shot_size')}」不是 CU/ECU/OTS",
                                      loc)
                        text = "".join(_norm(d.get("text")) for d in dialogue)
                        chars_n = _cjk_len(text)
                        sentences = len(re.findall(r"[。！？!?]+", text)) or 1
                        if chars_n > cfg["dialogue_chars_max"]:
                            self.flag("DLG-LEN",
                                      f"{sid} 台词 {chars_n} 字超过 {cfg['dialogue_chars_max']} 字上限",
                                      loc)
                        if sentences > cfg["dialogue_sentences_max"]:
                            self.flag("DLG-LEN",
                                      f"{sid} 台词 {sentences} 句超过 {cfg['dialogue_sentences_max']} 句上限",
                                      loc)
                    if dur == 4 and dialogue:
                        self.flag("DLG-4S", f"{sid} 为 4s 镜头却带台词", loc)

                    focus = self.speaker_id(shot.get("focus_char"), idx)
                    for d in dialogue:
                        if d.get("offscreen") is True:
                            continue
                        spk = self.speaker_id(d.get("speaker"), idx)
                        if not spk:
                            self.flag("DLG-OFFSCREEN",
                                      f"{sid} 说话人「{d.get('speaker')}」无法匹配人物卡", loc)
                        elif spk not in cast and spk != focus:
                            self.flag("DLG-OFFSCREEN",
                                      f"{sid} 说话人「{d.get('speaker')}」不在画面内且未标 offscreen",
                                      loc)

    # ---------------------------------------------------------------- C 构图
    def check_dialogue_and_frames(self, scenes: list[dict], cards_by_id: dict[str, dict],
                                  idx: dict[str, str], chars: dict[str, dict],
                                  loc: str) -> None:
        cfg = self.cfg
        appearing: set[str] = set()
        for scene in scenes:
            card = cards_by_id.get(_norm(scene.get("scene_id")), {})
            for item in card.get("cast") or []:
                appearing.add(self.speaker_id(item, idx))
            dlg_shots = []
            for beat in scene.get("beats") or []:
                if not isinstance(beat, dict):
                    continue
                for shot in _shots({"beats": [beat]}):
                    focus = self.speaker_id(shot.get("focus_char"), idx)
                    if focus:
                        appearing.add(focus)
                    for d in _dialogue(shot):
                        spk = self.speaker_id(d.get("speaker"), idx)
                        if spk:
                            appearing.add(spk)
                    if not _dialogue(shot):
                        continue
                    dlg_shots.append(shot)
                    sid = _norm(shot.get("shot_id"))

                    # 16 人脸占比
                    ratio = shot.get("face_ratio")
                    try:
                        ratio_val = float(ratio)
                    except (TypeError, ValueError):
                        ratio_val = None
                    if ratio_val is None:
                        self.flag("FRAME-FACE-RATIO", f"{sid} 对话镜缺 face_ratio", loc)
                    elif not (cfg["face_ratio_min"] <= ratio_val <= cfg["face_ratio_max"]):
                        self.flag("FRAME-FACE-RATIO",
                                  f"{sid} face_ratio={ratio_val} 不在 0.4–0.6 区间", loc)

                    # 20 视线/轴线
                    if not _norm(shot.get("eyeline") or scene.get("eyeline")):
                        self.flag("AXIS-EYELINE", f"{sid} 缺 eyeline", loc)
                    if not _norm(shot.get("axis_side")):
                        self.flag("AXIS-EYELINE", f"{sid} 缺 axis_side（left/right）", loc)

                    # 12 OTS 四要素
                    if self.is_ots(shot):
                        ots = shot.get("ots")
                        missing = []
                        if not isinstance(ots, dict):
                            missing = ["foreground", "background", "speaker", "listener"]
                        else:
                            for key in ("foreground", "background", "speaker", "listener"):
                                if not _norm(ots.get(key)):
                                    missing.append(key)
                        if missing:
                            self.flag("OTS-BLOCK",
                                      f"{sid} OTS 镜头缺 {','.join(missing)}", loc)
                        elif _norm(ots.get("foreground")) == _norm(ots.get("background")):
                            self.flag("OTS-BLOCK", f"{sid} OTS 前景与后景相同", loc)
                        if not _norm(shot.get("blocking")):
                            self.flag("OTS-BLOCK", f"{sid} OTS 镜头缺 blocking", loc)
                        if not _norm(scene.get("screen_direction")):
                            self.flag("OTS-BLOCK", f"{sid} 所在场景缺 screen_direction", loc)

                    # 15 blocking 与景别同尺度
                    if self.is_cu(shot):
                        blocking = _norm(shot.get("blocking"))
                        if not blocking:
                            self.flag("FRAME-BLOCK", f"{sid} CU/ECU 缺 blocking", loc)
                        else:
                            hit = next((w for w in cfg["full_body_words"] if w in blocking), "")
                            if hit:
                                self.flag("FRAME-BLOCK",
                                          f"{sid} CU/ECU blocking 含全身/空间词「{hit}」", loc)
                        # 14 脸部锚点
                        refs = shot.get("references")
                        roles = set()
                        if isinstance(refs, list):
                            roles = {_norm(r.get("role")) for r in refs if isinstance(r, dict)}
                        focus = self.speaker_id(shot.get("focus_char"), idx)
                        portrait = _norm((chars.get(focus) or {}).get("portrait_ref"))
                        if not (roles & {"portrait", "face_crop"}) and not portrait:
                            self.flag("FRAME-FACE-REF",
                                      f"{sid} CU/ECU 缺 portrait/face_crop 参考", loc)

            # 17 同场对话共享锚点
            anchors = {_norm(sh.get("anchor") or scene.get("anchor")) for sh in dlg_shots}
            if dlg_shots:
                if "" in anchors:
                    self.flag("FRAME-ANCHOR",
                              f"场景 {scene.get('scene_id')} 对话镜缺 anchor", loc)
                if len(anchors - {""}) > 1:
                    self.flag("FRAME-ANCHOR",
                              f"场景 {scene.get('scene_id')} 对话镜 anchor 不一致：{sorted(anchors)}",
                              loc)

            # 20 相邻对话镜轴线
            for prev_sh, cur_sh in zip(dlg_shots, dlg_shots[1:]):
                prev = _norm(prev_sh.get("axis_side"))
                cur = _norm(cur_sh.get("axis_side"))
                if prev and cur and prev == cur and not _norm(cur_sh.get("reorient_reason")):
                    self.flag("AXIS-EYELINE",
                              f"{prev_sh.get('shot_id')} 与下一对话镜同侧（越轴需 reorient_reason）",
                              loc)

            # 18 场景母图/光源
            lock = scene.get("scene_lock")
            if not isinstance(lock, dict):
                self.flag("SCENE-LOCK", f"场景 {scene.get('scene_id')} 缺 scene_lock", loc)
            else:
                for key in ("master_ref", "camera_axis", "light_direction"):
                    if not _norm(lock.get(key)):
                        self.flag("SCENE-LOCK",
                                  f"场景 {scene.get('scene_id')} scene_lock.{key} 为空", loc)
            lighting = _norm(scene.get("lighting") or card.get("lighting"))
            if not lighting:
                self.flag("SCENE-LOCK", f"场景 {scene.get('scene_id')} 缺 lighting", loc)
            elif _norm(card.get("lighting")) and _norm(scene.get("lighting")) and \
                    _norm(scene.get("lighting")) != _norm(card.get("lighting")):
                self.flag("SCENE-LOCK",
                          f"场景 {scene.get('scene_id')} lighting 与场景卡不一致", loc)

        # 19 角色三锁定
        for cid in sorted(appearing):
            card = chars.get(cid)
            if not isinstance(card, dict):
                continue
            immutable = _norm(card.get("immutable_description") or card.get("appearance"))
            costume = _norm(card.get("costume_id"))
            voice = _norm(card.get("voice_id"))
            missing = [name for name, value in
                       (("immutable_description", immutable), ("costume_id", costume),
                        ("voice_id", voice)) if not value]
            if missing:
                self.flag("CHAR-TRIPLE",
                          f"角色「{cid}」缺 {'/'.join(missing)}（三锁定不完整）", loc)

    # ---------------------------------------------------------------- D 道具
    def check_props(self, scenes: list[dict], loc: str) -> None:
        for scene in scenes:
            start = scene.get("start_state") or {}
            end = scene.get("end_state") or {}
            if not isinstance(start, dict) or not isinstance(end, dict):
                continue
            key_props = {_norm(pid) for pid in set(start) | set(end)
                         if _norm(start.get(pid)) != _norm(end.get(pid))}
            if not key_props:
                continue
            for shot in _shots(scene):
                prop_ids = {_norm(p) for p in (shot.get("prop_ids") or [])}
                deltas = {_norm(pd.get("prop_id")): pd for pd in _prop_deltas(shot)}
                for pid in prop_ids & key_props:
                    pd = deltas.get(pid)
                    if not pd:
                        self.flag("PROP-PER-SHOT",
                                  f"{shot.get('shot_id')} 出现关键道具「{pid}」但未登记 prop_delta",
                                  loc)
                        continue
                    start_v, end_v = _pd_bounds(pd)
                    if not start_v or not end_v:
                        self.flag("PROP-PER-SHOT",
                                  f"{shot.get('shot_id')} 道具「{pid}」缺 start/end", loc)

    # ---------------------------------------------------------------- E 音频/语言
    def check_audio_language(self, data: dict, proj: Path, ep: int,
                             scenes: list[dict], loc: str) -> None:
        project_cfg = _load_yaml(proj / "project.yaml") or {}
        policy = data.get("model_policy") or project_cfg.get("model_policy") or {}
        if not isinstance(policy, dict):
            policy = {}
        if policy.get("native_audio") is not True:
            self.flag("AUD-NATIVE",
                      "缺 model_policy.native_audio=true（所有声音必须由视频模型原生生成）", loc)
        try:
            vo_count = int(policy.get("vo_count") or 0)
        except (TypeError, ValueError):
            vo_count = -1
        if vo_count != 0:
            self.flag("AUD-NATIVE", f"model_policy.vo_count={vo_count}，必须为 0", loc)

        exts = {e.lower() for e in self.cfg["audio_exts"]}
        for base in (proj / f"episodes/e{ep:02d}", proj / f"exports/e{ep:02d}"):
            if not base.exists():
                continue
            for path in base.rglob("*"):
                if path.is_file() and path.suffix.lower() in exts:
                    self.flag("AUD-NATIVE", f"包内出现独立音频文件 {path.name}", str(path))

        english = re.compile(self.cfg["english_sentence_re"])
        for scene in scenes:
            for shot in _shots(scene):
                audio = _audio(shot)
                if not _norm(audio.get("sfx")) or not _norm(audio.get("ambience")):
                    self.flag("AUD-SFX",
                              f"{shot.get('shot_id')} 缺 SFX 或 ambience", loc)
                for d in _dialogue(shot):
                    lang = _norm(d.get("language")) or "zh-CN"
                    if lang != "zh-CN":
                        self.flag("LANG-ZH",
                                  f"{shot.get('shot_id')} 台词 language={lang}，必须 zh-CN", loc)
                    text = _norm(d.get("text"))
                    if english.search(text):
                        self.flag("LANG-ZH",
                                  f"{shot.get('shot_id')} 台词含英文整句「{text[:20]}」", loc)
                    if text and _cjk_len(text) == 0:
                        self.flag("LANG-ZH",
                                  f"{shot.get('shot_id')} 台词无简体中文「{text[:20]}」", loc)

    # ---------------------------------------------------------------- 25 字幕
    def check_subtitles(self, data: dict, proj: Path, ep: int, scenes: list[dict],
                        loc: str) -> None:
        expected = 0
        dlg_ids = set()
        for scene in scenes:
            for shot in _shots(scene):
                dialogue = _dialogue(shot)
                if not dialogue:
                    continue
                dlg_ids.add(_norm(shot.get("shot_id")))
                groups = []
                for d in dialogue:
                    spk = _norm(d.get("speaker"))
                    if not groups or groups[-1] != spk:
                        groups.append(spk)
                expected += len(groups)

        subs = data.get("subtitles")
        if isinstance(subs, list):
            if len(subs) != expected:
                self.flag("SUB-PER-SHOT",
                          f"字幕条数 {len(subs)} ≠ 按镜头拆分的应有条数 {expected}", loc)
            for cue in subs:
                if not isinstance(cue, dict):
                    continue
                if _norm(cue.get("shot_id")) not in dlg_ids:
                    self.flag("SUB-PER-SHOT",
                              f"字幕 cue 的 shot_id「{cue.get('shot_id')}」不是台词镜头", loc)
                if not _norm(cue.get("speaker")):
                    self.flag("SUB-PER-SHOT", "字幕 cue 缺 speaker", loc)

        srt = proj / f"exports/e{ep:02d}/delivery/subtitles.srt"
        if srt.exists():
            cues = len(re.findall(r"-->", srt.read_text(encoding="utf-8")))
            if cues != expected:
                self.flag("SUB-PER-SHOT",
                          f"subtitles.srt cue 数 {cues} ≠ 按镜头拆分的应有条数 {expected}", loc)

    # ---------------------------------------------------------------- F 交付包
    def check_package(self, data: dict, proj: Path, ep: int, loc: str) -> None:
        delivery = proj / f"exports/e{ep:02d}/delivery"
        if not delivery.exists():
            self.flag("PKG-MISSING",
                      "未提供交付包（本期条件校验：exports/eNN/delivery/ 不存在，仅提示）",
                      loc, level="WARN")
            return
        for name in self.cfg["delivery_required_files"]:
            if not (delivery / name).exists():
                self.flag("PKG-FIELDS", f"交付包缺 {name}", str(delivery))
        manifest = _load_json(delivery / "manifest.json")
        if not isinstance(manifest, dict):
            self.flag("PKG-VERSION", "交付包缺 manifest.json", str(delivery))
        else:
            for key in ("version", "changelog", "generated_from"):
                if not _norm(manifest.get(key)):
                    self.flag("PKG-VERSION", f"manifest.json 缺 {key}", str(delivery))
        policy = _load_json(delivery / "model_policy.json")
        if isinstance(policy, dict):
            if policy.get("native_audio") is not True:
                self.flag("AUD-NATIVE", "交付包 model_policy.native_audio 不为 true", str(delivery))
            try:
                if int(policy.get("vo_count") or 0) != 0:
                    self.flag("AUD-NATIVE", "交付包 model_policy.vo_count 不为 0", str(delivery))
            except (TypeError, ValueError):
                self.flag("AUD-NATIVE", "交付包 model_policy.vo_count 非整数", str(delivery))

    # ---------------------------------------------------------------- 工具
    def stats(self) -> dict:
        def count(rule: str) -> int:
            return sum(1 for i in self.issues if i["rule"] == rule)

        return {
            "dialogue_cross_shot": count("DLG-SPLIT"),
            "four_sec_dialogue": count("DLG-4S"),
            "reveal_without_reaction": count("U4-REVEAL-REACTION"),
            "dialogue_over_chars": count("DLG-LEN"),
            "missing_audio": count("AUD-SFX"),
            "knowledge_stall": count("K29-STALL"),
        }

    @staticmethod
    def speaker_id(value, idx: dict[str, str]) -> str:
        name = _norm(value)
        return idx.get(name, name)

    @staticmethod
    def scene_of(scenes: list[dict], shot: dict) -> dict | None:
        for scene in scenes:
            for item in _shots(scene):
                if item is shot:
                    return scene
        return None


def run(proj: Path, ep: int, chars: dict[str, dict],
        extras: list[dict] | None = None, cfg: dict | None = None) -> tuple[list[dict], dict]:
    """返回 (issues, stats)。issues 每项含 rule/msg/loc/level。"""
    qc = _QC(cfg or load_config())
    return qc.run(proj, ep, chars, extras)

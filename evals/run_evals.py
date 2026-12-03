#!/usr/bin/env python3
"""Story Lab 回归用例：修改 skill 后必跑，全绿才算改完。

原理：在 projects/__eval_trap__/ 下程序化构造"带陷阱的故事产物"，
运行 validate.py，断言每类违规都被检出；再构造一个干净项目断言 0 blocker。

用法: run_evals.py
退出码: 0 = 全绿；1 = 有回归。
"""
import copy
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".opencode/skill/story-workbench"
VALIDATE = SKILL / "scripts/validate.py"
STATUS = SKILL / "scripts/status.py"
CONTINUITY = SKILL / "scripts/continuity.py"
OVERVIEW = SKILL / "scripts/overview.py"
BEATS_INIT = SKILL / "scripts/beats_init.py"
WEBVIEW = SKILL / "scripts/webview.py"
MEMORY = SKILL / "scripts/memory.py"
SNAPSHOT = SKILL / "scripts/snapshot.py"
ANALYTICS = SKILL / "scripts/analytics.py"
MARKET = SKILL / "scripts/market.py"
ANALYZE = SKILL / "scripts/analyze.py"
PY = sys.executable
SLUG = "__eval_trap__"
PROJ = ROOT / "projects" / SLUG

sys.path.insert(0, str(SKILL / "scripts"))
import webview as wv
from validate import estimate_seconds

results: list[tuple[str, bool, str]] = []


def run_validate(*extra: str) -> tuple[int, str]:
    r = subprocess.run([PY, str(VALIDATE), SLUG, *extra],
                       capture_output=True, text=True, cwd=str(ROOT))
    return r.returncode, r.stdout + r.stderr


def run_status(*extra: str) -> tuple[int, str]:
    r = subprocess.run([PY, str(STATUS), SLUG, *extra],
                       capture_output=True, text=True, cwd=str(ROOT))
    return r.returncode, r.stdout + r.stderr


def run_script(script: Path, *extra: str) -> tuple[int, str]:
    return run_tool(script, *extra, slug=SLUG)


def run_tool(script: Path, *extra: str, slug: str = SLUG) -> tuple[int, str]:
    r = subprocess.run([PY, str(script), slug, *extra],
                       capture_output=True, text=True, cwd=str(ROOT))
    return r.returncode, r.stdout + r.stderr


def run_continuity(*extra: str) -> tuple[int, str]:
    r = subprocess.run([PY, str(CONTINUITY), SLUG, *extra],
                       capture_output=True, text=True, cwd=str(ROOT))
    return r.returncode, r.stdout + r.stderr


def run_overview(*extra: str) -> tuple[int, str]:
    r = subprocess.run([PY, str(OVERVIEW), SLUG, *extra],
                       capture_output=True, text=True, cwd=str(ROOT))
    return r.returncode, r.stdout + r.stderr


def write(path: Path, content) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, (dict, list)):
        path.write_text(yaml.safe_dump(content, allow_unicode=True), encoding="utf-8")
    else:
        path.write_text(content, encoding="utf-8")


def expect(rule: str, out: str, should_fire: bool = True, case: str = "") -> None:
    fired = any(
        f"[BLOCKER] {rule} " in ln or f"[BLOCKER] {rule}-" in ln or
        f"[WARN] {rule} " in ln or f"[WARN] {rule}-" in ln
        for ln in out.splitlines())
    ok = fired == should_fire
    results.append((f"{case}:{rule}", ok,
                    "" if ok else f"应{'触发' if should_fire else '不触发'}"
                    f"但{'触发了' if fired else '未触发'}"))


def base_project(n_episodes: int = 2) -> None:
    """构造一个结构完整、仅缺剧本细节的基础项目。"""
    if PROJ.exists():
        shutil.rmtree(PROJ)
    write(PROJ / "project.yaml", {
        "slug": SLUG, "genre": "都市逆袭", "platform": "竖屏短剧",
        "episodes": n_episodes, "seconds_per_episode": 90,
        "audience": "25-35", "taboos": [],
        "model_policy": {"native_audio": True, "vo_count": 0, "language": "zh-CN"},
    })
    write(PROJ / "bible/premise.md", """# 前提 Premise

## Logline
妹妹在姐姐的行车记录仪里发现姐夫的秘密，她决定用 7 天时间拿到存储卡。

## 设定引擎
行车记录仪每天自动覆盖，主角必须在覆盖前拿到卡——可持续 30 个转折。

## 五要素
主角：林晚（妹妹）  欲望：真相  阻碍：顾彦辰抢先  反转：姐夫不是凶手  引擎：7 天覆盖倒计时
""")
    for i, (cid, nm) in enumerate([("lin-wan", "林晚"), ("gu-yanchen", "顾彦辰"), ("zhao-li", "赵莉")]):
        write(PROJ / f"bible/characters/{cid}.yaml", {
            "id": cid, "name": nm,
            "role": ["protagonist", "antagonist", "supporting"][i],
            "want": "拿到存储卡", "fear": "真相毁掉家人", "secret": "隐瞒了通话记录",
            "lie": "我只是想查清楚", "wound": "姐姐车祸当晚没接电话",
            "arc": "从逃避到直面",
            "persona": "信证据不信人，被噎住时反而更安静，逼到墙角才掀桌",
            "appearance": "28 岁偏瘦，眼下发青，指节有旧握笔茧，左眉尾一道小疤",
            "immutable_description": "28 岁偏瘦，眼下发青，指节有旧握笔茧，左眉尾一道小疤",
            "costume_id": f"{cid}-costume-01",
            "voice_id": f"voice-{cid}-01",
            "portrait_ref": f"{cid}#portrait",
            "wardrobe": "男友风旧夹克袖口磨白，深色工装裤，背一个磨出毛边的电脑包",
            "signature": "说谎前先摸耳垂，说真话时直视对方不眨眼，无意识敲两下桌面",
            "voice_samples": ["我不要解释，我要证据。", "你早就知道了，对吧？",
                              "这卡里有什么，你比我清楚。", "别跟我谈感情，谈证据。",
                              "七天，我等得起。"],
            "voice_rules": ["短句", "不感叹"],
            "never_say": ["你听我解释", "我只是个外人"],
            "visible_from": 1, "version": 1,
        })
    write(PROJ / "bible/scenes.yaml", {
        "scenes": [
            {
                "id": "garage", "name": "地下车库",
                "aliases": ["地下车库", "地下库", "小区地下车库 B2 层"],
                "space": "冷白灯管一排，水泥柱与车位划线，电梯口指示灯",
                "lighting_anchor": "冷白灯管顶光偏硬",
                "palette_core": ["水泥灰", "冷白"],
                "ambience": "灯管嗡嗡、回声",
                "vertical": "竖屏：车位纵深，人物胸像",
            },
            {
                "id": "market-gate", "name": "菜市场大门口",
                "aliases": ["菜市场大门口", "市场入口"],
                "space": "卷帘门与公告栏，单宽通道，白炽灯次第亮",
                "lighting_anchor": "白炽灯顶光偏硬",
                "palette_core": ["水泥灰", "暖黄"],
                "ambience": "吆喝、卸货",
                "vertical": "竖屏：公告栏纵深",
            },
        ],
    })
    write(PROJ / "bible/relations.yaml", [
        {"from": "lin-wan", "to": "gu-yanchen", "type": "前恋人/对峙",
         "power_diff": "顾彦辰占优（信息）", "dependency": "林晚需要他的资源",
         "unsaid": "他三年前见过姐姐", "tension": "每次对话都试探", "flip_episode": 0},
        {"from": "lin-wan", "to": "zhao-li", "type": "闺蜜",
         "power_diff": "林晚占优（信任）", "dependency": "赵莉需要林晚的认可",
         "unsaid": "赵莉当晚在场", "tension": "关心里藏着试探", "flip_episode": 0},
        {"from": "gu-yanchen", "to": "zhao-li", "type": "旧识",
         "power_diff": "顾彦辰占优（秘密）", "dependency": "赵莉有求于他",
         "unsaid": "两人交换过信息", "tension": "客气下的合谋感", "flip_episode": 0},
    ])
    write(PROJ / "structure/movements.yaml", {
        "movements": [
            {"id": 1, "name": "铺垫", "episodes": [1], "goal": "建立常态与裂缝"},
            {"id": 2, "name": "升级", "episodes": [2], "goal": "主动出击"},
        ],
        "pinned_episodes": [
            {"episode": 1, "kind": "钩子"}, {"episode": 2, "kind": "大结局"},
            {"episode": 3, "kind": "中点"}, {"episode": 4, "kind": "一无所有"},
        ],
    })
    write(PROJ / "structure/hooks.yaml", [
        {"episode": 1, "movement": 1,
         "question_raised": "行车记录仪里为什么有姐夫？",
         "question_left_open": "谁把存储卡拿走了？",
         "cliffhanger_type": "揭露", "value_before": "信任", "value_after": "怀疑",
         "pinned": True},
        {"episode": 2, "movement": 2,
         "question_raised": "赵莉当晚到底在不在场？",
         "question_left_open": "录音笔会不会被发现？",
         "cliffhanger_type": "倒计时", "value_before": "怀疑", "value_after": "危险",
         "pinned": True},
    ])
    write(PROJ / "structure/threads.yaml", [
        {"id": "t-01", "type": "伏笔", "planted_at": 1, "planned_payoff": 2,
         "status": "planted", "description": "存储卡"},
    ])


def episode_shell(ep: int, cards: list, script: str, state: dict, review: dict, beats: dict | None = None) -> None:
    d = PROJ / f"episodes/e{ep:02d}"
    write(d / "cards.yaml", cards)
    write(d / "script.md", script)
    write(d / "state.yaml", state)
    write(d / "review.yaml", review)
    write(d / "beats.yaml", beats or good_beats(ep))


def good_beats(ep: int) -> dict:
    return {
        "episode": ep,
        "target_seconds": 90,
        "scenes": [
            {
                "scene_id": f"e{ep:02d}-sc01",
                "estimated_seconds": 90,
                "scene_ref": "garage",
                "screen_direction": "林晚走向自己的车，顾彦辰从电梯口迎上来",
                "eyeline": "林晚平视顾彦辰",
                "start_state": {"dashcam": "在车上"},
                "end_state": {"dashcam": "被拿走"},
                "beats": [
                    {
                        "beat_id": f"e{ep:02d}-sc01-b1",
                        "marker": "打破平衡",
                        "beat_type": "hook",
                        "duration_sec": 20,
                        "action": "林晚走向自己的车，车灯闪烁，顾彦辰已经站在电梯口。",
                        "shots": [
                            {
                                "shot_id": f"e{ep:02d}-sc01-b1-s1",
                                "duration_sec": 4,
                                "shot_size": "特写",
                                "camera_motion": "推",
                                "angle": "平视",
                                "focus_char": "lin-wan",
                                "action": "林晚一把按灭车钥匙红灯，车灯闪烁，顾彦辰站在电梯口。",
                                "transition": "硬切",
                                "dialogue": []
                            },
                            {
                                "shot_id": f"e{ep:02d}-sc01-b1-s2",
                                "duration_sec": 6,
                                "shot_size": "中景",
                                "camera_motion": "移",
                                "angle": "平视",
                                "focus_char": "lin-wan",
                                "action": "林晚走向自己的车，车灯闪烁，顾彦辰已经站在电梯口。",
                                "transition": "硬切",
                                "dialogue": [
                                    {"speaker": "林晚", "text": "你来得比我想的早。"}
                                ]
                            },
                            {
                                "shot_id": f"e{ep:02d}-sc01-b1-s3",
                                "duration_sec": 10,
                                "shot_size": "中景",
                                "camera_motion": "固定",
                                "angle": "过肩",
                                "focus_char": "gu-yanchen",
                                "action": "顾彦辰把玩车钥匙，钥匙扣碰在金属扣上叮当作响。",
                                "transition": "硬切",
                                "dialogue": [
                                    {"speaker": "顾彦辰", "text": "我怕有人比我更早。"}
                                ]
                            }
                        ]
                    },
                    {
                        "beat_id": f"e{ep:02d}-sc01-b2",
                        "marker": "冲突升级 ← 转折",
                        "beat_type": "conflict",
                        "duration_sec": 40,
                        "action": "林晚拉开车门检查行车记录仪，卡槽空空如也，顾彦辰缓步逼近。",
                        "shots": [
                            {
                                "shot_id": f"e{ep:02d}-sc01-b2-s1",
                                "duration_sec": 10,
                                "shot_size": "特写",
                                "camera_motion": "推",
                                "angle": "俯拍",
                                "focus_char": "lin-wan",
                                "action": "林晚拔下行车记录仪，塑料卡扣啪一声弹开。",
                                "transition": "硬切",
                                "prop_delta": {"prop_id": "dashcam", "to": "被拿走"},
                                "dialogue": [
                                    {"speaker": "林晚", "text": "卡呢？"}
                                ]
                            },
                            {
                                "shot_id": f"e{ep:02d}-sc01-b2-s2",
                                "duration_sec": 10,
                                "shot_size": "近景",
                                "camera_motion": "固定",
                                "angle": "仰拍",
                                "focus_char": "gu-yanchen",
                                "action": "顾彦辰站在车门旁冷笑，眼神扫过她手中的空机身。",
                                "transition": "硬切",
                                "dialogue": [
                                    {"speaker": "顾彦辰", "text": "什么卡？"}
                                ]
                            },
                            {
                                "shot_id": f"e{ep:02d}-sc01-b2-s3",
                                "duration_sec": 10,
                                "shot_size": "中景",
                                "camera_motion": "跟",
                                "angle": "平视",
                                "focus_char": "lin-wan",
                                "action": "林晚咬住下唇退半步，暗中将手伸进包里摸索录音笔。",
                                "transition": "硬切",
                                "dialogue": []
                            },
                            {
                                "shot_id": f"e{ep:02d}-sc01-b2-s4",
                                "duration_sec": 10,
                                "shot_size": "中近景",
                                "camera_motion": "移",
                                "angle": "过肩",
                                "focus_char": "gu-yanchen",
                                "action": "顾彦辰双手插兜靠在车旁，神情漫不经心。",
                                "transition": "硬切",
                                "dialogue": []
                            }
                        ]
                    },
                    {
                        "beat_id": f"e{ep:02d}-sc01-b3",
                        "marker": "选择与代价",
                        "beat_type": "payoff",
                        "duration_sec": 30,
                        "action": "林晚假装放弃拉上拉链，借扣安全带将录音笔留在副驾夹缝。",
                        "shots": [
                            {
                                "shot_id": f"e{ep:02d}-sc01-b3-s1",
                                "duration_sec": 10,
                                "shot_size": "中景",
                                "camera_motion": "跟",
                                "angle": "平视",
                                "focus_char": "lin-wan",
                                "action": "林晚拉上车门假装放弃，将红点微闪的录音笔推进缝隙。",
                                "transition": "硬切",
                                "dialogue": []
                            },
                            {
                                "shot_id": f"e{ep:02d}-sc01-b3-s2",
                                "duration_sec": 10,
                                "shot_size": "特写",
                                "camera_motion": "推",
                                "angle": "俯拍",
                                "focus_char": "lin-wan",
                                "action": "录音笔红灯在暗处规律微闪，车窗缓缓升起反光。",
                                "transition": "硬切",
                                "dialogue": []
                            },
                            {
                                "shot_id": f"e{ep:02d}-sc01-b3-s3",
                                "duration_sec": 10,
                                "shot_size": "近景",
                                "camera_motion": "拉",
                                "angle": "平视",
                                "focus_char": "gu-yanchen",
                                "action": "电梯门徐徐关上，顾彦辰口袋一侧隐隐露出微型芯片黑角。",
                                "transition": "硬切",
                                "dialogue": []
                            }
                        ]
                    }
                ]
            }
        ]
    }


def good_upstream_beats(ep: int) -> dict:
    """上游 28 条 QC 的正向最小样例：1 场 3 拍 5 镜 26s。"""
    sid = f"e{ep:02d}-sc01"
    return {
        "episode": ep,
        "target_seconds": 90,
        "model_policy": {"native_audio": True, "vo_count": 0, "language": "zh-CN"},
        "scenes": [
            {
                "scene_id": sid,
                "estimated_seconds": 26,
                "scene_ref": "garage",
                "anchor": "车门",
                "lighting": "冷白灯管顶光，柔",
                "scene_lock": {
                    "master_ref": "garage#master",
                    "camera_axis": "机位在车门侧前方",
                    "light_direction": "顶光偏左",
                },
                "screen_direction": "林晚在画面左侧，顾彦辰在画面右侧",
                "eyeline": "林晚平视车门内侧，顾彦辰俯视林晚",
                "turning_shot_id": f"{sid}-b2-s1",
                "start_state": {"dashcam": "在车上"},
                "end_state": {"dashcam": "被合上"},
                "knowledge": {
                    "audience": ["卡槽是空的"],
                    "characters": {"lin-wan": ["卡槽被打开"], "gu-yanchen": []},
                },
                "beats": [
                    {
                        "beat_id": f"{sid}-b1",
                        "marker": "打破平衡",
                        "beat_type": "hook",
                        "purpose": "action",
                        "duration_sec": 4,
                        "action": "车钥匙红灯被按灭，金属扣弹开。",
                        "shots": [
                            {
                                "shot_id": f"{sid}-b1-s1",
                                "duration_sec": 4,
                                "shot_size": "特写",
                                "camera_motion": "固定",
                                "angle": "俯拍",
                                "focus_char": "lin-wan",
                                "action": "车钥匙红灯被按灭，金属扣弹开。",
                                "transition": "硬切",
                                "dramatic_function": "hook",
                                "blocking": "钥匙与指节占满画面",
                                "references": [{"role": "portrait", "ref": "lin-wan#portrait"}],
                                "audio": {"sfx": "金属扣弹开", "ambience": "灯管电流声"},
                                "prop_ids": ["dashcam"],
                                "prop_delta": {"prop_id": "dashcam",
                                               "start": "在车上", "end": "被按下"},
                                "dialogue": [],
                            }
                        ],
                    },
                    {
                        "beat_id": f"{sid}-b2",
                        "marker": "冲突升级 ← 转折",
                        "beat_type": "turn",
                        "purpose": "reveal",
                        "duration_sec": 11,
                        "action": "卡槽弹开，里面是空的。",
                        "knowledge_delta": {"audience": ["卡槽是空的"]},
                        "shots": [
                            {
                                "shot_id": f"{sid}-b2-s1",
                                "duration_sec": 4,
                                "shot_size": "特写",
                                "camera_motion": "推",
                                "angle": "俯拍",
                                "focus_char": "lin-wan",
                                "action": "卡槽弹开，里面是空的。",
                                "transition": "硬切",
                                "dramatic_function": "reveal",
                                "blocking": "空卡槽与指尖占画面",
                                "references": [{"role": "portrait", "ref": "lin-wan#portrait"}],
                                "audio": {"sfx": "卡槽弹开", "ambience": "灯管电流声"},
                                "prop_ids": ["dashcam"],
                                "prop_delta": {"prop_id": "dashcam",
                                               "start": "被按下", "end": "卡槽空"},
                                "dialogue": [],
                            },
                            {
                                "shot_id": f"{sid}-b2-s2",
                                "duration_sec": 7,
                                "shot_size": "特写",
                                "camera_motion": "固定",
                                "angle": "平视",
                                "focus_char": "lin-wan",
                                "action": "她盯着空卡槽，喉结动了一下。",
                                "transition": "硬切",
                                "dramatic_function": "reaction",
                                "blocking": "她盯着空卡槽，喉结动了一下",
                                "face_ratio": 0.5,
                                "anchor": "车门",
                                "axis_side": "left",
                                "eyeline": "林晚平视空卡槽",
                                "references": [{"role": "portrait", "ref": "lin-wan#portrait"}],
                                "audio": {"sfx": "呼吸声", "ambience": "灯管电流声"},
                                "dialogue": [{"speaker": "林晚", "text": "卡呢？",
                                              "language": "zh-CN", "offscreen": False}],
                            },
                        ],
                    },
                    {
                        "beat_id": f"{sid}-b3",
                        "marker": "选择与代价",
                        "beat_type": "payoff",
                        "purpose": "reaction",
                        "duration_sec": 11,
                        "action": "顾彦辰摊开空手，录音笔红灯在缝隙里亮起。",
                        "shots": [
                            {
                                "shot_id": f"{sid}-b3-s1",
                                "duration_sec": 7,
                                "shot_size": "近景",
                                "camera_motion": "固定",
                                "angle": "过肩",
                                "focus_char": "gu-yanchen",
                                "action": "顾彦辰靠在车门边，摊开空手。",
                                "transition": "硬切",
                                "dramatic_function": "reaction",
                                "blocking": "前景是顾彦辰的肩，后景是林晚的脸",
                                "face_ratio": 0.5,
                                "anchor": "车门",
                                "axis_side": "right",
                                "eyeline": "顾彦辰俯视林晚",
                                "ots": {"foreground": "顾彦辰的肩", "background": "林晚",
                                        "speaker": "顾彦辰", "listener": "林晚"},
                                "audio": {"sfx": "衣料摩擦", "ambience": "车库回声"},
                                "dialogue": [
                                    {"speaker": "顾彦辰", "text": "什么卡？",
                                     "language": "zh-CN", "offscreen": False},
                                    {"speaker": "林晚", "text": "你早就知道。",
                                     "language": "zh-CN", "offscreen": False},
                                ],
                            },
                            {
                                "shot_id": f"{sid}-b3-s2",
                                "duration_sec": 4,
                                "shot_size": "特写",
                                "camera_motion": "推",
                                "angle": "俯拍",
                                "focus_char": "lin-wan",
                                "action": "录音笔红灯在缝隙里亮起。",
                                "transition": "硬切",
                                "dramatic_function": "reaction",
                                "blocking": "缝隙与红灯占画面",
                                "references": [{"role": "portrait", "ref": "lin-wan#portrait"}],
                                "audio": {"sfx": "红灯滴答", "ambience": "车库回声"},
                                "prop_ids": ["dashcam"],
                                "prop_delta": {"prop_id": "dashcam",
                                               "start": "卡槽空", "end": "被合上"},
                                "dialogue": [],
                            },
                        ],
                    },
                ],
            }
        ],
    }


def good_card(ep: int, dead_cast: list | None = None, value_same: bool = False) -> dict:
    return {
        "scene_id": f"e{ep:02d}-sc01", "pov": "lin-wan",
        "location": "地下车库", "time": "夜",
        "scene_ref": "garage",
        "shot_size": "中近景", "camera": "固定",
        "lighting": "冷白灯管顶光，柔",
        "palette": "水泥灰、冷白、暖黄灯影",
        "scene_description": (
            "深夜的地下车库 B2 层，冷白灯管嗡嗡响，只有她那辆车顶还积着一层灰。"
            "远处电梯口的指示灯是唯一的暖色，水泥地上留着两道新鲜轮胎印，"
            "风从坡道口灌进来，把塑料袋吹到车轮底下。"
        ),
        "props": [{"id": "dashcam", "name": "行车记录仪", "state": "被拿走",
                   "holder": "gu-yanchen"}],
        "visual_beats": ["车顶积灰被她擦掉一块，指印清晰",
                         "录音笔的红点在副驾一闪一闪"],
        "cast": dead_cast or ["lin-wan", "gu-yanchen"],
        "objective": "拿到行车记录仪", "obstacle": "顾彦辰先到一步",
        "value_before": "被动/被控制",
        "value_after": "被动/被控制" if value_same else "主动/掌握筹码",
        "must_happen": ["发现存储卡已被拿走"],
        "must_not_happen": ["不能揭露顾彦辰身份"],
        "information_delta": {"lin-wan": "确认隐瞒", "audience": "看到口袋的卡",
                              "hidden": "顾彦辰的真实身份",
                              "visualized_in": [f"e{ep:02d}-sc01-b2-s1"]},
        "turn": "她假装放弃却留下录音笔",
        "cliffhanger_type": "揭露" if ep == 1 else "倒计时",
        "estimated_seconds": 90,
    }


def good_state(ep: int, leak: str | None = None) -> dict:
    return {
        "characters": {
            "lin-wan": {
                "location": "车内", "injured": False, "holds": ["录音笔"],
                "dead": False, "written_out": False,
                "knows": ["顾彦辰出现在车库"],
                "believes": ["他在替别人做事"],
                "suspects": ["他和姐姐的死有关"],
                "must_not_know": ["顾彦辰的真实身份", "存储卡在他口袋里"],
            },
            "gu-yanchen": {"location": "电梯口", "dead": False, "written_out": False,
                           "knows": ["林晚在找卡"], "believes": [], "suspects": [],
                           "must_not_know": ["林晚留了录音笔"]},
        },
        "props": {"dashcam": {"status": "被拿走", "holder": "gu-yanchen"}},
        "open_threads": ["t-01"],
    }


def good_review() -> dict:
    dims = ["hook", "causality", "character_consistency", "voice_distinctness",
            "value_shift", "information_management", "emotional_payoff", "originality"]
    return {
        "round": 1,
        "scores": {d: {"score": 4, "evidence": "原文引用：你早就知道了，对吧？"} for d in dims},
        "issues": [], "verdict": "approved", "total": 32, "threshold": 32,
    }


BASE_SCRIPT = """# 第 1 集

## 场景 1：地下库 · 夜
（林晚、顾彦辰）

【人物】林晚｜个性：信证据不信人，被噎住时反而更安静｜外表：28 岁偏瘦，眼下发青，指节有旧握笔茧｜穿着：男友风旧夹克袖口磨白，背包带勒出一道折痕｜特征：说谎前先摸耳垂，说真话时直视对方

【人物】顾彦辰｜个性：把话绕三圈才说重点，永远留一个退路｜外表：35 岁发际线后退，下颌刮得发青，左手无名指有旧戒痕｜穿着：合身深灰夹克，袖扣一丝不苟，鞋尖擦得发亮｜特征：递东西前先在手里转半圈，笑起来只动嘴角

【场景】时间：深夜 ｜ 地点：小区地下车库 B2 层 ｜ 景别：中近景 ｜ 机位：固定 ｜ 光线：冷白灯管顶光，柔 ｜ 色调：水泥灰、冷白低饱和 ｜ 物件：行车记录仪、录音笔、车库门禁卡 ｜ 风格：写实悬疑质感
灯管嗡嗡响，只有她那辆车顶还积着一层灰。远处电梯口的指示灯是唯一的暖色，水泥地上留着两道新鲜的轮胎印，风从坡道口灌进来，把塑料袋吹到车轮底下。

【节拍 1 · 打破平衡】约 20 秒
林晚走向自己的车，车灯闪烁，顾彦辰已经站在电梯口。
林晚反手拉开沉重的车门，车内顶灯发出一片微黄的光。
冷白灯管在两人的影子里微微晃动，脚步声回荡在通道里。
林晚背对着他拉开车门，指节紧紧攥着车钥匙。
林晚：你来得比我想的早。
顾彦辰在指尖转动着金属车钥匙，缓步逼近半步。
顾彦辰：我怕有人比我更早。
钥匙扣在水泥柱上撞出一声脆响，回音在空旷的车库回荡。

【节拍 2 · 冲突升级 ← 转折】约 40 秒
林晚拉开车门检查行车记录仪，卡槽空空如也，顾彦辰缓步逼近。
后视镜里映出顾彦辰面无表情的面孔，眼神冰冷。
林晚手指用力抠住空卡槽的塑料边缘。
塑料挡板发出轻微的咔嗒声，线头耷拉在仪表盘上。
林晚：卡呢？
顾彦辰停在车门边俯视着她，身形挡住顶灯的光线。
顾彦辰：什么卡？
雨刮器被穿堂风吹得轻轻颤动，车内仪表盘闪烁着待机绿光。
顾彦辰双手插在大衣口袋里，神情没有半分波澜。
电梯上方的楼层数字从顶楼缓缓跳动下行，红光映在车窗玻璃上。
通道尽头的安全出口铁门被夜风撞了一下。

【节拍 3 · 选择与代价】约 30 秒
林晚退到驾驶座旁，猛地拉上车门。
她借着系安全带的动作，将红点微闪的录音笔推进副驾座椅缝隙。
顾彦辰转身走向电梯口，皮鞋跟在水泥地上敲出规律的声音。
林晚双手握住方向盘，车灯打亮前方斑驳的墙面。
车轮摩擦地面发出刺耳声响，车身倒出车位拐向出口坡道。
电梯门缓缓滑开，指示灯由红转绿，顾彦辰迈进轿厢没有回头。
（末尾）电梯门合上的一瞬，到底谁把存储卡拿走了？录音笔会不会被发现？
"""


def main() -> int:
    # ---------- 用例 1：干净项目应 0 blocker ----------
    base_project(2)
    episode_shell(1, [good_card(1)], BASE_SCRIPT, good_state(1), good_review())
    episode_shell(2, [good_card(2)], BASE_SCRIPT, good_state(2), good_review())
    code, out = run_validate()
    results.append(("干净项目 exit=0", code == 0, out[-400:]))

    # ---------- 用例 1b：状态看板 ----------
    code, out = run_status()
    results.append(("status exit=0", code == 0, out[-400:]))
    expected = ["故事状态看板", "2 / 2 集已通过", "已回收（按计划）", "## 数据健康"]
    ok = all(k in out for k in expected)
    results.append(("status 关键区块", ok, "" if ok else out[-600:]))

    code, out = run_status("--write")
    status_file = PROJ / "STATUS.md"
    ok = code == 0 and status_file.exists() and "## 逐集进度" in status_file.read_text(encoding="utf-8")
    results.append(("status --write", ok, "" if ok else out[-400:]))

    project_file = PROJ / "PROJECT.md"
    expected_project = ["## 项目目标", "## 计划执行", "## 当前进度", "## 质量与风险", "## 文件导航"]
    ok = (code == 0 and project_file.exists()
          and all(k in project_file.read_text(encoding="utf-8") for k in expected_project))
    results.append(("status --write 同步 PROJECT.md", ok, "" if ok else out[-600:]))

    code, out = run_overview("--write")
    ok = code == 0 and project_file.exists() and "## 项目目标" in project_file.read_text(encoding="utf-8")
    results.append(("overview --write", ok, "" if ok else out[-600:]))

    # 伏笔 status=planted 但 planted_at 晚于最新已写集 → 应提示
    tpath = PROJ / "structure/threads.yaml"
    tdata = yaml.safe_load(tpath.read_text(encoding="utf-8"))
    tdata[0]["planted_at"] = 5
    write(tpath, tdata)
    code, out = run_status()
    ok = "status=planted" in out and "晚于最新已写集" in out
    results.append(("status 伏笔状态失真", ok, "" if ok else out[-600:]))
    tdata[0]["planted_at"] = 1
    write(tpath, tdata)

    # ---------- 用例 2：死人出场 (C1) ----------
    st = good_state(1)
    st["characters"]["gu-yanchen"]["dead"] = True
    write(PROJ / "episodes/e01/state.yaml", st)
    code, out = run_validate("--stage", "cards", "--episode", "2")
    expect("C1", out, True, "死人出场")
    results.append(("C1 exit=1", code == 1, ""))

    # 恢复
    write(PROJ / "episodes/e01/state.yaml", good_state(1))

    # ---------- 用例 3：先回收后埋 (C2) ----------
    write(PROJ / "structure/threads.yaml", [
        {"id": "t-bad", "type": "伏笔", "planted_at": 2, "planned_payoff": 1,
         "status": "planted", "description": "倒序伏笔"},
    ])
    code, out = run_validate("--stage", "structure")
    expect("C2", out, True, "先回收后埋")
    results.append(("C2 exit=1", code == 1, ""))
    write(PROJ / "structure/threads.yaml", [
        {"id": "t-01", "type": "伏笔", "planted_at": 1, "planned_payoff": 2,
         "status": "planted", "description": "存储卡"},
    ])

    # ---------- 用例 4：价值无翻转 (C3) ----------
    episode_shell(1, [good_card(1, value_same=True)], BASE_SCRIPT, good_state(1), good_review())
    code, out = run_validate("--stage", "cards", "--episode", "1")
    expect("C3", out, True, "价值无翻转")
    results.append(("C3 exit=1", code == 1, ""))
    episode_shell(1, [good_card(1)], BASE_SCRIPT, good_state(1), good_review())

    # ---------- 用例 5：信息泄露 (C4) ----------
    leak_script = BASE_SCRIPT + "\n林晚：我知道你是顾彦辰的真实身份。"
    episode_shell(1, [good_card(1)], leak_script, good_state(1), good_review())
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C4", out, True, "信息泄露")
    results.append(("C4 exit=1", code == 1, ""))
    episode_shell(1, [good_card(1)], BASE_SCRIPT, good_state(1), good_review())

    # ---------- 用例 6：相邻悬念重复 (C6) ----------
    h = yaml.safe_load((PROJ / "structure/hooks.yaml").read_text(encoding="utf-8"))
    h[1]["cliffhanger_type"] = h[0]["cliffhanger_type"]  # 都改成"揭露"
    write(PROJ / "structure/hooks.yaml", h)
    code, out = run_validate("--stage", "structure")
    expect("C6", out, True, "相邻悬念重复")
    results.append(("C6 exit=1", code == 1, ""))
    h[1]["cliffhanger_type"] = "倒计时"
    write(PROJ / "structure/hooks.yaml", h)

    # ---------- 用例 7：人物字段缺失 (C7) ----------
    cpath = PROJ / "bible/characters/lin-wan.yaml"
    c = yaml.safe_load(cpath.read_text(encoding="utf-8"))
    del c["fear"]
    c["voice_samples"] = ["只有一句"]
    write(cpath, c)
    code, out = run_validate("--stage", "characters")
    expect("C7", out, True, "人物字段缺失")
    results.append(("C7 exit=1", code == 1, ""))
    write(cpath, yaml.safe_load((SKILL / "templates/character.yaml").read_text(
        encoding="utf-8")) | {  # 恢复为合法卡
        "id": "lin-wan", "name": "林晚", "role": "protagonist",
        "want": "拿到存储卡", "fear": "真相毁掉家人", "secret": "隐瞒通话",
        "lie": "只是查清楚", "wound": "没接电话", "arc": "从逃避到直面",
        "immutable_description": "28 岁偏瘦，眼下发青，指节有旧握笔茧，左眉尾一道小疤",
        "costume_id": "lin-wan-costume-01", "voice_id": "voice-lin-wan-01",
        "portrait_ref": "lin-wan#portrait",
        "voice_samples": ["a", "b", "c", "d", "e"], "voice_rules": ["短句"],
        "never_say": ["x", "y"], "visible_from": 1, "version": 1,
    })

    # ---------- 用例 8：关系对称 (C8) ----------
    rels = yaml.safe_load((PROJ / "bible/relations.yaml").read_text(encoding="utf-8"))
    rels[0]["power_diff"] = "势均力敌"
    write(PROJ / "bible/relations.yaml", rels)
    code, out = run_validate("--stage", "relations")
    expect("C8", out, True, "关系对称")
    results.append(("C8 exit=1", code == 1, ""))
    rels[0]["power_diff"] = "顾彦辰占优（信息）"
    write(PROJ / "bible/relations.yaml", rels)

    # ---------- 用例 9：连续性巡检 ----------
    code, out = run_continuity()
    results.append(("continuity 干净 exit=0", code == 0, out[-500:]))
    results.append(("continuity 账本区块",
                    "集末状态账本" in out and "人物位置轨迹" in out and "道具账本" in out,
                    "" if "集末状态账本" in out else out[-500:]))

    # K3 价值断链
    hp = PROJ / "structure/hooks.yaml"
    hooks = yaml.safe_load(hp.read_text(encoding="utf-8"))
    hooks[1]["value_before"] = "信任"
    write(hp, hooks)
    code, out = run_continuity()
    expect("K3", out, True, "连续性价值断链")
    results.append(("K3 exit=1", code == 1, ""))
    hooks[1]["value_before"] = "怀疑"
    write(hp, hooks)

    # K4 伏笔提前挂账
    tp = PROJ / "structure/threads.yaml"
    threads = yaml.safe_load(tp.read_text(encoding="utf-8"))
    threads[0]["planted_at"] = 5
    threads[0]["planned_payoff"] = 6
    write(tp, threads)
    code, out = run_continuity()
    expect("K4", out, True, "连续性伏笔提前")
    results.append(("K4 exit=1", code == 1, ""))
    threads[0]["planted_at"] = 1
    threads[0]["planned_payoff"] = 2
    write(tp, threads)

    # K6 道具断链（警告，不阻断）
    s2 = good_state(2)
    s2["props"] = {}
    write(PROJ / "episodes/e02/state.yaml", s2)
    code, out = run_continuity()
    expect("K6", out, True, "连续性道具断链")
    results.append(("K6 exit=0", code == 0, ""))
    write(PROJ / "episodes/e02/state.yaml", good_state(2))

    # K1 有剧本缺 state
    (PROJ / "episodes/e02/state.yaml").unlink()
    code, out = run_continuity()
    expect("K1", out, True, "连续性缺 state")
    results.append(("K1 exit=1", code == 1, ""))
    write(PROJ / "episodes/e02/state.yaml", good_state(2))

    # ---------- 用例 10：场景与人物描述 QC（C10 / C11） ----------
    c10c = PROJ / "episodes/e01/cards.yaml"
    s10c = PROJ / "episodes/e01/script.md"

    def mutate_card(field, broken):
        """把 e01 第一张卡的 field 换成 broken（None=删字段），返回原值。"""
        data = yaml.safe_load(c10c.read_text(encoding="utf-8"))
        old = data[0].pop(field, None)
        if broken is not None:
            data[0][field] = broken
        write(c10c, data)
        return old

    def restore_card(field, old):
        data = yaml.safe_load(c10c.read_text(encoding="utf-8"))
        data[0][field] = old
        write(c10c, data)

    # 场景卡：缺描述 / 描述过短 / 缺道具 / 缺视觉节拍
    for label, rule, field, broken in [
        ("缺 scene_description", "C10-card-scene", "scene_description", None),
        ("scene_description 过短", "C10-card-scene", "scene_description", "太短"),
        ("缺 props", "C10-card-props", "props", None),
        ("visual_beats 不足", "C10-card-beats", "visual_beats", ["只有一条"]),
    ]:
        old = mutate_card(field, broken)
        code, out = run_validate("--stage", "cards", "--episode", "1")
        expect(rule, out, True, label)
        results.append((f"{rule}·{label} exit=1", code == 1, ""))
        restore_card(field, old)

    # C10 v2：锚点引用 / 景别机位枚举 / 光线质感 / 色板漂移 / 模糊词
    for label, rule, field, broken in [
        ("缺 scene_ref", "C10-card-ref", "scene_ref", None),
        ("scene_ref 不存在", "C10-card-ref", "scene_ref", "no-such-anchor"),
        ("scene_ref 挂错锚点", "C10-card-ref", "scene_ref", "market-gate"),
        ("shot_size 缺枚举", "C10-card-shot", "shot_size", None),
        ("shot_size 非法值", "C10-card-shot", "shot_size", "超远景"),
        ("camera 非法值", "C10-card-shot", "camera", "旋转"),
        ("lighting 缺失", "C10-card-light", "lighting", None),
        ("lighting 不含光", "C10-card-light", "lighting", "右侧暖意，柔柔的"),
        ("lighting 缺软硬", "C10-card-light", "lighting", "右侧暖光照进来"),
        ("palette 缺锚点固定色", "C10-card-palette", "palette", "暖黄、促销红"),
        ("scene_description 模糊词", "C10-fuzzy", "scene_description",
         "深夜的地下车库很有氛围感，一切都那么唯美，仿佛时间静止了一般，冷白灯管在头顶嗡嗡作响。"),
    ]:
        old = mutate_card(field, broken)
        code, out = run_validate("--stage", "cards", "--episode", "1")
        expect(rule, out, True, label)
        results.append((f"{rule}·{label} exit=1", code == 1, out[-300:]))
        restore_card(field, old)

    # 人物卡：缺形象四件套
    for field in ["persona", "appearance", "wardrobe", "signature"]:
        cp = PROJ / "bible/characters/lin-wan.yaml"
        data = yaml.safe_load(cp.read_text(encoding="utf-8"))
        old = data.pop(field)
        write(cp, data)
        code, out = run_validate("--stage", "characters")
        expect("C11-card-persona", out, True, f"人物卡缺 {field}")
        results.append((f"C11-card·{field} exit=1", code == 1, ""))
        data[field] = old
        write(cp, data)

    # 剧本：缺【场景】行 / 缺要素 / 描述过短
    base_script = s10c.read_text(encoding="utf-8")

    def mutate_script(broken: str):
        s10c.write_text(broken, encoding="utf-8")

    scene_block = re.search(r"【场景】[^\n]*\n[^\n]*\n", base_script).group(0)
    mutate_script(base_script.replace(scene_block, ""))
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C10-script-scene", out, True, "剧本缺【场景】行")
    results.append(("C10-script-scene exit=1", code == 1, ""))

    mutate_script(re.sub(r" *｜ *风格：[^｜\n]*", "", base_script, count=1))
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C10-script-scene-tags", out, True, "【场景】缺风格")
    results.append(("C10-script-scene-tags exit=1", code == 1, out))

    short_scene = ("【场景】时间：深夜 ｜ 地点：地下车库 ｜ 景别：中近景 ｜ 机位：固定 ｜ "
                   "光线：冷白灯管顶光，柔 ｜ 色调：水泥灰、冷白 ｜ 物件：录音笔 ｜ 风格：写实\n太短。\n\n")
    mutate_script(base_script.replace(scene_block, short_scene))
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C10-script-scene-body", out, True, "场景描述过短")
    results.append(("C10-script-scene-body exit=1", code == 1, ""))

    # C10 v2 剧本侧：缺镜头标签 / 枚举违规 / 光线质感 / 色调过短 / 模糊词
    for label, rule, mutate in [
        ("【场景】缺景别", "C10-script-scene-tags",
         lambda s: re.sub(r" *｜ *景别：[^｜\n]*", "", s, count=1)),
        ("景别非法值", "C10-script-shot",
         lambda s: s.replace("景别：中近景", "景别：超远景", 1)),
        ("机位非法值", "C10-script-shot",
         lambda s: s.replace("机位：固定", "机位：旋转", 1)),
        ("光线缺软硬词", "C10-script-light",
         lambda s: s.replace("光线：冷白灯管顶光，柔", "光线：冷白灯管顶光", 1)),
        ("色调过短", "C10-script-palette",
         lambda s: s.replace("色调：水泥灰、冷白低饱和", "色调：灰", 1)),
        ("描述段模糊词", "C10-fuzzy", None),
    ]:
        if mutate is None:
            bad_body = scene_block.replace(
                scene_block.split("\n")[1],
                scene_block.split("\n")[1] + "灯光下的一切都很有氛围感，唯美得仿佛电影画面。")
            mutate_script(base_script.replace(scene_block, bad_body))
        else:
            mutate_script(mutate(base_script))
        code, out = run_validate("--stage", "script", "--episode", "1")
        expect(rule, out, True, label)
        results.append((f"{rule}·{label} exit=1", code == 1, out[-300:]))

    # 剧本：缺【人物】行 / 缺要素
    mutate_script(re.sub(r"【人物】林晚[^\n]*\n", "", base_script))
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C11-script-persona", out, True, "首次出场缺【人物】行")
    results.append(("C11-script-persona exit=1", code == 1, ""))

    mutate_script(base_script.replace("｜穿着：男友风旧夹克袖口磨白，背包带勒出一道折痕", ""))
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C11-script-persona-tags", out, True, "【人物】缺穿着")
    results.append(("C11-script-persona-tags exit=1", code == 1, ""))

    # 描述块不计入表演时长（塞进超长【场景】描述，估算秒数必须不变）
    clean_sec = f"{estimate_seconds(base_script):.1f}"
    pad = ("【场景】时间：深夜 ｜ 地点：地下车库 ｜ 景别：中近景 ｜ 机位：固定 ｜ "
           "光线：冷白灯管顶光，柔 ｜ 色调：水泥灰、冷白 ｜ 物件：录音笔 ｜ 风格：写实\n"
           + ("灯管嗡嗡响，水泥地反着冷光，回声比人声晚半拍。" * 15) + "\n\n")
    script_pad = base_script.replace(scene_block, scene_block + "\n" + pad)
    mutate_script(script_pad)
    code, out = run_validate("--stage", "script", "--episode", "1")
    pad_sec = f"{estimate_seconds(script_pad):.1f}"
    results.append(("描述块不计时长（秒数不变）",
                    clean_sec is not None and pad_sec == clean_sec,
                    f"clean={clean_sec} pad={pad_sec}\n{out}"))

    # 在场行（谁在场）也是说明，不计入表演时长：加长在场行秒数必须不变
    m_cast = re.search(r"(?m)^## 场景 [^\n]*\n（[^\n]*）", base_script)
    long_cast = m_cast.group(0)[:-1] + "、群演甲、群演乙、群演丙）"
    script_cast = base_script.replace(m_cast.group(0), long_cast)
    mutate_script(script_cast)
    code, out = run_validate("--stage", "script", "--episode", "1")
    cast_sec = f"{estimate_seconds(script_cast):.1f}"
    results.append(("在场行不计时长（秒数不变）",
                    clean_sec is not None and cast_sec == clean_sec,
                    f"clean={clean_sec} cast={cast_sec}\n{out}"))
    # ---------- 用例 10 追加：场景描述不写人物描述（C32）----------
    # 卡片层：scene_description 插入标志词（西装）→ C32 触发
    old_sd = mutate_card("scene_description",
                         "背景外侧：桌边倚靠着身穿西装的段志远，手里捏着会员卡。")
    code, out = run_validate("--stage", "cards", "--episode", "1")
    expect("C32-scene-char-desc", out, True, "卡片 scene_description 含西装")
    results.append(("C32-card exit=1", code == 1, out[-300:]))
    restore_card("scene_description", old_sd)

    # 剧本层：【场景】描述段插入标志词（西装）→ C32 触发
    marker_script = base_script.replace(
        scene_block, scene_block.rstrip("\n") + "，桌边倚靠着身穿西装的段志远。\n\n", 1)
    mutate_script(marker_script)
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C32-scene-char-desc", out, True, "剧本【场景】描述段含西装")
    results.append(("C32-script exit=1", code == 1, out[-300:]))
    mutate_script(base_script)

    # 干净用例：描述段抽离人物描述文本，C32 不误触发
    clean_scene = ("【场景】时间：清晨｜地点：老周鱼摊前的单宽通道｜景别：中近景｜机位：推｜"
                   "光线：白炽灯顶光偏硬，补光灯冷白柔｜色调：水泥灰、暖黄、泡沫箱白｜"
                   "物件：会员卡、电子秤、直播手机｜风格：案板、泡沫箱与油地面插进一条通道\n"
                   "通道外侧只有案板与水箱的影子，两侧光线交叉，留一条干净的通道。\n\n")
    mutate_script(re.sub(r"【场景】[^\n]*\n[^\n]*\n", clean_scene, base_script))
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C32-scene-char-desc", out, False, "剧本描述段无人物标志词")
    mutate_script(base_script)

    # C32 追加：人物名（卡片层）→ 触发（名字来自人物卡，动态读取）
    old_sd = mutate_card("scene_description",
                         "深夜的地下车库 B2 层，林晚的站位空着，冷白灯管压在水泥地上。")
    code, out = run_validate("--stage", "cards", "--episode", "1")
    expect("C32-scene-char-desc", out, True, "卡片 scene_description 含人物名")
    results.append(("C32-card-name exit=1", code == 1, out[-300:]))
    restore_card("scene_description", old_sd)

    # C32 追加：人物主体+动作（卡片层，群体）→ 触发
    old_sd = mutate_card("scene_description",
                         "深夜的地下车库 B2 层，两侧人群只能侧身挤过，冷白灯管压在水泥地上。")
    code, out = run_validate("--stage", "cards", "--episode", "1")
    expect("C32-scene-char-desc", out, True, "卡片 scene_description 含人群+动作")
    results.append(("C32-card-action exit=1", code == 1, out[-300:]))
    restore_card("scene_description", old_sd)

    # C32 追加：人物名+地名后缀（如「林晚档口」）→ 视为地名，不触发
    old_sd = mutate_card("scene_description",
                         "深夜的地下车库 B2 层，林晚档口前的卷帘门半开，冷白灯管压在水泥地上。")
    code, out = run_validate("--stage", "cards", "--episode", "1")
    expect("C32-scene-char-desc", out, False, "卡片地名「林晚档口」不触发")
    results.append(("C32-card-place exit=0", code == 0, out[-300:]))
    restore_card("scene_description", old_sd)

    # C32 追加：剧本层人物名 → 触发
    mutate_script(base_script.replace(
        scene_block, scene_block.rstrip("\n") + "，林晚靠在卷帘门边。\n\n", 1))
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C32-scene-char-desc", out, True, "剧本【场景】描述段含人物名")
    results.append(("C32-script-name exit=1", code == 1, out[-300:]))
    mutate_script(base_script)

    # C32 追加：剧本层人物主体+动作 → 触发
    mutate_script(base_script.replace(
        scene_block, scene_block.rstrip("\n") + "，两侧人流只能侧身挤过。\n\n", 1))
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C32-scene-char-desc", out, True, "剧本【场景】描述段含人群+动作")
    results.append(("C32-script-action exit=1", code == 1, out[-300:]))
    mutate_script(base_script)

    s10c.write_text(base_script, encoding="utf-8")

    # ---------- 用例 11：上游剧本交付规范 v2（节拍动作 + beats.yaml 镜头表） ----------
    # 动作行分号串联
    bad_action_semi = base_script.replace(
        "林晚走向自己的车，车灯闪烁，顾彦辰已经站在电梯口。",
        "林晚走向自己的车；车灯闪烁；顾彦辰站在电梯口。"
    )
    mutate_script(bad_action_semi)
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C12-action-chain", out, True, "动作行分号串联")
    results.append(("C12-action-chain·分号 exit=1", code == 1, ""))

    # 动作行时间串联词（然后/接着）
    bad_action_chain = base_script.replace(
        "林晚走向自己的车，车灯闪烁，顾彦辰已经站在电梯口。",
        "林晚走向自己的车，然后车灯闪烁，接着顾彦辰站在电梯口。"
    )
    mutate_script(bad_action_chain)
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C12-action-chain", out, True, "动作行时间连词")
    results.append(("C12-action-chain·连词 exit=1", code == 1, ""))
    s10c.write_text(base_script, encoding="utf-8")

    # beats.yaml 缺失
    b10c = PROJ / "episodes/e01/beats.yaml"
    b10_backup = b10c.read_text(encoding="utf-8")
    b10c.unlink()
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C13-beats-missing", out, True, "beats.yaml 缺失")
    results.append(("C13-beats-missing exit=1", code == 1, ""))

    # beats.yaml 单镜时长非法 (<4s)
    b_bad_dur = yaml.safe_load(b10_backup)
    b_bad_dur["scenes"][0]["beats"][0]["shots"][0]["duration_sec"] = 2
    b_bad_dur["scenes"][0]["beats"][0]["shots"][1]["duration_sec"] = 18
    b10c.write_text(yaml.safe_dump(b_bad_dur, allow_unicode=True), encoding="utf-8")
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C14-shot-duration", out, True, "单镜时长小于4秒")
    results.append(("C14-shot-duration·过短 exit=1", code == 1, ""))

    # beats.yaml 视角 angle 非法枚举
    b_bad_angle = yaml.safe_load(b10_backup)
    b_bad_angle["scenes"][0]["beats"][0]["shots"][0]["angle"] = "斜飞俯瞰"
    b10c.write_text(yaml.safe_dump(b_bad_angle, allow_unicode=True), encoding="utf-8")
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C14-shot-enum", out, True, "视角 angle 非法")
    results.append(("C14-shot-enum·非法视角 exit=1", code == 1, ""))

    # beats.yaml 道具变更 prop_delta 引用未登记道具
    b_bad_prop = yaml.safe_load(b10_backup)
    b_bad_prop["scenes"][0]["beats"][1]["shots"][0]["prop_delta"] = {"prop_id": "non-exist-prop", "to": "损坏"}
    b10c.write_text(yaml.safe_dump(b_bad_prop, allow_unicode=True), encoding="utf-8")
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C14-prop-delta", out, True, "prop_delta 道具未登记")
    results.append(("C14-prop-delta·未登记 exit=1", code == 1, ""))

    # beats.yaml 远景镜头承载长台词 (C15-dialogue-shot)
    b_bad_dlg = yaml.safe_load(b10_backup)
    b_bad_dlg["scenes"][0]["beats"][0]["shots"][0]["shot_size"] = "远景"
    b_bad_dlg["scenes"][0]["beats"][0]["shots"][0]["dialogue"] = [{"speaker": "林晚", "text": "你以为拿到了行车记录仪就能掩盖一切吗？"}]
    b10c.write_text(yaml.safe_dump(b_bad_dlg, allow_unicode=True), encoding="utf-8")
    code, out = run_validate("--stage", "shots", "--episode", "1")
    expect("C15-dialogue-shot", out, True, "远景承载长台词")
    results.append(("C15-dialogue-shot exit=1", code == 1, ""))

    # beats.yaml 超短镜头环绕 (C16-duration-motion-match)
    b_bad_spin = yaml.safe_load(b10_backup)
    b_bad_spin["scenes"][0]["beats"][0]["shots"][0]["duration_sec"] = 4
    b_bad_spin["scenes"][0]["beats"][0]["shots"][0]["camera_motion"] = "环绕"
    b10c.write_text(yaml.safe_dump(b_bad_spin, allow_unicode=True), encoding="utf-8")
    code, out = run_validate("--stage", "shots", "--episode", "1")
    expect("C16-duration-motion-match", out, True, "超短镜头声明环绕")
    results.append(("C16-duration-motion-match exit=1", code == 1, ""))

    # beats.yaml 远景/全景比例超标 (C15-far-shot-ratio)
    b_bad_ratio = yaml.safe_load(b10_backup)
    for b in b_bad_ratio["scenes"][0]["beats"]:
        for sh in b.get("shots", []):
            sh["shot_size"] = "全景"
            sh["dialogue"] = []
    b10c.write_text(yaml.safe_dump(b_bad_ratio, allow_unicode=True), encoding="utf-8")
    code, out = run_validate("--stage", "shots", "--episode", "1")
    expect("C15-far-shot-ratio", out, True, "全景占比超过25%")
    results.append(("C15-far-shot-ratio exit=1", code == 1, ""))

    # beats.yaml 连续 3 镜头同景别告警 (W12-shot-variety)
    b_bad_var = yaml.safe_load(b10_backup)
    shots_sc0 = []
    for b in b_bad_var["scenes"][0]["beats"]:
        shots_sc0.extend(b.get("shots", []))
    if len(shots_sc0) >= 3:
        shots_sc0[0]["shot_size"] = "中景"
        shots_sc0[1]["shot_size"] = "中景"
        shots_sc0[2]["shot_size"] = "中景"
    b10c.write_text(yaml.safe_dump(b_bad_var, allow_unicode=True), encoding="utf-8")
    code, out = run_validate("--stage", "shots", "--episode", "1")
    expect("W12-shot-variety", out, True, "连续3镜同景别告警")
    results.append(("W12-shot-variety warn", "W12-shot-variety" in out, ""))

    # beats.yaml 超长镜头超5s死机位拦截 (C17-shot-duration-dynamic)
    b_bad_c17 = yaml.safe_load(b10_backup)
    b_bad_c17["scenes"][0]["beats"][0]["shots"][0]["duration_sec"] = 6
    b_bad_c17["scenes"][0]["beats"][0]["shots"][0]["camera_motion"] = "固定"
    b_bad_c17["scenes"][0]["beats"][0]["shots"][0]["dialogue"] = []
    b_bad_c17["scenes"][0]["beats"][0]["shots"][0]["prop_delta"] = None
    b10c.write_text(yaml.safe_dump(b_bad_c17, allow_unicode=True), encoding="utf-8")
    code, out = run_validate("--stage", "shots", "--episode", "1")
    expect("C17-shot-duration-dynamic", out, True, "长镜超5s死机位拦截")
    results.append(("C17-shot-duration-dynamic exit=1", code == 1, ""))

    # 恢复 beats.yaml
    b10c.write_text(b10_backup, encoding="utf-8")

    # 单节拍超过 5 分钟 (300s) 拦截 (C17-beat-duration-cap)
    s1_path = PROJ / "episodes/e01/script.md"
    s1_backup = s1_path.read_text(encoding="utf-8")
    s1_bad_beat = s1_backup.replace("【节拍 1 · 打破平衡】约 20 秒", "【节拍 1 · 打破平衡】约 320 秒")
    s1_path.write_text(s1_bad_beat, encoding="utf-8")
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C17-beat-duration-cap", out, True, "节拍超5分钟上限拦截")
    results.append(("C17-beat-duration-cap exit=1", code == 1, ""))
    s1_path.write_text(s1_backup, encoding="utf-8")

    # 首镜头超4s拦截 (C18-three-second-hook)
    b_bad_c18 = yaml.safe_load(b10_backup)
    b_bad_c18["scenes"][0]["beats"][0]["shots"][0]["duration_sec"] = 6
    b_bad_c18["scenes"][0]["beats"][0]["shots"][1]["duration_sec"] = 4
    b10c.write_text(yaml.safe_dump(b_bad_c18, allow_unicode=True), encoding="utf-8")
    code, out = run_validate("--stage", "shots", "--episode", "1")
    expect("C18-three-second-hook", out, True, "首镜头超4秒前3秒拦截")
    results.append(("C18-three-second-hook exit=1", code == 1, ""))

    # 恢复 beats.yaml
    b10c.write_text(b10_backup, encoding="utf-8")

    # 剧本全要素表演时长偏离超 15% 拦截 (C19-script-duration-tolerance)
    s1_bad_c19 = s1_backup + "\n\n" + "\n".join(["老周又把一条大青鱼从水箱捞出来摔在冰上。" for _ in range(15)])
    s1_path.write_text(s1_bad_c19, encoding="utf-8")
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C19-script-duration-tolerance", out, True, "剧本时长偏离超15%拦截")
    results.append(("C19-script-duration-tolerance exit=1", code == 1, ""))
    s1_path.write_text(s1_backup, encoding="utf-8")

    # 单句台词超 25 字上限拦截 (C20-single-dialogue-cap)
    s1_bad_c20 = s1_backup.replace("顾彦辰：什么卡？", "顾彦辰：你以为凭借一个破行车记录仪就能够查出当年那场车祸的所有真相吗简直可笑。")
    s1_path.write_text(s1_bad_c20, encoding="utf-8")
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C20-single-dialogue-cap", out, True, "单句台词超25字上限拦截")
    results.append(("C20-single-dialogue-cap exit=1", code == 1, ""))
    s1_path.write_text(s1_backup, encoding="utf-8")

    # 台词正文内夹带动作描写拦截 (C22-dialogue-clean)
    s1_bad_c22 = s1_backup.replace("顾彦辰：什么卡？", "顾彦辰：（把玩车钥匙）什么卡？")
    s1_path.write_text(s1_bad_c22, encoding="utf-8")
    code, out = run_validate("--stage", "script", "--episode", "1")
    expect("C22-dialogue-clean", out, True, "台词行夹带动作描写拦截")
    results.append(("C22-dialogue-clean exit=1", code == 1, ""))
    s1_path.write_text(s1_backup, encoding="utf-8")

    # 恢复后整包必须全绿
    code, out = run_validate()
    results.append(("QC 用例后全绿 exit=0", code == 0, out[-500:]))

    # ---------- W5 平台工具链新增能力断言 ----------
    # 1. 独立分镜硬闸门 --stage shots --episode 1
    code_shots, out_shots = run_validate("--stage", "shots", "--episode", "1")
    results.append(("--stage shots 独立硬闸门 exit=0", code_shots == 0, out_shots[-200:]))

    # 2. 分镜自动初始化脚手架 beats_init.py
    b10c.unlink()  # 删掉手动分镜
    r_init = subprocess.run([PY, str(BEATS_INIT), SLUG, "1"],
                            capture_output=True, text=True, cwd=str(ROOT))
    results.append(("beats_init.py 自动生成 exit=0", r_init.returncode == 0 and b10c.exists(), r_init.stdout + r_init.stderr))

    # ---------- W5.2d 受限可写操作与事务回滚断言 ----------
    # 3. 正常修改受限字段
    status_c, resp_c = wv.api_handle_card_edit(PROJ, {
        "episode": 1,
        "scene_id": "e01-sc01",
        "fields": {"turn": "合法的转折点修改"},
        "author": "eval-runner",
    })
    results.append(("card_edit 正常更新 exit=200", status_c == 200 and resp_c.get("ok"), str(resp_c)))

    # 4. 非法字段拒绝
    status_ill, resp_ill = wv.api_handle_card_edit(PROJ, {
        "episode": 1,
        "scene_id": "e01-sc01",
        "fields": {"illegal_key": "hack"},
        "author": "eval-runner",
    })
    results.append(("card_edit 非法字段拦截 exit=400", status_ill == 400 and not resp_ill.get("ok"), str(resp_ill)))

    # 5. 硬闸门校验未通过自动回滚
    cards_path = PROJ / "episodes/e01/cards.yaml"
    orig_cards_content = cards_path.read_text(encoding="utf-8")
    status_rb, resp_rb = wv.api_handle_card_edit(PROJ, {
        "episode": 1,
        "scene_id": "e01-sc01",
        "fields": {"scene_description": ""},  # 触发 C10-card-scene 拦截
        "author": "eval-runner",
    })
    reverted_cards_content = cards_path.read_text(encoding="utf-8")
    results.append(("card_edit 校验未过回滚 exit=400", status_rb == 400 and orig_cards_content == reverted_cards_content, str(resp_rb)))

    # 6. 评审批注记录与留痕
    status_rev, resp_rev = wv.api_handle_review_issue(PROJ, {
        "episode": 1,
        "issue": {"severity": "warning", "code": "EVAL-NOTE", "message": "回归测试批注"},
        "author": "eval-runner",
    })
    rev_data = yaml.safe_load((PROJ / "episodes/e01/review.yaml").read_text(encoding="utf-8"))
    has_issue = any(iss.get("code") == "EVAL-NOTE" for iss in rev_data.get("issues", []))
    results.append(("review_issue 记录与留痕 exit=200", status_rev == 200 and has_issue, str(resp_rev)))

    # 7. 决策日志追加
    status_dec, resp_dec = wv.api_handle_decision(PROJ, {
        "stage": "eval",
        "action": "test_record",
        "chosen": "方案A",
        "reason": "回归测试留痕",
        "author": "eval-runner",
    })
    dec_text = (PROJ / "decisions.jsonl").read_text(encoding="utf-8")
    results.append(("decision 决策日志追加 exit=200", status_dec == 200 and "回归测试留痕" in dec_text, str(resp_dec)))

    # ---------- W6 上游交付 28 条 QC（--stage upstream） ----------
    # 正向样例必须 exit=0；每条规则至少一个变异反例。
    beats_path = PROJ / "episodes/e01/beats.yaml"
    base_up = good_upstream_beats(1)

    def run_up(data=None):
        if data is not None:
            write(beats_path, data)
        return run_validate("--stage", "upstream", "--episode", "1")

    def shot_of(data, sid):
        for sc in data["scenes"]:
            for b in sc["beats"]:
                for sh in b["shots"]:
                    if sh["shot_id"] == sid:
                        return sh
        raise KeyError(sid)

    def case_up(name, rule, mutate):
        data = copy.deepcopy(base_up)
        mutate(data)
        _, out = run_up(data)
        expect(rule, out, True, f"upstream-{name}")

    code, out = run_up(base_up)
    results.append(("upstream 正向样例 exit=0", code == 0, out[-800:]))

    case_up("one-turn", "U1-ONE-TURN",
            lambda d: d["scenes"][0]["beats"][1].update({"beat_type": "conflict"}))

    def _u2(d):
        b = d["scenes"][0]["beats"][0]
        b["action"] = "两个人对视。"
        b["shots"][0]["action"] = "两个人对视。"
        b["shots"][0].pop("prop_delta", None)

    case_up("beat-delta", "U2-BEAT-DELTA", _u2)

    # U3 读 cards.yaml，需临时改卡片
    cur_cards = cards_path.read_text(encoding="utf-8")
    cards_tmp = yaml.safe_load(cur_cards)
    cards_tmp[0]["information_delta"].pop("visualized_in", None)
    write(cards_path, cards_tmp)
    _, out = run_up(base_up)
    expect("U3-VISUAL-INFO", out, True, "upstream-visual-info")
    cards_path.write_text(cur_cards, encoding="utf-8")

    def _u4(d):
        s = shot_of(d, "e01-sc01-b2-s2")
        s["shot_size"] = "中景"
        s["focus_char"] = "gu-yanchen"

    case_up("reveal-reaction", "U4-REVEAL-REACTION", _u4)

    def _u5(d):
        shot_of(d, "e01-sc01-b1-s1")["dialogue"] = [
            {"speaker": "林晚", "text": "来了。", "language": "zh-CN", "offscreen": False}]

    case_up("hook", "U5-HOOK", _u5)

    def _u6(d):
        beats = d["scenes"][0]["beats"]
        beats[0]["purpose"] = "explain"
        beats[1]["purpose"] = "explain"

    case_up("explain", "U6-EXPLAIN", _u6)

    def _split(d):
        shot_of(d, "e01-sc01-b2-s1")["dialogue"] = [
            {"speaker": "林晚", "text": "空的。", "language": "zh-CN", "offscreen": False}]

    case_up("dlg-split", "DLG-SPLIT", _split)

    case_up("dlg-dur", "DLG-DUR",
            lambda d: shot_of(d, "e01-sc01-b2-s2").update({"duration_sec": 9}))

    def _len(d):
        shot_of(d, "e01-sc01-b2-s2")["dialogue"] = [
            {"speaker": "林晚",
             "text": "这句话故意写得特别特别长就是为了触发台词字数上限检查机制",
             "language": "zh-CN", "offscreen": False}]

    case_up("dlg-len", "DLG-LEN", _len)

    def _4s(d):
        shot_of(d, "e01-sc01-b3-s2")["dialogue"] = [
            {"speaker": "林晚", "text": "走。", "language": "zh-CN", "offscreen": False}]

    case_up("dlg-4s", "DLG-4S", _4s)

    case_up("dlg-size", "DLG-SIZE",
            lambda d: shot_of(d, "e01-sc01-b2-s2").update({"shot_size": "中景"}))

    case_up("ots-block", "OTS-BLOCK",
            lambda d: shot_of(d, "e01-sc01-b3-s1")["ots"].pop("foreground", None))

    def _off(d):
        shot_of(d, "e01-sc01-b3-s1")["dialogue"].append(
            {"speaker": "赵莉", "text": "别动。", "language": "zh-CN", "offscreen": False})

    case_up("dlg-offscreen", "DLG-OFFSCREEN", _off)

    # FRAME-FACE-REF 需同时移除镜头 references 与角色 portrait_ref
    lin_path = PROJ / "bible/characters/lin-wan.yaml"
    lin_orig = lin_path.read_text(encoding="utf-8")
    lin_tmp = yaml.safe_load(lin_orig)
    lin_tmp.pop("portrait_ref", None)
    write(lin_path, lin_tmp)
    d = copy.deepcopy(base_up)
    shot_of(d, "e01-sc01-b2-s2").pop("references", None)
    _, out = run_up(d)
    expect("FRAME-FACE-REF", out, True, "upstream-face-ref")
    lin_path.write_text(lin_orig, encoding="utf-8")

    case_up("frame-block", "FRAME-BLOCK",
            lambda d: shot_of(d, "e01-sc01-b2-s2").update(
                {"blocking": "她蹲在柜前，柜门挡在她和镜头之间"}))

    case_up("face-ratio", "FRAME-FACE-RATIO",
            lambda d: shot_of(d, "e01-sc01-b2-s2").update({"face_ratio": 0.9}))

    case_up("frame-anchor", "FRAME-ANCHOR",
            lambda d: shot_of(d, "e01-sc01-b3-s1").update({"anchor": "柜台"}))

    case_up("scene-lock", "SCENE-LOCK",
            lambda d: d["scenes"][0].pop("scene_lock", None))

    # CHAR-TRIPLE 需临时移除角色三锁定之一
    lin_tmp = yaml.safe_load(lin_orig)
    lin_tmp.pop("voice_id", None)
    write(lin_path, lin_tmp)
    _, out = run_up(base_up)
    expect("CHAR-TRIPLE", out, True, "upstream-char-triple")
    lin_path.write_text(lin_orig, encoding="utf-8")

    case_up("axis-eyeline", "AXIS-EYELINE",
            lambda d: shot_of(d, "e01-sc01-b3-s1").update({"axis_side": "left"}))

    case_up("prop-per-shot", "PROP-PER-SHOT",
            lambda d: shot_of(d, "e01-sc01-b2-s1").pop("prop_delta", None))

    case_up("aud-native", "AUD-NATIVE",
            lambda d: d["model_policy"].update({"vo_count": 1}))

    case_up("lang-zh", "LANG-ZH",
            lambda d: shot_of(d, "e01-sc01-b2-s2")["dialogue"][0].update(
                {"language": "en-US"}))

    case_up("aud-sfx", "AUD-SFX",
            lambda d: shot_of(d, "e01-sc01-b3-s2")["audio"].pop("ambience", None))

    case_up("sub-per-shot", "SUB-PER-SHOT",
            lambda d: d.update({"subtitles": [
                {"shot_id": "e01-sc01-b1-s1", "speaker": "林晚"}]}))

    # 26 条件校验：交付包存在但缺文件 → PKG-FIELDS
    delivery = PROJ / "exports/e01/delivery"
    delivery.mkdir(parents=True, exist_ok=True)
    (delivery / "manifest.json").write_text(
        json.dumps({"version": "1", "changelog": "x", "generated_from": "eval"}),
        encoding="utf-8")
    (delivery / "model_policy.json").write_text(
        json.dumps({"native_audio": True, "vo_count": 0}), encoding="utf-8")
    _, out = run_up(base_up)
    expect("PKG-FIELDS", out, True, "upstream-pkg-fields")
    shutil.rmtree(delivery, ignore_errors=True)

    # ---------- 规则 29：信息差 ----------
    case_up("knowledge-missing", "K29-MISSING",
            lambda d: d["scenes"][0].pop("knowledge", None))
    case_up("knowledge-audience", "K29-AUDIENCE",
            lambda d: d["scenes"][0].update(
                {"knowledge": {"audience": [], "characters": {}}}))

    def _stall(d):
        scene = d["scenes"][0]
        scene["knowledge"] = {"audience": ["卡槽是空的"], "characters": {}}
        reveal = next(b for b in scene["beats"] if b.get("purpose") == "reveal")
        reveal.pop("knowledge_delta", None)
        extra = copy.deepcopy(reveal)
        extra["beat_id"] = str(reveal.get("beat_id")) + "-x"
        extra["shots"] = [copy.deepcopy(reveal["shots"][0])]
        extra["shots"][0]["shot_id"] = str(extra["shots"][0].get("shot_id")) + "-x"
        scene["beats"].insert(scene["beats"].index(reveal) + 1, extra)

    case_up("knowledge-stall", "K29-STALL", _stall)
    case_up("knowledge-chars", "K29-CHARS",
            lambda d: d["scenes"][0]["knowledge"].update({"characters": ["林晚"]}))

    # ---------- S0 选题池 ----------
    ide = PROJ / "ideation"
    shutil.rmtree(ide, ignore_errors=True)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-NONE", out, True, "ideation-none")
    results.append(("IDE-NONE exit=1", code == 1, ""))

    def idea(index: int, selected: bool = False, audience=None) -> dict:
        return {"version": 1, "ideas": [{
            "id": f"idea-0{index}", "title": "样题", "one_liner": "一句话",
            "genre": "悬疑", "audience": "泛人群", "twist": "唯一转折",
            "evidence": ["证据一", "证据二"],
            "knowledge": {"audience": ["信息一"] if audience is None else audience,
                          "characters": {}},
            "stakes": "输不起", "estimated_shots": 12, "risk": "",
            "scores": {"hook": 3, "originality": 3, "producibility": 3},
            "selected": selected,
        }]}

    for index in (1, 2, 3):
        write(ide / f"idea-0{index}.yaml", idea(index, selected=(index == 1)))
    code, out = run_validate("--stage", "ideation")
    results.append(("ideation 正向 exit=0", code == 0, out[-300:]))
    expect("IDE-RESEARCH", out, True, "ideation-research-missing")

    def rewrite_ideas() -> None:
        for index in (1, 2, 3):
            write(ide / f"idea-0{index}.yaml", idea(index, selected=(index == 1)))

    def research() -> dict:
        return {
            "version": 1,
            "direction": "赛道方向",
            "questions": ["目标人群为什么看"],
            "findings": [
                {"claim": "结论一", "source": "公开榜单", "url": "https://example.com/a"},
                {"claim": "结论二", "source": "用户访谈"},
            ],
            "audience_signal": "评论区的共性诉求",
            "competition": "同构供给与差异点",
            "market": {
                "as_of": "2026-11",
                "platform": "竖屏短剧平台",
                "genre": "悬疑",
                "benchmarks": [
                    {"title": "对标一", "platform": "平台 A", "signal": "榜单前 10",
                     "source": "公开榜单", "url": "https://example.com/a"},
                    {"title": "对标二", "platform": "平台 B", "signal": "评论高频",
                     "source": "用户访谈"},
                ],
            },
            "verdict": "go：值得做一个样片",
        }

    write(ide / "research-direction.yaml", research())
    code, out = run_validate("--stage", "ideation")
    results.append(("research 完整 exit=0", code == 0, out[-300:]))
    expect("IDE-RESEARCH-FIELDS", out, False, "ideation-research-valid")
    expect("IDE-MARKET-FIELDS", out, False, "ideation-market-valid")

    no_market = research()
    no_market.pop("market")
    write(ide / "research-direction.yaml", no_market)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-MARKET", out, True, "ideation-market-missing")
    results.append(("IDE-MARKET exit=0", code == 0, out[-300:]))

    bad_market = research()
    bad_market["market"]["benchmarks"][0].pop("source")
    write(ide / "research-direction.yaml", bad_market)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-MARKET-FIELDS", out, True, "ideation-market-fields")
    results.append(("IDE-MARKET-FIELDS exit=1", code == 1, ""))

    write(ide / "research-direction.yaml", research())
    code, out = run_tool(MARKET)
    results.append(("market exit=0", code == 0, out[-300:]))
    results.append(("market 有方向与对标", "赛道方向" in out and "对标一" in out, out[-300:]))

    # 选中卡证据能否指回调研：有交集不提示，无交集/纯文本给 IDE-EVIDENCE-TRACE（advisory）
    rewrite_ideas()
    traced = idea(1, selected=True)
    traced["ideas"][0]["evidence"] = [
        {"claim": "证据一", "source": "公开榜单"},
        {"claim": "证据二", "source": "用户访谈"},
    ]
    write(ide / "idea-01.yaml", traced)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-EVIDENCE-TRACE", out, False, "ideation-trace-ok")
    results.append(("evidence 可追溯 exit=0", code == 0, out[-300:]))

    rewrite_ideas()
    off = idea(1, selected=True)
    off["ideas"][0]["evidence"] = [
        {"claim": "证据一", "source": "个人直觉"},
        {"claim": "证据二", "source": "同行转述"},
    ]
    write(ide / "idea-01.yaml", off)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-EVIDENCE-TRACE", out, True, "ideation-trace-miss")
    results.append(("IDE-EVIDENCE-TRACE 无交集 exit=0", code == 0, out[-300:]))

    rewrite_ideas()
    code, out = run_validate("--stage", "ideation")
    expect("IDE-EVIDENCE-TRACE", out, True, "ideation-trace-text")
    results.append(("IDE-EVIDENCE-TRACE 纯文本 exit=0", code == 0, out[-300:]))

    bad_research = research()
    bad_research["findings"][1].pop("source")
    write(ide / "research-direction.yaml", bad_research)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-RESEARCH-FIELDS", out, True, "ideation-research-fields")
    results.append(("IDE-RESEARCH-FIELDS exit=1", code == 1, ""))

    bad_research = research()
    bad_research["findings"] = [{"claim": "只有一条", "source": "来源"}]
    write(ide / "research-direction.yaml", bad_research)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-RESEARCH-FIELDS", out, True, "ideation-research-thin")
    results.append(("IDE-RESEARCH-FIELDS 少于 2 条 exit=1", code == 1, ""))

    (ide / "research-direction.yaml").unlink()

    # evidence 对象：claim+source 有效；缺字段则 IDE-EVIDENCE-FIELDS
    rewrite_ideas()
    good = idea(1, selected=True)
    good["ideas"][0]["evidence"] = [
        {"claim": "证据一", "source": "来源一", "url": "https://example.com/b"},
        "证据二",
    ]
    write(ide / "idea-01.yaml", good)
    code, out = run_validate("--stage", "ideation")
    results.append(("evidence 对象 exit=0", code == 0, out[-300:]))
    expect("IDE-EVIDENCE-FIELDS", out, False, "ideation-evidence-object")

    rewrite_ideas()
    bad = idea(1, selected=True)
    bad["ideas"][0]["evidence"] = [
        {"claim": "证据一"},
        {"claim": "证据二", "source": "来源二"},
    ]
    write(ide / "idea-01.yaml", bad)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-EVIDENCE-FIELDS", out, True, "ideation-evidence-fields")
    results.append(("IDE-EVIDENCE-FIELDS exit=1", code == 1, ""))

    rewrite_ideas()

    write(ide / "idea-01.yaml", idea(1, selected=True, audience=[]))
    code, out = run_validate("--stage", "ideation")
    expect("IDE-KNOWLEDGE", out, True, "ideation-audience")
    results.append(("IDE-KNOWLEDGE exit=1", code == 1, ""))

    write(ide / "idea-01.yaml", idea(1, selected=False))
    write(ide / "idea-02.yaml", idea(2, selected=False))
    code, out = run_validate("--stage", "ideation")
    expect("IDE-SELECT", out, True, "ideation-select")

    # S0 反例：字段/证据/评分/数量
    rewrite_ideas()
    bad = idea(1, selected=True)
    bad["ideas"][0]["title"] = ""
    write(ide / "idea-01.yaml", bad)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-FIELDS", out, True, "ideation-fields")
    results.append(("IDE-FIELDS exit=1", code == 1, ""))

    rewrite_ideas()
    bad = idea(1, selected=True)
    bad["ideas"][0]["evidence"] = ["只有一条"]
    write(ide / "idea-01.yaml", bad)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-EVIDENCE", out, True, "ideation-evidence")
    results.append(("IDE-EVIDENCE exit=1", code == 1, ""))

    rewrite_ideas()
    bad = idea(1, selected=True)
    bad["ideas"][0]["scores"]["hook"] = 9
    write(ide / "idea-01.yaml", bad)
    code, out = run_validate("--stage", "ideation")
    expect("IDE-SCORES", out, True, "ideation-scores")
    results.append(("IDE-SCORES exit=1", code == 1, ""))

    # 候选数量偏离 3–5 只是告警，不阻断
    write(ide / "idea-01.yaml", idea(1, selected=True))
    write(ide / "idea-02.yaml", idea(2, selected=False))
    (ide / "idea-03.yaml").unlink()
    code, out = run_validate("--stage", "ideation")
    expect("IDE-COUNT", out, True, "ideation-count")
    results.append(("IDE-COUNT exit=0", code == 0, out[-300:]))

    shutil.rmtree(ide, ignore_errors=True)

    # ---------- 派生工具：记忆索引 / 快照回滚 / 质量趋势 ----------
    code, out = run_script(MEMORY, "--rebuild")
    results.append(("memory rebuild exit=0", code == 0, out[-300:]))
    results.append(("memory rebuild 有文档", "条文档" in out, out[-200:]))

    code, out = run_script(MEMORY, "--query", "行车记录仪", "--kind", "premise", "--json")
    results.append(("memory 检索 exit=0", code == 0, out[-300:]))
    results.append(("memory 检索命中", '"ref"' in out and "premise.md" in out, out[-300:]))

    code, out = run_script(MEMORY, "--query", "记录", "--limit", "3")
    results.append(("memory 短词回退 exit=0", code == 0, out[-300:]))
    results.append(("memory 短词命中", "命中" in out or "未命中" in out, out[-200:]))

    code, out = run_script(SNAPSHOT, "--label", "eval")
    snap_id = ""
    match = re.search(r"快照已创建：([0-9A-Za-z-]+)", out)
    if match:
        snap_id = match.group(1)
    results.append(("snapshot 创建 exit=0", code == 0 and bool(snap_id), out[-300:]))

    code, out = run_script(SNAPSHOT, "--list")
    results.append(("snapshot 列表", code == 0 and snap_id in out, out[-300:]))

    code, out = run_script(SNAPSHOT, "--restore", "../escape", "--yes")
    results.append(("snapshot 拒绝穿越 exit=1", code == 1, out[-300:]))

    if snap_id:
        premise_path = PROJ / "bible/premise.md"
        original = premise_path.read_text(encoding="utf-8")
        write(premise_path, original + "\n<!-- eval-drift -->\n")
        code, out = run_script(SNAPSHOT, "--restore", snap_id, "--yes")
        restored = premise_path.read_text(encoding="utf-8") == original
        results.append(("snapshot 回滚 exit=0", code == 0, out[-300:]))
        results.append(("snapshot 回滚内容一致", restored, out[-300:]))
        results.append(("snapshot 回滚前留档", "pre-restore" in out, out[-300:]))

    code, out = run_script(ANALYTICS, "--window", "2")
    results.append(("analytics exit=0", code == 0, out[-300:]))
    results.append(("analytics 有趋势标题", "质量趋势" in out and "## 告警" in out, out[-300:]))
    results.append(("analytics 有节奏曲线", "节奏曲线" in out, out[-300:]))

    code, out = run_tool(ANALYZE, "--file", "episodes/e01/script.md", slug="cha-wu-ci-ren")
    results.append(("analyze exit=0", code == 0, out[-300:]))
    results.append((
        "analyze 有章节/人物/文风",
        all(section in out for section in ("## 章节", "## 人物候选", "## 文风", "## 改编清单")),
        out[-300:],
    ))
    code, out = run_tool(ANALYZE, "--file", "no-such-file.md", slug="cha-wu-ci-ren")
    results.append(("analyze 缺文件 exit=1", code == 1, out[-300:]))

    # ---------- 清理 ----------
    shutil.rmtree(PROJ, ignore_errors=True)

    # 汇总
    failed = [r for r in results if not r[1]]
    for name, ok, detail in results:
        print(f"  {'✅' if ok else '❌'} {name}" + (f"  {detail}" if detail and not ok else ""))
    print(f"\n{len(results) - len(failed)}/{len(results)} 通过")
    if failed:
        print("存在回归，修复后再提交 skill 修改。")
        return 1
    print("全绿 — skill 修改安全。")
    return 0


if __name__ == "__main__":
    sys.exit(main())

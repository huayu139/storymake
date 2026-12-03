#!/usr/bin/env python3
"""Story Lab 分镜初始化脚手架 (beats_init.py)。

功能：
    读取指定集的 script.md 与 cards.yaml，
    根据短视频（9:16 竖屏）最优实践与规范自动生成合规的 beats.yaml 骨架文件。

核心原则：
    1. 节拍时长守恒：单镜 4–10s，Σ镜头 = 节拍时长，Σ节拍 = 场景时长 = 目标时长 90s。
    2. 短视频 QC 规范自动达标：
       - 全景/远景镜头时长 <= 25% (C15-far-shot-ratio)；
       - 重要长台词 (>=12字) 严禁落在远景 (C15-dialogue-shot)；
       - <=4s 镜头严禁声明环绕 (C16-duration-motion-match)；
       - 自动交替推进景别，避免连续 3 镜头同景别 (W12-shot-variety)。
    3. 台词与动作严格同步剧本事实源。

用法:
    python beats_init.py <slug> <episode> [--force]
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path
import yaml

# 定位脚本目录与项目根目录
SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
ROOT = Path(__file__).resolve().parents[4]
if not (ROOT / "projects").exists():
    # 兼容直接从仓库根目录执行的情况
    ROOT = Path(__file__).resolve().parents[2]

sys.path.insert(0, str(SCRIPT_DIR))
try:
    from validate import (
        split_scenes,
        beat_blocks,
        action_lines,
        beat_duration,
        beat_marker,
        parse_dialogue,
        load_yaml,
        load_text,
        cjk_len,
        match_char,
        performance_text,
    )
except ImportError:
    # 简易兜底
    def cjk_len(t: str) -> int:
        return len(re.findall(r"[一-鿿]", t)) + len(re.findall(r"[A-Za-z]+", t))


def split_duration_into_shots(total_sec: int, is_first_beat: bool = False) -> list[int]:
    """将节拍总时长切分为合规的单镜时长（单镜 4–10 秒，严格求和等于 total_sec）。
    当 is_first_beat=True 时，首镜头优先固定为 4 秒以满足短视频前 3 秒抓手契约。
    """
    if total_sec <= 0:
        return [4]
    if total_sec < 4:
        return [total_sec]
    if 4 <= total_sec <= 10:
        if is_first_beat and total_sec >= 8:
            return [4, total_sec - 4]
        return [total_sec]

    if is_first_beat:
        rem_sec = total_sec - 4
        rem_durs = split_duration_into_shots(rem_sec, is_first_beat=False)
        return [4] + rem_durs

    # 计算合理镜头数，目标单镜 5-7 秒
    k = max(2, round(total_sec / 6.0))
    while total_sec / k < 4 and k > 1:
        k -= 1
    while total_sec / k > 10:
        k += 1

    base = total_sec // k
    rem = total_sec % k
    # 构造结果：前 rem 个为 base+1，其余为 base
    durs = [base + 1 if i < rem else base for i in range(k)]
    return durs


def match_character_id(name: str, chars: dict[str, dict]) -> str:
    """角色显示名匹配角色卡 ID。"""
    nm = (name or "").strip()
    if not nm:
        return ""
    for cid, c in chars.items():
        if cid == nm:
            return cid
        c_name = str(c.get("name") or "")
        base_name = re.split(r"[（(]", c_name)[0].strip()
        if nm == c_name or nm == base_name:
            return cid
        for alias in c.get("aliases") or []:
            if nm == str(alias).strip():
                return cid
    for cid, c in chars.items():
        c_name = str(c.get("name") or "")
        if nm in c_name or c_name in nm:
            return cid
    return nm


def infer_beat_type(marker: str, idx: int, total_beats: int) -> str:
    """根据节拍名称或位置推断标准 beat_type。"""
    m = marker or ""
    if "打破平衡" in m or "开场" in m or "钩子" in m:
        return "hook"
    if "升级" in m or "对峙" in m or "较量" in m:
        return "conflict"
    if "转折" in m or "turn" in m.lower():
        return "turn"
    if "代价" in m or "选择" in m or "揭露" in m or "收束" in m:
        return "payoff"
    if "悬念" in m or idx == total_beats - 1:
        return "payoff" if "payoff" in m else "hook"
    # 按位置兜底
    types = ["setup", "conflict", "turn", "payoff"]
    return types[min(idx, len(types) - 1)]


def generate_beats_yaml(proj: Path, ep: int, force: bool = False) -> Path:
    out_file = proj / f"episodes/e{ep:02d}/beats.yaml"
    if out_file.exists() and not force:
        raise FileExistsError(f"{out_file} 已存在！使用 --force 强制覆盖。")

    project_yaml = load_yaml(proj / "project.yaml") or {}
    target_seconds = int(project_yaml.get("seconds_per_episode") or 90)

    script_path = proj / f"episodes/e{ep:02d}/script.md"
    cards_path = proj / f"episodes/e{ep:02d}/cards.yaml"

    if not script_path.exists():
        raise FileNotFoundError(f"剧本不存在: {script_path}")
    if not cards_path.exists():
        raise FileNotFoundError(f"场景卡不存在: {cards_path}")

    script_text = load_text(script_path)
    cards_list = load_yaml(cards_path) or []

    # 加载人物卡
    chars: dict[str, dict] = {}
    chars_dir = proj / "bible/characters"
    if chars_dir.exists():
        for cf in sorted(chars_dir.glob("*.yaml")):
            cdata = load_yaml(cf)
            if isinstance(cdata, dict) and cdata.get("id"):
                chars[cdata["id"]] = cdata

    # 加载场景锚点库
    scenes_dict: dict[str, dict] = {}
    scenes_path = proj / "bible/scenes.yaml"
    if scenes_path.exists():
        s_data = load_yaml(scenes_path)
        if isinstance(s_data, dict) and isinstance(s_data.get("scenes"), list):
            scenes_dict = {str(s.get("id")): s for s in s_data["scenes"] if isinstance(s, dict) and s.get("id")}

    # 切分场景
    scenes_script = split_scenes(performance_text(script_text))
    if len(scenes_script) != len(cards_list):
        print(f"提示: script.md 场景数 ({len(scenes_script)}) 与 cards.yaml ({len(cards_list)}) 不一致")

    # 视听循环调色盘（中近景为主力，防视觉疲劳轮转）
    shot_sizes_cycle = ["中近景", "近景", "特写", "中景", "中近景", "特写", "近景"]
    camera_motions_cycle = ["固定", "推", "移", "固定", "推", "摇", "固定"]
    angles_cycle = ["平视", "过肩", "俯拍", "平视", "仰拍", "平视"]

    shot_cycle_idx = 0
    scenes_out: list[dict] = []
    global_shot_count = 0

    for s_idx, (s_title, s_block) in enumerate(scenes_script):
        card = cards_list[s_idx] if s_idx < len(cards_list) and isinstance(cards_list[s_idx], dict) else {}
        scene_id = card.get("scene_id") or f"e{ep:02d}-sc{s_idx + 1:02d}"
        scene_ref = card.get("scene_ref") or (list(scenes_dict.keys())[0] if scenes_dict else "")
        est_sec = int(card.get("estimated_seconds") or 0)
        cast = card.get("cast") or []
        pov = card.get("pov") or (cast[0] if cast else "")
        props = card.get("props") or []
        prop_ids = [str(p.get("id")) for p in props if isinstance(p, dict) and p.get("id")]

        s_beats = beat_blocks(s_block)
        beats_out: list[dict] = []
        scene_duration_sum = 0

        for b_idx, (b_title, b_lines) in enumerate(s_beats):
            beat_id = f"{scene_id}-b{b_idx + 1}"
            marker = beat_marker(b_title)
            b_dur = beat_duration(b_title) or 10
            b_type = infer_beat_type(marker, b_idx, len(s_beats))

            acts = action_lines(b_lines)
            main_action = acts[0] if acts else "角色在场景中行动推进剧情。"
            # 去掉时间连词
            main_action = re.sub(r"[然后接着随后紧接着]", "", main_action)

            # 解析台词
            parsed_dlgs = [parse_dialogue(l) for l in b_lines if parse_dialogue(l)]

            # 切分镜头时长（首节拍首镜保证 ≤4s，契合短视频前 3 秒抓手）
            is_first_beat = (s_idx == 0 and b_idx == 0)
            shot_durs = split_duration_into_shots(b_dur, is_first_beat=is_first_beat)
            n_shots = len(shot_durs)

            # 将台词分配到镜头
            dlgs_per_shot: list[list] = [[] for _ in range(n_shots)]
            if parsed_dlgs:
                for d_i, pd in enumerate(parsed_dlgs):
                    target_shot_idx = min(d_i * n_shots // len(parsed_dlgs), n_shots - 1)
                    # speaker 与剧本逐字一致；focus_char 用匹配的 ID
                    dlgs_per_shot[target_shot_idx].append({
                        "speaker": pd[0],
                        "text": pd[2],
                        "delivery": pd[1] or "自然推进",
                        "pause_sec": 0.3,
                    })

            shots_out: list[dict] = []
            for sh_i, sh_dur in enumerate(shot_durs):
                global_shot_count += 1
                shot_id = f"{beat_id}-s{sh_i + 1}"
                shot_dlgs = dlgs_per_shot[sh_i]

                # 景别智能选取（短视频第 1 镜强制特写抓手，禁远景）
                if global_shot_count == 1:
                    shot_sz = "特写"
                else:
                    shot_sz = shot_sizes_cycle[shot_cycle_idx % len(shot_sizes_cycle)]
                    shot_cycle_idx += 1

                # QC 红线防御：重要对白 (>=12字) 严禁落在远景
                has_long_dlg = any(cjk_len(str(d.get("text") or "")) >= 12 for d in shot_dlgs)
                if has_long_dlg and shot_sz in ("远景", "全景"):
                    shot_sz = "中近景"

                # 机位选取（短镜头 <=4s 严禁环绕；镜头 >5s 严禁纯静止死机位，即使有台词也强制动态推进）
                cam_motion = camera_motions_cycle[shot_cycle_idx % len(camera_motions_cycle)]
                if sh_dur <= 4 and cam_motion == "环绕":
                    cam_motion = "推"
                if sh_dur > 5 and cam_motion in ("固定", "静止", ""):
                    cam_motion = "推"

                # 视角选取
                ang = angles_cycle[shot_cycle_idx % len(angles_cycle)]

                # 焦点人物（使用人物 ID）
                if shot_dlgs:
                    f_char = match_character_id(shot_dlgs[0]["speaker"], chars) or shot_dlgs[0]["speaker"]
                elif pov:
                    f_char = pov
                elif cast:
                    f_char = cast[0]
                else:
                    f_char = ""

                # 镜头动作
                if sh_i < len(acts):
                    shot_action = acts[sh_i]
                else:
                    shot_action = main_action

                # 镜头对象
                shot_data: dict = {
                    "shot_id": shot_id,
                    "duration_sec": sh_dur,
                    "shot_size": shot_sz,
                    "camera_motion": cam_motion,
                    "angle": ang,
                    "transition": "硬切",
                    "focus_char": f_char,
                    "action": shot_action,
                    "dialogue": shot_dlgs,
                }

                if prop_ids:
                    shot_data["prop_ids"] = prop_ids[:1]

                shots_out.append(shot_data)

            beat_data = {
                "beat_id": beat_id,
                "marker": marker,
                "beat_type": b_type,
                "duration_sec": b_dur,
                "action": main_action,
                "shots": shots_out,
            }
            beats_out.append(beat_data)
            scene_duration_sum += b_dur

        # 场景级收拢
        screen_dir = card.get("screen_direction") or "主体居中，动作符合场景空间轴线"
        eyeline_dir = card.get("eyeline") or "视线对齐交锋对象"
        scene_data = {
            "scene_id": scene_id,
            "scene_ref": scene_ref,
            "estimated_seconds": scene_duration_sum if est_sec == 0 else est_sec,
            "screen_direction": screen_dir,
            "eyeline": eyeline_dir,
            "beats": beats_out,
        }
        scenes_out.append(scene_data)

    # 全集末尾转场设为黑场
    if scenes_out and scenes_out[-1]["beats"] and scenes_out[-1]["beats"][-1]["shots"]:
        scenes_out[-1]["beats"][-1]["shots"][-1]["transition"] = "黑场"

    result_doc = {
        "episode": ep,
        "target_seconds": target_seconds,
        "scenes": scenes_out,
    }

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(yaml.safe_dump(result_doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return out_file


def main():
    parser = argparse.ArgumentParser(description="Story Lab 分镜初始化脚手架 (beats_init.py)")
    parser.add_argument("slug", help="故事项目标识（如 cha-wu-ci-ren）")
    parser.add_argument("episode", type=int, help="集数（如 3）")
    parser.add_argument("--force", action="store_true", help="强制覆盖已存在的 beats.yaml")
    args = parser.parse_args()

    proj = ROOT / "projects" / args.slug
    if not proj.exists():
        print(f"错误: 项目目录不存在: {proj}")
        return 1

    try:
        out_path = generate_beats_yaml(proj, args.episode, args.force)
        print(f"✅ 成功生成分镜表模板: {out_path}")
    except Exception as e:
        print(f"❌ 生成失败: {e}")
        return 1

    # 自动执行校验
    val_script = SCRIPT_DIR / "validate.py"
    if val_script.exists():
        print("\n--- 自动执行独立分镜硬闸门校验 (--stage shots) ---")
        cmd = [sys.executable, str(val_script), args.slug, "--stage", "shots", "--episode", str(args.episode)]
        r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT))
        print(r.stdout)
        if r.returncode != 0:
            print("⚠️ 存在待打磨项，请根据上述提示调整 beats.yaml 中的具体细节。")
            return r.returncode
        print("🎉 独立分镜硬闸门校验通过 (0 BLOCKER 0 WARN)！")

    return 0


if __name__ == "__main__":
    sys.exit(main())

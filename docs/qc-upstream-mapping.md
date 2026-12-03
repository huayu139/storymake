# 上游交付 QC 映射（对内）

> 版本：v1.0 · 2026-12-02
> 对应对外文档：`docs/upstream-story-requirements.md`
> 实现：`.opencode/skill/story-workbench/scripts/upstream_qc.py`
> 配置：`.opencode/skill/story-workbench/config/upstream-qc.json`

---

## 1. 运行口径

| 命令 | 行为 |
|---|---|
| `validate.py <slug> --stage upstream --episode N` | 严格：命中即 BLOCKER |
| `validate.py <slug> --stage all` | 兼容：每集只输出一条 `U-LEGACY-SUMMARY` WARN |
| `validate.py <slug> --stage shots --episode N` | 保持原 C14/C15/C16/C17 口径，不叠加本表 |

规则 26/28 仅在 `exports/eNN/delivery/` 存在时校验；不存在时 WARN「未提供交付包」。

---

## 2. 规则映射

| # | 规则 | QC code | 判定字段 | 自动化 |
|---|---|---|---|---|
| 1 | 单集一个转折 | `U1-ONE-TURN` | `beat_type/conflict_move=turn` 计数 =1；`turning_shot_id` 命中 | 自动（语义句交 S7） |
| 2 | 每拍状态变化 | `U2-BEAT-DELTA` | beat 内 `prop_delta.start!=end` 或状态动词 | 自动 |
| 3 | 关键信息视觉化 | `U3-VISUAL-INFO` | `information_delta.visualized_in` → 真实 shot | 自动 |
| 4 | 揭示后反应 | `U4-REVEAL-REACTION` | `reveal` 下一镜 `focus_char=主角` 且 CU/ECU | 自动 |
| 5 | 前 3 秒钩子 | `U5-HOOK` | 第 1 镜无台词、≤4s、有动作 | 自动 |
| 6 | 不连续解释 | `U6-EXPLAIN` | 连续两拍 `purpose=explain`；全集 explain ≤1 | 自动 |
| 7 | 一回合一镜 | `DLG-SPLIT` | 同 beat 连续台词镜；非 OTS 一镜多说话人 | 自动（启发式） |
| 8 | 台词镜 6–8s | `DLG-DUR` | `dialogue` 非空 → `duration∈[6,8]` | 自动 |
| 9 | ≤2 句/≤24 字 | `DLG-LEN` | 句数、汉字数 | 自动 |
| 10 | 4s 禁台词 | `DLG-4S` | `duration==4` 且 `dialogue` 非空 | 自动 |
| 11 | 只 CU/ECU/OTS | `DLG-SIZE` | `shot_size∈{特写,大特写}` 或 `angle=过肩` | 自动 |
| 12 | OTS 四要素 | `OTS-BLOCK` | `ots.*` 四项 + `blocking` + `screen_direction` | 自动 |
| 13 | 口型/画外 | `DLG-OFFSCREEN` | `offscreen` 或说话人在画面内 | 自动 |
| 14 | 脸部锚点 | `FRAME-FACE-REF` | CU/ECU 的 `references.role` 或 `portrait_ref` | 自动 |
| 15 | blocking 同尺度 | `FRAME-BLOCK` | CU/ECU blocking 命中全身词表 | 自动（词表） |
| 16 | face_ratio | `FRAME-FACE-RATIO` | 对话镜 `face_ratio∈[0.4,0.6]` | 自动 |
| 17 | 同场锚点 | `FRAME-ANCHOR` | 同场对话镜 `anchor` 一致 | 自动 |
| 18 | 母图/光源 | `SCENE-LOCK` | `scene_lock.*` + `lighting` 与卡片一致 | 自动 |
| 19 | 角色三锁定 | `CHAR-TRIPLE` | `immutable_description/costume_id/voice_id` | 自动 |
| 20 | 视线/轴线 | `AXIS-EYELINE` | `eyeline` + 相邻对话镜 `axis_side` 相反 | 自动 |
| 21 | 逐镜道具 | `PROP-PER-SHOT` | 关键道具在镜内 `prop_delta.start/end` | 自动 |
| 22 | 原生音频 | `AUD-NATIVE` | `model_policy.native_audio/vo_count` + 无音频文件 | 自动 |
| 23 | 简体中文 | `LANG-ZH` | `language=zh-CN` + 无英文整句 | 自动 |
| 24 | 每镜 SFX+ambience | `AUD-SFX` | `audio.sfx/ambience`（回退 `sound`） | 自动 |
| 25 | 字幕按镜 | `SUB-PER-SHOT` | cue 归属单镜单说话人；OTS 按人拆条 | 自动（派生） |
| 26 | 包完整 | `PKG-FIELDS` | 5 个 JSON 必填字段 | 条件 |
| 27 | 自检五项 0 | `SELFCHECK-ZERO` | 重算五项 | 自动 |
| 28 | 版本可追溯 | `PKG-VERSION` | `manifest.version/changelog/generated_from` | 条件 |
| 29 | 信息差登记 | `K29-MISSING / K29-AUDIENCE / K29-CHARS` | 有 reveal 的场景 `knowledge.audience` 非空、`characters` 为映射 | 自动 |
| 29 | 悬念不空转 | `K29-STALL` | 观众领先时连续揭示拍无 `knowledge_delta` | 自动 |

---

## 3. 7/25 折中实现

| 情形 | 判定 |
|---|---|
| 同一 beat 内两个连续台词镜 | `DLG-SPLIT` BLOCKER |
| 单镜内多说话人且 `angle!=过肩` | `DLG-SPLIT` BLOCKER |
| 单镜内多说话人且 `angle=过肩` | 允许；`OTS-BLOCK` 校验四要素；字幕按说话人拆条 |
| 字幕 cue 跨镜头 | `SUB-PER-SHOT` BLOCKER |

---

## 4. 字段回退规则

| 新字段 | 回退 |
|---|---|
| `shot.audio` | `shot.sound` |
| `prop_delta.start/end` | `prop_delta.from/to` |
| `character.immutable_description` | `character.appearance` |
| `dialogue.language` | 缺省视为 `zh-CN` |
| `scene.lighting` | `cards.yaml` 的 `lighting` |
| `shot.anchor` | `scene.anchor` |
| `shot.eyeline` | `scene.eyeline` |
| `shot.axis_side` | 无回退，对话镜必填 |

---

## 5. 自检输出

`--stage upstream` 结束时打印（规则 29 起为六项）：

```text
上游自检（第 1 集）: dialogue_cross_shot=0 four_sec_dialogue=0 reveal_without_reaction=0 dialogue_over_chars=0 missing_audio=0 knowledge_stall=0
```

任一项 >0 时同时输出 `SELFCHECK-ZERO` BLOCKER。

---

## 6. 回归与样例

- 正向样例：`evals/run_evals.py` 的 `good_upstream_beats()`。
- 反向样例：每条规则至少 1 个变异用例。
- 旧集兼容：`--stage all` 只输出 `U-LEGACY-SUMMARY`，不改变退出码。
- e01 重写验收：`--stage upstream --episode 1` 0 BLOCKER。

---

## 7. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v1.0 | 2026-12-02 | 初版：28 条映射、7/25 折中、字段回退、五项自检 |
| v1.1 | 2026-12-03 | 新增规则 29（信息差登记 + 悬念不空转）；S0 选题池不参与 upstream 校验 |
| v1.2 | 2026-12-03 | 自检项增至六项（补 `knowledge_stall`），提示统一为「上游自检未清零」 |

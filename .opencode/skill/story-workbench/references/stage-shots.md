# S6.5 镜头语言与分镜制作 Shots Forge

> **阶段定位**：剧本正文与视听镜头表的桥梁。将戏剧节拍拆解为工业化可拍摄的镜头序列。  
> **LLM 角色**：分镜师 / 摄影指导（Director of Photography）。  
> **核心哲学**：**节拍是戏剧单位，镜头是连续动作单位；一个镜头只承载一个连续动作 + 一个主运镜（4–10 秒）。**  
> **交付物**：`episodes/eNN/beats.yaml`（与剧本和场景卡同构严格对齐）。

---

## 1. 输入清单

- `episodes/eNN/script.md`（剧本正文，含节拍标题标注 `约 X 秒`）
- `episodes/eNN/cards.yaml`（本集场景卡，含 `scene_ref`、`props`、`visual_beats`、`turn` 等）
- `bible/scenes.yaml`（场景锚点库：空间基因、光线基调、固定色板）
- `bible/characters/*.yaml`（人物卡：外貌、穿着、体态、习惯动作）
- `docs/script-delivery-spec-v2.md`（交付规范契约）

---

## 2. 镜头设计原则 (Core Principles)

1. **竖屏构图优先 (9:16 Vertical Framing)**：
   - 近景/中近景/特写占比 $\ge 70\%$；
   - 依赖通道纵深与前后站位，不依赖横向全景宽度；
   - 双人对话优先采用过肩拍（Over-the-shoulder）或正反打平视。
2. **一镜一主体一动作 (One Subject, One Action)**：
   - 每个镜头锁定单一主焦点角色（`focus_char`）；
   - 只拍摄一段连续发生的动作簇，禁止在单镜头内让多个角色同时做大幅度不相关动作；
   - 运镜强制单一向量（`固定` / `推` / `拉` / `摇` / `移` / `跟` / `环绕` / `手持`），严禁复合运镜。
3. **时长与节奏控制 (4–10s Rule)**：
   - 单镜头时长必须落在 **4–10 秒** 区间；
   - 每个节拍内所有镜头时长之和，必须**数学上严格等于**该节拍的 `duration_sec`；
   - 超长动作（$>10\text{s}$）必须标 `segment: { index: 1, total: 2, continuation: true }` 延续分段，严禁随意改写动词。
4. **关键细节全覆盖 (Beats Coverage)**：
   - 场景卡的每一个 `visual_beats` 必须至少被一个特写或近景镜头承载；
   - 场景卡的 `must_happen` 关键事件必须有明确的视听落点镜头；
   - 发生道具状态变更时，显式标注 `prop_delta: { prop_id: id, from: 旧, to: 新 }`。

---

## 3. 产物规范与 YAML 结构 (`beats.yaml`)

```yaml
episode: 1
target_seconds: 90
scenes:
  - scene_id: e01-sc01
    estimated_seconds: 40           # = 4 + 20 + 16 (必须等于所有节拍时长之和)
    scene_ref: market-gate          # 引用 bible/scenes.yaml 锚点 ID
    screen_direction: 宣传车从右向左驶过门口，人流向对面涌动
    eyeline: 老周刀口平视水箱，抬眼平视黄会长
    start_state: { fish-tank: 水面漂着红纸屑 }
    end_state: { fish-tank: 氧气阀拧到最大 }
    conflict_axis: 段志远 vs 老周，争夺"秤盘上的规矩"
    turning_shot_id: e01-sc01-b3-s1
    beats:
      - beat_id: e01-sc01-b1
        marker: 打破平衡
        beat_type: hook             # 枚举: hook / setup / conflict / turn / payoff
        conflict_move: pressure     # 枚举: pressure / counter / turn / reveal / aftermath
        duration_sec: 4
        action: 鞭炮纸屑飘进鱼摊水箱，老周刀一捞——手停了半秒。
        shots:
          - shot_id: e01-sc01-b1-s1
            duration_sec: 4
            shot_size: 全景          # 枚举: 远景/全景/中景/中近景/近景/特写
            camera_motion: 摇       # 枚举: 固定/推/拉/摇/移/跟/环绕/手持
            angle: 平视             # 枚举: 平视/俯拍/仰拍/过肩/主观
            focus_char: zhou-liping # 主焦点角色 ID
            action: 鞭炮纸屑飘进鱼摊水箱，老周刀一捞——手停了半秒。
            transition: 硬切        # 枚举: 硬切/叠化/黑场/跳切
            dramatic_function: establish
            power_holder: environment
            blocking: 老周在柜台内侧，水箱横在身前，纸屑从画右飘入
            camera_reason: 摇镜全景先交代摊位与门口的空间轴，让纸屑的闯入有方向感
            sound:
              sfx: 菜刀划破水面水花声
              ambience: 画外锣鼓震天，喇叭循环播放开业促销
            dialogue: []
```

---

## 4. 独立硬闸门自检 (`validate.py --stage shots`)

在提交分镜产物前，必须运行分镜硬闸门：
```bash
python .opencode/skill/story-workbench/scripts/validate.py <slug> --stage shots --episode N
```

硬闸门校验项对照表：
- **S1-shot-no**：镜号集内严格连续递增（1..N），`shot_id` 全局唯一；
- **S2-scene-ref**：`scene_id` 与场景卡完全对齐，`scene_ref` 必须存在于场景锚点库；
- **S3-duration**：单镜时长 $4 \sim 10$ 秒，镜头之和 $=$ 节拍时长，全集合计偏离目标 $\le \pm 2\%$；
- **S4-picture**：画面描述非空，且命中模糊词黑名单则阻断；
- **S5-prop-ref**：`prop_ids` 与 `prop_delta` 引用的道具必须在场景卡 `props` 中登记；
- **S6-beat-cover**：卡片中的每一个 `visual_beats` 必须在镜头表中有对应画面；
- **S7-scene-cover**：场景卡中的每一个场景都必须有对应的镜头组。

---

## 4. 上游交付 QC（`--stage upstream`）

> 对外要求：`docs/upstream-story-requirements.md`；映射：`docs/qc-upstream-mapping.md`。

分镜完成后，除原有 C13/C14/C15/C16/C17 外，还必须满足：

1. **结构**：全集恰好 1 个 `beat_type=turn`；每拍有可见状态变化；关键信息在 `information_delta.visualized_in` 有对应镜头；`reveal` 后下一镜为主角 CU/ECU；第 1 镜无台词且 ≤4s；`purpose=explain` 每集 ≤1 且不连续。
2. **对话**：同 beat 不得连续两个台词镜；台词镜 6–8s；每镜 ≤2 句且 ≤24 汉字；4s 镜禁台词；台词镜只允许 `特写/大特写` 或 `angle=过肩`；OTS 必须写 `ots` 四要素；画外必须 `offscreen=true`。
3. **构图**：CU/ECU 必须有 `references` 的 `portrait/face_crop`；`blocking` 不得写全身走位；对话镜 `face_ratio ∈ [0.4,0.6]`；同场对话镜共享 `anchor`；每场有 `scene_lock` 与 `lighting`。
4. **连续性**：角色三锁定（`immutable_description/costume_id/voice_id`）；对话镜 `eyeline` 与 `axis_side` 齐全；关键道具逐镜登记 `prop_delta.start/end`。
5. **音频/语言**：`model_policy.native_audio=true`、`vo_count=0`；每镜 `audio.sfx` 与 `audio.ambience` 非空；台词 `language=zh-CN`。
6. **字幕**：每条 cue 单镜单说话人；OTS 同框按说话人拆条；不跨切点。

验收命令：

```bash
/home/jaskon139/tools/miniconda3/bin/python \
  .opencode/skill/story-workbench/scripts/validate.py <slug> --stage upstream --episode N
```

旧集兼容：`--stage all` 只输出一条 `U-LEGACY-SUMMARY` WARN，不阻断既有流程。

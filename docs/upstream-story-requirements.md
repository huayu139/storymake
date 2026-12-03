# 上游剧本交付要求（结构化剧本包）

> 版本：v1.0 · 2026-12-02
> 适用：外部剧本生成平台 → storymake 事实源 → 02–07 分镜/生成/剪辑流水线
> 验收原则：**一次生成即可成立**，不需要二次改剧本或补镜头。

---

## 0. 一句话 brief

90 秒、12–16 个镜头、8–10 句台词；一个回合一个镜头，对话只用 CU/ECU/OTS；特写给脸部锚点、不写全身走位；关键信息用画面不用嘴说；揭示后先给主角反应再切道具；所有声音由视频模型原生生成，台词简体中文、字幕按镜头切。

---

## 1. 总原则

1. 交付的不是「文案」，而是能直接进 02–07 流水线的**结构化剧本包**。
2. 每个字段都必须可机器读取；缺字段直接退回，不做人工补写。
3. 本要求只约束**交付物**，不约束创作过程；但交付物必须能通过 `validate.py --stage upstream`。
4. 代码与工具链不得硬编码任何具体剧情；角色、场景、道具、台词全部来自项目事实源。

---

## 2. 29 条规则

### A. 故事结构（1–6）

#### 1. 单集只讲一个转折
- **规则**：90 秒内只允许「一个欲望 + 一个障碍 + 一次反转」，禁止并列两条线。
- **验收**：能用一个句子说清本集转折；全集 `beat_type=turn` 恰好 1 个。
- **反例**：同时写「查身份」和「抓凶手」两条线，各有反转。

#### 2. 每个节拍必须有画面状态变化
- **规则**：每拍至少一个道具或人物状态发生可见改变。
- **验收**：`prop_delta.start != end`，且删掉台词后仍能看懂这一拍。
- **反例**：整拍只有两个人站着说话，没有任何物件/状态变化。

#### 3. 关键信息必须视觉化
- **规则**：「证件过期」「查无此人」「全家注销」「面单姓名」等信息必须各有对应画面。
- **验收**：每条关键信息在 `information_delta.visualized_in` 指向一个真实 `shot_id`，且该镜 `action` 写的是可见画面，不是只出现在 `spoken_text`。
- **反例**：角色用一句台词交代「系统里查无此人」，镜头却只拍脸。

#### 4. 揭示之后必须有反应镜头
- **规则**：任何信息揭示（名字、照片、面单、屏幕红字）之后，先给主角脸部 CU/ECU ≥1 秒，再切道具特写。
- **验收**：`dramatic_function=reveal` 的下一镜 `focus_char=主角` 且景别为 CU/ECU。
- **反例**：揭示镜头直接切到下一个动作，没有主角反应。

#### 5. 前 3 秒必须有视觉钩子
- **规则**：用异常动作或异常物件开场，不允许用旁白/字幕交代背景。
- **验收**：第 1 个镜头无台词、`duration_sec <= 4`、有明确异常动作或物件。
- **反例**：开场黑底白字「三年前……」，或先来一段环境全景。

#### 6. 不允许连续两个解释性节拍
- **规则**：解释性内容（背景、规则、前史）每集最多 1 拍，且必须挂在动作上。
- **验收**：连续两拍的 `purpose` 不得都是 `explain`；全集 `explain` 拍数 ≤1。
- **反例**：第一拍讲身世，第二拍讲规则，都没有可见动作。

### B. 对话与镜头（7–13）

#### 7. 一个对话回合 = 一个镜头
- **规则**：同一来一回（A 说 → B 答）不得跨镜。
- **验收**：同一 beat 内不得出现两个连续带台词的镜头；一镜内出现 A→B 时，该镜必须是 OTS 同框。
- **反例**：A 在镜头 1 说，B 在镜头 2 答，中间没有动作镜。

#### 8. 带台词镜头时长 6–8 秒
- **规则**：短于 6 秒不许放台词。
- **验收**：`dialogue` 非空的镜头，`duration_sec ∈ [6, 8]`。
- **反例**：4 秒镜头里塞一句台词。

#### 9. 每镜台词 ≤2 句、≤24 个汉字
- **规则**：超出就拆节拍，不许硬塞。
- **验收**：按句号/问号/感叹号计数 ≤2；该镜所有台词汉字总数 ≤24。
- **反例**：一镜里三句话、35 个字。

#### 10. 4 秒镜头禁止出现台词
- **规则**：4 秒只用于动作、反应、道具插入。
- **验收**：`duration_sec == 4` 时 `dialogue` 必须为空。
- **反例**：4 秒镜头里放一句「你早就知道了」。

#### 11. 对话镜头景别只允许 CU / ECU / OTS
- **规则**：禁止用全景、中景承载对话。
- **验收**：有台词的镜头 `shot_size ∈ {特写, 大特写}`，或 `angle=过肩`。
- **反例**：中景里两个人对话。

#### 12. OTS 双人镜头必须写清四件事
- **规则**：前景是谁、后景是谁、谁在说、谁在听；同一回合内不换轴。
- **验收**：`ots.foreground / background / speaker / listener` 四项齐全且前景≠后景；`blocking` 与 `screen_direction` 同时非空。
- **反例**：只写「过肩拍两个人」，没说谁在前景、谁在说话。

#### 13. 说话人必须可见口型，或明确标记画外
- **规则**：门后说话、电话声必须标 `offscreen=true`，不得让模型自己猜。
- **验收**：每条 `dialogue` 要么 `speaker` 在画面内（`focus_char` 或场景 `cast`），要么 `offscreen=true`。
- **反例**：画外音没有标记，模型给了一个不张嘴的人。

### C. 构图与参考图（14–18）

#### 14. 特写镜头必须提供脸部锚点参考
- **规则**：CU/ECU 镜头除角色设定图外，必须附一张 portrait 裁切（脸到肩），禁止只给全身图。
- **验收**：该镜 `references` 含 `role=portrait` 或 `role=face_crop`，或角色卡有 `portrait_ref`。
- **反例**：特写只给一张全身设定图。

#### 15. blocking 必须与景别同尺度
- **规则**：特写镜头里禁止写「蹲在柜前、全身走位、柜门在人和镜头之间」这类全景空间描述。
- **验收**：CU/ECU 镜头的 `blocking` 不得包含全身动作或全身空间关系词。
- **反例**：特写 blocking 写「她蹲在柜前，柜门挡在她和镜头之间」。

#### 16. 关键帧必须声明人脸占比
- **规则**：对话镜头人脸高度占画幅 40–60%，并随交付标注。
- **验收**：有台词的镜头 `face_ratio ∈ [0.4, 0.6]`。
- **反例**：对话镜头没有 `face_ratio`，或写 0.9。

#### 17. 同场景对话镜头必须共享空间锚点
- **规则**：同一场景内的对话镜头，背景至少共享一个固定锚点（同一柜门、门框、柜台边缘），只允许景深和角度变化。
- **验收**：同一 `scene_id` 内所有对话镜头的 `anchor` 一致且非空。
- **反例**：同一场对话，前一镜背景是柜门，后一镜变成完全不同的墙。

#### 18. 每个场景提供母图与光源锁定
- **规则**：1 张 16:9 场景母图 + 机位/光源方向说明；同场景不得改变时间与主光方向。
- **验收**：场景级 `scene_lock.master_ref / camera_axis / light_direction` 齐全；`lighting` 与场景卡一致。
- **反例**：同一场前半段冷白顶光，后半段暖黄侧光。

### D. 连续性与角色（19–21）

#### 19. 角色必须三锁定
- **规则**：不可变描述、服装 id、音色 id；同一集内不得换脸、换声。
- **验收**：角色卡 `immutable_description / costume_id / voice_id` 三项齐全（`immutable_description` 可回退 `appearance`）。
- **反例**：同一角色两场戏换了发型和声线，没有任何 id 约束。

#### 20. 每镜必须写清视线与轴线
- **规则**：对话双方不得同侧，越轴必须给出理由。
- **验收**：对话镜 `eyeline` 非空；相邻对话镜 `axis_side` 相反；同侧时必须写 `reorient_reason`。
- **反例**：两个对话镜头人物都朝画面右侧看，观众以为在跟第三个人说话。

#### 21. 道具状态必须逐镜登记
- **规则**：信封是否涂黑、工牌是否佩戴、面单是否展开，每镜写 start/end。
- **验收**：该镜出现的所有关键道具都有 `prop_delta`，且 `start != end`（或明确写 `unchanged`）。
- **反例**：工牌上一镜在信封下，下一镜已经在胸口，中间没有状态登记。

### E. 音频与语言（22–25）

#### 22. 所有声音必须由视频模型原生生成
- **规则**：交付方不得提供外挂 TTS/VO、单独音轨或后期配音方案。
- **验收**：`model_policy.native_audio=true`、`vo_count=0`，包内无独立音频文件。
- **反例**：附了一条 `vo.mp3` 和配音脚本。

#### 23. 台词必须是简体中文原文
- **规则**：标注说话人、语气、是否画外；禁止给英文台词再要求中文口型。
- **验收**：`dialogue[].language == zh-CN`；文本无英文整句（连续 3 个以上英文词）。
- **反例**：台词写英文，备注「请配中文口型」。

#### 24. 每镜必须有 SFX + ambience
- **规则**：无台词镜头也不例外。
- **验收**：每镜 `audio.sfx` 与 `audio.ambience` 均非空。
- **反例**：动作镜头只写画面，没有声音。

#### 25. 字幕按镜头生成，禁止跨镜合并
- **规则**：一条字幕只对应一个镜头、一个说话人。
- **验收**：每条 cue 归属单镜单说话人；非 OTS 镜 1 条，OTS 同框镜按说话人拆条；时间轴不跨切点。
- **反例**：一句字幕从镜头 3 跨到镜头 4。

> **7 / 25 折中说明**：普通镜头一镜一说话人，A→B 用正反打两镜；只有 OTS 同框镜头允许一镜内 A→B，此时字幕按说话人拆成两条，仍不跨切点。

### F. 交付与自检（26–28）

#### 26. 交付必须包含完整结构化文件
- **规则**：`script.json`（beats/shots 全字段）、`prompt-intent.json`（中英动作/环境/光照/音效）、`storyboard.json`、关键帧清单、`model_policy`。缺字段直接退回。
- **验收**：`exports/eNN/delivery/` 下五类文件齐全且必填字段完整。
- **说明**：本期平台不生成该包；外部平台提供后由 `--stage upstream` 条件校验，未提供时只 WARN。

#### 27. 交付前必须自检并附报告
- **规则**：以下五项必须全部为 0：对话跨镜数、4 秒带台词镜头数、无反应镜头的揭示数、台词超字数镜头数、无 SFX/ambience 镜头数。
- **验收**：`validate.py --stage upstream` 重算五项并打印；任一项 >0 即 BLOCKER。
- **反例**：自检写「全部通过」，实际有 3 个 4 秒台词镜。

#### 28. 上游只读 + 版本可追溯
- **规则**：交付包带版本号与变更说明，不得回写；下游只读导入。
- **验收**：`manifest.json` 含 `version / changelog / generated_from`；包内文件不再被上游修改。
- **说明**：与 26 相同，本期条件校验。

#### 29. 信息差必须登记，且悬念不能空转
- **规则**：有揭示（`dramatic_function=reveal`）的场景必须声明 `knowledge`：观众已知什么、每个角色已知什么；当观众领先于所有角色时，允许悬念，但连续揭示拍必须有 `knowledge_delta` 推进。
- **验收**：场景缺 `knowledge` 或 `knowledge.audience` 为空即 BLOCKER；观众领先状态下连续 2 拍揭示没有新增信息即 `K29-STALL`。
- **反例**：每集都在"观众早就知道、角色还在原地惊讶"，信息差只用来拖时长。

---

## 3. 字段字典（canonical）

> 内部事实源使用 YAML；对外交付包使用同名 JSON 字段。中文枚举为内部主口径，英文为对外映射。

### 3.1 episode

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `episode` | int | 是 | 集号 |
| `target_seconds` | int | 是 | 目标时长，默认 90 |
| `model_policy` | object | 是 | 见 3.6；可回退项目级配置 |

### 3.2 scene

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `scene_id` | string | 是 | 全集唯一 |
| `scene_ref` | string | 是 | 场景锚点 id |
| `estimated_seconds` | int | 是 | = Σ beat.duration_sec |
| `anchor` | string | 是 | 同场对话共享的空间锚点 |
| `lighting` | string | 是 | 主光方向与软硬 |
| `scene_lock` | object | 是 | `master_ref / camera_axis / light_direction` |
| `screen_direction` | string | 是 | 轴线与左右关系 |
| `eyeline` | string | 是 | 本场主要视线关系 |
| `turning_shot_id` | string | 是 | 本场转折镜头 |
| `start_state` / `end_state` | map | 是 | 关键道具/人物状态 |
| `knowledge` | object | 有揭示时必填 | `audience: [信息]`、`characters: {角色id: [信息]}`；规则 29 |
| `knowledge_delta`（beat 级） | object | 悬念时必填 | `{audience: [本拍新增信息]}`；规则 29 防空转 |

### 3.3 beat

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `beat_id` | string | 是 | 全集唯一 |
| `marker` | string | 是 | 与剧本标题一致 |
| `beat_type` | enum | 是 | `hook / setup / conflict / turn / payoff` |
| `purpose` | enum | 是 | `action / reveal / reaction / explain` |
| `duration_sec` | int | 是 | = Σ shot.duration_sec |
| `action` | string | 是 | ≥6 字可见动作 |

### 3.4 shot

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `shot_id` | string | 是 | 全集唯一 |
| `duration_sec` | int | 是 | 4–10；带台词 6–8；4 秒禁台词 |
| `shot_size` | enum | 是 | `远景/全景/中景/中近景/近景/特写/大特写` |
| `angle` | enum | 是 | `平视/俯拍/仰拍/过肩/主观` |
| `focus_char` | string | 是 | 人物 id |
| `action` | string | 是 | 现在时可见动作 |
| `blocking` | string | 是 | 与景别同尺度 |
| `transition` | enum | 是 | `硬切/叠化/黑场/跳切/划像` |
| `dramatic_function` | enum | 是 | 含 `reveal / reaction` |
| `face_ratio` | float | 对话镜必填 | 0.4–0.6 |
| `anchor` | string | 是 | 可继承场景 |
| `axis_side` | enum | 对话镜必填 | `left / right` |
| `eyeline` | string | 是 | 可继承场景 |
| `references` | array | CU/ECU 必填 | `[{role: portrait|face_crop, ref}]` |
| `ots` | object | OTS 必填 | `foreground/background/speaker/listener` |
| `audio` | object | 是 | `sfx / ambience`；可回退 `sound` |
| `prop_ids` | array | 否 | 本镜出现的道具 |
| `prop_delta` | object/array | 关键道具必填 | `prop_id / start / end` |
| `dialogue` | array | 否 | 见 3.5 |

### 3.5 dialogue

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `speaker` | string | 是 | 人物显示名或 id |
| `text` | string | 是 | 简体中文；每镜 ≤2 句、≤24 字 |
| `delivery` | string | 否 | 语气 |
| `language` | string | 是 | `zh-CN` |
| `offscreen` | bool | 是 | 画外/电话必须 true |

### 3.6 model_policy（episode 或 project）

```yaml
model_policy:
  native_audio: true
  vo_count: 0
  language: zh-CN
```

### 3.7 character（additive）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `immutable_description` | string | 是 | 不可变外貌；可回退 `appearance` |
| `costume_id` | string | 是 | 本集服装 id |
| `voice_id` | string | 是 | 音色 id |
| `portrait_ref` | string | 否 | 脸部锚点引用 |

### 3.8 card.information_delta

```yaml
information_delta:
  audience: 观众看到的关键信息
  visualized_in: [shot_id]
```

### 3.9 景别映射

| 中文 | 英文 | 可用于对话 |
|---|---|---|
| 大特写 | ECU | 是 |
| 特写 | CU | 是 |
| 近景 | MCU | 否（除非 `angle=过肩`） |
| 中近景 | MS | 否 |
| 中景 | MWS | 否 |
| 全景 | WS | 否 |
| 远景 | EWS | 否 |

---

## 4. 镜头配比建议（90 秒）

| 场景 | 镜数 | 台词镜 | 动作镜 | 时长 |
|---|---|---|---|---|
| 场 1 | 5 | 2 × 7s | 3 × 4s | 26s |
| 场 2 | 7 | 4 × 7s | 3 × 4s | 40s |
| 场 3 | 4 | 2 × 7s | 2 × 5s | 24s |
| 合计 | 16 | 8 | 8 | 90s |

- 8 个台词镜，其中 2 个 OTS 各 2 句 → 8–10 句。
- 5 次关键揭示各配 1 个主角反应镜；反应镜可兼台词镜。
- 每场 1 个 `anchor` + `scene_lock` + `lighting`。

---

## 5. 自检五项（必须全 0）

| 检查项 | 对应 QC | 判定 |
|---|---|---|
| 对话跨镜数 | `DLG-SPLIT` | 同 beat 连续台词镜 |
| 4 秒带台词镜头数 | `DLG-4S` | `duration==4` 且有台词 |
| 无反应镜头的揭示数 | `U4-REVEAL-REACTION` | reveal 下一镜不是主角 CU/ECU |
| 台词超字数镜头数 | `DLG-LEN` | >2 句或 >24 字 |
| 无 SFX/ambience 镜头数 | `AUD-SFX` | 任一为空 |

---

## 6. 交付包结构（外部平台提供）

```text
exports/eNN/delivery/
  script.json          # beats/shots 全字段
  prompt-intent.json   # 中英动作/环境/光照/音效
  storyboard.json      # 分镜顺序与参考图
  keyframes.json       # 关键帧清单（portrait/face_crop/scene master）
  model_policy.json    # native_audio / vo_count / language
  subtitles.srt        # 按镜头切分
  selfcheck.json       # 五项计数
  manifest.json        # version / changelog / generated_from
```

本期平台不生成该包；`--stage upstream` 检测到该目录时校验 26/28，未检测到只 WARN。

---

## 7. 验收命令

```bash
/home/jaskon139/tools/miniconda3/bin/python \
  .opencode/skill/story-workbench/scripts/validate.py <slug> --stage upstream --episode N
```

- 退出码 0 = 无 BLOCKER。
- `--stage all` 对旧集只输出一条 `U-LEGACY-SUMMARY` WARN，不阻断既有流程。
- `--stage shots` 保持原 C14/C15/C16/C17 口径，不叠加本要求。

---

## 8. 变更记录

| 版本 | 日期 | 变更 |
|---|---|---|
| v1.0 | 2026-12-02 | 初版：28 条 + 字段字典 + 配比 + 自检 + 7/25 折中 |
| v1.1 | 2026-12-03 | 新增第 29 条：信息差登记与悬念不空转 |

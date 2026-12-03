# 场景戏剧化 · 场面调度 · 镜头修辞（S5.5 设计文档）

> 版本：v2 ｜ 日期：2026-11-14
> 适用：`cards.yaml`（S5 场景卡）、`script.md`（S6 剧本）、`beats.yaml`（S6 分镜表）
> 目标：解决四个具体问题——场景描述太简单、场景没有承载本集冲突、镜头角度没有表达冲突、对立面没有在同一空间里同框；同时把设计信息变成下游 AI 短视频生成可直接消费的机器可执行层。

---

## 1. 先厘清：这些字段是不是“专业剧本格式”？

**不是。** 标准 screenplay 页面只有场景标题、动作、角色名、台词、少量括号提示与转场。
本文新增的字段，属于专业流程里的**开发文档 + 制作文档**：

| 概念 | 专业载体 | 是否剧本正文 |
|------|----------|--------------|
| 场景目标 / 阻力 / 代价 / 转折 | 故事大纲、beat sheet、scene card、剧集 bible、coverage | ❌ |
| 场景戏剧问题 | scene card / 编剧本 / 编剧方法论 | ❌ |
| 价值翻转 | Story Grid、coverage、剧本分析 | ❌ |
| 场面调度 / 站位 / 走位 | floor plan、overhead、blocking diagram、shot list | ❌ |
| 景别 / 角度 / 运镜 | shot list、storyboard、分镜脚本 | ❌ |
| 镜头动机 / 为什么用这个角度 | 导演/摄影指导的 shot notes | ❌ |
| 权力关系 / 戏剧功能 | 无统一标准字段 | ❌ |

本项目是**文件为源**的创作工作台，下游还要接 AI 短视频生成，因此把这些“本来只存在于导演脑子里”的信息显式写入 YAML，作为：

1. 创作合同：写剧本前先想清楚，不靠临场发挥；
2. QC 锚点：`validate.py` 可以交叉校验卡片 ↔ 剧本 ↔ 分镜；
3. AI 视频输入：`prompt.py` 可以把调度、权力关系、镜头理由拼进生图/生视频提示词。

**边界**：`script.md` 仍保持人类可读的剧本格式；只增加一行 `【调度】` 作为导演注，不把 YAML 字段塞进正文。

---

## 2. 业界定义（本文的立足点）

### 2.1 场景（scene）

- 电影/电视里，场景通常指**单一地点 + 连续时间**中的一段戏，由一组镜头组成（Wikipedia, *Scene (performing arts)*）。
- 戏剧意义上，场景是**动作单位**，有开头、中段、结尾；场景结束时人物或局势必须发生变化（Wikipedia, *Scene and sequel*）。
- John Truby：场景开头要框定整场在讲什么，随后漏斗式收束到一个点，最重要的一句台词放在最后（*The Anatomy of Story*, 2008）。

### 2.2 场景的戏剧结构

- Dwight V. Swain：**scene = goal → conflict → disaster**；**sequel = reaction → dilemma → decision**（*Techniques of the Selling Writer*, 1965）。
- Jack Bickham：scene 负责推进，sequel 负责反应、权衡、决定（*Scene and Structure*, 1993）。
- Robert McKee：场景是一个微型故事，必须在一个**价值**上发生翻转；beat 是最小的动作/反应交换单位；sequence 是一组场景构建出更大的反转（*Story*, 1997）。
- 行业共识：如果一个场景删掉后故事没有任何变化，它就是废戏（delete test）。

### 2.3 镜头修辞（camera rhetoric）

- 平视：中立、平等、让观众自己判断（StudioBinder, *Camera Angles Explained*）。
- 俯拍：压制、弱势、被俯视；常与仰拍配对表达权力差。
- 仰拍：强势、压迫、英雄化；也用于让观众感到威胁。
- 过肩：对峙关系、正反打、把观众放在一方肩后。
- 荷兰角：失衡、不安、精神危机。
- 景别即心理距离：越近越私密/越压迫，越远越客观/越孤立。
- 运镜必须有动机：推=逼近/发现，拉=抽离/失去，摇=巡视/揭示，跟=追逐/绑定，环绕=围困/眩晕，手持=失控/临场。

### 2.4 晚进早出（enter late, leave early）

- William Goldman 的常用编剧原则：场景从冲突已经开始的那一刻进场，在冲突产生结果后立刻离场，砍掉寒暄、落座、走路等“到达时间”。
- 对应字段：`entry_image` / `exit_image`；对应 QC：进场首镜不得是问候，离场末镜必须落在翻转/悬念。

---

## 3. 分层模型

```
戏剧层   scene_question / conflict / power_before→power_after / scene_function
   ↓
地理层   conflict_geography（own_side / other_side / divider / depth / color_split）
        coverage_angles（≥3 个机位，至少 1 个同框）
   ↓
空间层   staging（axis / start_positions / movement / distance_curve / power_geometry）
         conflict_carrier / entry_image / exit_image / turning_image
   ↓
镜头层   camera_plan（strategy / progression / power_shot / angle_logic）
         beats: conflict_axis / conflict_move / turning_shot_id
         shots: dramatic_function / power_holder / blocking / camera_reason
   ↓
文本层   script.md：【场景】描述（前景→中景→背景，两侧同框）+ 【调度】行 + 节拍动作/台词
```

**原则：先定冲突，再定冲突地理，再定空间调度，再定镜头，最后写台词。**
不许反过来——先想好一句漂亮台词，再补一个“看起来有冲突”的场景。

---

## 4. 字段规范

### 4.1 场景卡 `cards.yaml`（每场）

```yaml
scene_question: 一句话本场戏剧问题（可回答是/否/谁/为什么）

conflict:
  want: 本场谁要什么（具体动作，不写“想赢”）
  against: 谁/什么在阻挡（具体到人或规则）
  stakes: 输赢代价（失去什么/得到什么）
  tactic: 施压方用什么手段
  counter_tactic: 反制方用什么手段
  escalation: 冲突如何升级（一个具体动作/信息）

power_before: 场首谁占上风（自由文本，含角色名/权力来源）
power_after: 场末谁占上风（必须与场首不同）

staging:
  axis: 冲突的空间轴（以什么为界：柜台/门槛/桌面/车门/通道）
  start_positions: 起始站位（谁在内/外、高/低、远/近，至少两个角色）
  movement: 走位如何升级冲突（谁向谁靠近/后退/绕到哪）
  distance_curve: 距离变化（如：两步 → 一步 → 半步）
  power_geometry: 权力几何（谁压谁、谁堵住出口、谁被框在角落）

conflict_carrier: 冲突的可见载体（道具/空间/身体部位；必须能被镜头拍到）

entry_image: 进场第一画面（晚进：跳过寒暄）
exit_image: 离场最后画面（早出：落在结果/悬念上）
turning_image: 权力翻转的可见瞬间（必须与 turn 对应）

scene_function: 删掉这场会失去什么（不可逆变化；delete test）

camera_plan:
  strategy: 本场镜头总策略（一句话）
  progression: [全景, 中景, 近景, 特写]  # 景别推进链，至少 3 档
  power_shot:
    beat: 3                     # 落在第几个节拍（1 起）
    shot_size: 特写
    angle: 仰拍                 # 不得为平视
    subject: char-id            # 权力镜头的主体
    why: 为什么这个景别/角度能表达权力变化
  angle_logic: 本场角度如何随权力易手而变化
```

#### AI 短视频用途

| 字段 | 下游用途 |
|------|----------|
| `scene_question` / `conflict` | 让 AI 生成时知道“这场在争什么”，避免画面没有戏剧任务 |
| `staging` | 直接进入视频提示词的站位/走位/距离描述，减少人物漂移与空间混乱 |
| `conflict_carrier` | 指定必须出现在画面里的关键道具/空间，保证冲突可见 |
| `entry_image` / `exit_image` / `turning_image` | 首帧、尾帧、翻转帧的提示词锚点 |
| `camera_plan.power_shot` | 关键镜头的景别/角度/主体，直接映射到分镜表 |
| `camera_plan.angle_logic` | 给分镜师/AI 的镜头语言约束，防止全片平视 |

### 4.2 冲突地理与多角度覆盖（C26）

> 解决的问题：场景描述只有“环境质感”，没有“谁和谁在哪儿对峙”。观众看得见摊位，却看不见对面的大超市；镜头里只有门洞，没有冲突发生的位置。

#### 4.2.1 场景卡新增字段

```yaml
conflict_geography:            # 同一空间里「我方 vs 对立面」的宏观格局
  own_side: 我方阵地（人物/摊位/灯光/声音，必须能被镜头识别）
  other_side: 对立面阵地（人/店/车/队伍/规则，必须同时出现在同一空间）
  divider: 分界物（门洞/门槛/通道/柜台/马路/玻璃门/秤盘）
  depth: 前景我方 → 中景分界与人群 → 背景对立面（必须同时有前景与背景）
  color_split: 两侧色彩对撞（如：暖色 vs 冷色，在分界处对撞）

coverage_angles:               # 同一场景至少 3 个机位，至少 1 个同框
  - id: e01-sc01-ca1
    viewpoint: 机位位置 + 朝向（从内向外/从外向内反打/过肩/俯拍）
    shot_size: 全景
    foreground: 前景落点（我方或对立面）
    background: 背景落点（另一侧必须可见）
    shows_both: true           # 是否同框呈现冲突两侧
    task: 这个机位让观众看到什么冲突关系（只写可拍画面）
```

#### 4.2.2 每个字段的判定标准

| 字段 | 合格 | 不合格 |
|------|------|--------|
| `own_side` | 写到具体人物/摊位/灯光/声音 | “老市场”（只有标签，没有画面） |
| `other_side` | 写到具体人/店/车/队伍/规则，且与 `own_side` 在同一空间 | “对面”（没有可见落点） |
| `divider` | 门洞/门槛/通道/柜台/马路/秤盘等可拍分界 | “气氛”“关系” |
| `depth` | 同时有前景与背景，写出前后关系 | “有纵深感” |
| `color_split` | 两种颜色 + 对撞关系（暖黄 vs 塑料红） | “色调丰富” |
| `coverage_angles` | ≥3 个不同机位，≥1 个同框，≥1 个宽景 + ≥1 个近景/特写 | 全是同一机位/全是空镜 |
| `shows_both` | 前景一侧、背景另一侧，真的同框 | 两边各提一句，但画面里只有一边 |

#### 4.2.3 “同框”不是把两边都写进一句话

合格的同框视角，必须满足：

```
前景 = 我方阵地（或对立面）
背景 = 对立面（或我方阵地）
中间 = divider 把两侧切开
```

例：

```yaml
- id: e01-sc01-ca1
  viewpoint: 门内鱼摊内侧，朝大门外（从内向外）
  shot_size: 全景
  foreground: 暖黄灯下的鱼摊水箱与老周背影
  background: 门外优鲜充气拱门与红马甲领蛋队伍
  shows_both: true
  task: 让老市场的日常前景被门外大超市的人流从门洞压进来
```

反例：

```yaml
foreground: 鱼摊和超市
background: 人群
```

这不是同框，只是把两个词并列；镜头里没有“谁在前、谁在后、谁压谁”。

#### 4.2.4 AI 短视频用途

| 字段 | 下游用途 |
|------|----------|
| `conflict_geography` | 进入场景主提示词与空镜提示词，保证 AI 不把对立面拍丢 |
| `coverage_angles` | `prompt.py --mode image` 为每个视角生成一条「场景定格空镜」提示词 |
| `shows_both` | 标记同框冲突帧，优先用于封面、定场、预告与转场 |
| `divider` | 让 AI 知道冲突发生在哪条线/哪个物件上，避免人物漂移 |
| `color_split` | 给美术/调色/AI 一个可执行的色撞约束，强化阵营识别 |

### 4.3 分镜表 `beats.yaml`

场景级新增：

```yaml
scenes:
  - scene_id: e01-sc02
    conflict_axis: 谁 vs 谁，争夺什么
    turning_shot_id: e01-sc02-b3-s2   # 权力翻转落在哪个镜头
```

节拍级新增：

```yaml
beats:
  - conflict_move: pressure   # pressure/counter/turn/reveal/aftermath
```

镜头级新增：

```yaml
shots:
  - dramatic_function: turn   # establish/hook/pressure/counter/reveal/turn/reaction/aftermath/cliffhanger
    power_holder: char-id     # 本镜头谁占上风；群像/环境用 ensemble/environment
    blocking: 镜头内站位、距离、遮挡、身体朝向（可拍）
    camera_reason: 为什么用这个景别/角度/运镜（必须提到该镜头实际使用的角度或运镜）
```

#### AI 短视频用途

- `conflict_axis` / `turning_shot_id`：让下游知道“这场戏的爆点镜头是哪一个”，剪辑和封面优先选它。
- `conflict_move`：让 AI 知道这个节拍是施压、反制还是转折，决定镜头节奏。
- `dramatic_function`：每个镜头都有明确任务，避免生成无意义的空镜。
- `power_holder`：让画面权力关系可计算（谁高、谁低、谁占画面中心）。
- `blocking`：直接进入视频提示词的人物站位/动作描述。
- `camera_reason`：导演意图，供人工/AI 复核，不进入正向画面提示词。

### 4.4 剧本 `script.md`

每场在 `【场景】` 行与描述段之后、第一个节拍之前，增加一行：

```
【调度】站位：… ｜ 距离：… ｜ 权力：… ｜ 支点：… ｜ 走位：…
```

要求：

- 5 个标签齐全，每项 ≥4 字；
- 至少出现本场 1 个道具名、2 个角色名；
- `权力` 必须写出场首→场末的变化；
- `距离` 必须写出变化（如：两步 → 半步）；
- `支点` 必须与 `conflict_carrier` 对应；
- `走位` 必须可拍（谁向谁移动/退开/绕到哪）。

这一行是给导演、摄影、AI 视频生成看的**调度注**，不占表演时长，也不替代剧本正文。

---

## 5. QC 原则（可执行）

### 5.1 场景定义合规

1. **单一地点 + 连续时间**：一场戏不跨地点；跨地点必须拆场。
2. **有戏剧问题**：`scene_question` 必须能回答，不能是陈述句。
3. **有价值变化**：`value_before != value_after`（已有 C3）。
4. **有不可逆变化**：`scene_function` 必须说明删掉这场会失去什么。
5. **晚进早出**：`entry_image` 不得是问候/寒暄；`exit_image` 必须落在结果或悬念。

### 5.2 冲突设计合规

6. **目标具体**：`want` 必须是本场可执行的动作，不是“想赢”。
7. **阻力具体**：`against` 必须是人/规则/空间，不是“命运”。
8. **代价具体**：`stakes` 必须写失去什么，禁止“推进剧情/制造冲突”等空话。
9. **有施压与反制**：`tactic` 与 `counter_tactic` 必须不同。
10. **有升级**：`escalation` 必须是一个具体动作或信息，不能是“矛盾加深”。
11. **权力翻转**：`power_before != power_after`；`camera_plan.power_shot` 必须落在转折节拍。

### 5.3 空间调度合规

12. **空间轴**：`staging.axis` 必须落到道具或空间词（柜台/门槛/桌面/通道）。
13. **双人站位**：`staging.start_positions` 必须出现至少两个本场角色。
14. **距离变化**：`distance_curve` 必须写出变化（箭头/数字/“到/压/退”）。
15. **权力几何**：`power_geometry` 必须写出高低/内外/遮挡/出入口。
16. **冲突载体**：`conflict_carrier` 必须能被镜头拍到，且出现在 `props` 或空间词里。

### 5.4 冲突地理合规

27. **两侧可区分**：`own_side` 与 `other_side` 必须是两个可识别的阵地，不能是同一个空间的同义反复。
28. **分界可拍**：`divider` 必须落到门洞/门槛/通道/柜台/马路/秤盘等空间或道具。
29. **纵深成立**：`depth` 必须同时写出前景与背景，不能只写“有纵深感”。
30. **色撞可执行**：`color_split` 必须有两种颜色 + 对撞关系（vs/对撞/对比/压/切）。
31. **多角度覆盖**：`coverage_angles` ≥3 个，至少 1 个 `shows_both: true`，且同时有全景/中景（交代地理）与近景/特写（落冲突载体）。
32. **同框有效**：`shows_both` 视角必须前景一侧、背景另一侧，真的把对立面放进同一画面；不是两边各提一句。
33. **正文落地**：`scene_description` 与剧本场景正文都必须落到 `own_side` / `other_side` / `divider`，不能只写在 YAML 里。

### 5.5 镜头修辞合规

17. **关键镜头有理由**：`camera_reason` 必须提到该镜头实际使用的角度或运镜。
18. **权力镜头不平视**：`power_shot.angle != 平视`；主体必须在场。
19. **卡片 ↔ 分镜对齐**：`power_shot` 的节拍/景别/角度/主体必须与 `beats.yaml` 的 `turning_shot_id` 镜头一致。
20. **拒绝平铺**：每场至少 2 种景别；≥3 镜时至少 1 个非平视；≥4 镜时至少 1 个非固定运镜。
21. **转折可见**：转折镜头台词总字数 ≤12，或有 `prop_delta`；不能靠角色解释完成翻转。
22. **首尾任务**：首镜 `dramatic_function` 属于 establish/hook/pressure；末镜属于 turn/reaction/aftermath/cliffhanger；全集末镜必须是 turn/cliffhanger。

### 5.6 文本层合规

23. `【调度】` 行 5 标签齐全，且与卡片 `staging` / `conflict_carrier` 对得上。
24. `【场景】` 描述段 ≥50 字，且至少出现一个冲突痕迹词（压/逼/堵/挡/挤/围/退/让/占/空/满/堆/封/挂/贴/伸/抵/顶/背/冲/撞/砸/摔/夺/抢/守/卡/夹/悬/停/僵/抖/颤）。
25. `turning_image` 必须在剧本场景正文中留下可拍落点（2-gram 重叠 ≥2）。
26. 全集末场末镜必须落在 `exit_image` 或 `turning_image` 上（2-gram 重叠 ≥2）。

---

## 6. 常见误区

| 误区 | 后果 | 正确做法 |
|------|------|----------|
| 把环境描写当场景描述 | 画面漂亮但没戏 | 先写 `staging`，再写 `【场景】` |
| 一场戏只有一个人在说话 | 没有对抗 | `conflict` 必须有 want/against/stakes |
| 所有镜头平视固定 | 画面像监控 | 用 `power_shot` + `angle_logic` 设计权力变化 |
| 转折靠角色解释 | 观众没有视觉记忆点 | `turning_image` 必须可拍，转折镜头台词 ≤12 字 |
| 先写台词再补调度 | 调度变成装饰 | 先定冲突和走位，再让台词长在走位上 |
| 把 `camera_reason` 写成“氛围需要” | 无法复核 | 必须写“俯拍让观众与施压者一起俯视”这类具体理由 |
| 场景描述只写环境质感 | 观众看不见对立面 | 先写 `conflict_geography`，再按前景→中景→背景写描述 |
| 对立面只出现在台词里 | 画面没有对手 | `other_side` 必须落到人/店/车/队伍等可拍实体 |
| 多角度只是同一机位换景别 | 没有真正的正反打 | `coverage_angles` 至少有 1 个反向机位 + 1 个同框 |

---

## 7. 与现有 QC 的关系

| 现有规则 | 本文新增 |
|----------|----------|
| C3 价值翻转 | C23 场景戏剧化（问题/冲突/权力/删戏测试） |
| C10 场景视觉字段 | C23 调度/载体/进出场/翻转画面 |
| C13/C14 分镜同步 | C24 冲突轴/转折镜头/镜头功能/镜头理由 |
| C12 节拍动作台词 | C25 剧本调度行/场景冲突痕迹/翻转落点 |
| C10 场景描述 | C26 冲突地理/多角度覆盖/同框冲突帧 |

新增规则全部使用 `C23`–`C26` 前缀，避免与现有 C18–C22 冲突。
旧集（e03–e10）在 `--stage all` 下只报 WARN；新集和 e01/e02 演示集在 `--stage scene` 下强制 BLOCKER。

---

## 8. 参考

- Wikipedia, *Scene (performing arts)* — 场景定义、单一地点/连续时间、Truby 场景漏斗。
- Wikipedia, *Scene and sequel* — Swain 的 goal/conflict/disaster 与 reaction/dilemma/decision。
- StudioBinder, *What is a Scene* — setting/time/characters/dialogue/action/mood。
- StudioBinder, *Camera Angles Explained* — 平视/俯视/仰视/过肩/荷兰角的权力语义。
- Robert McKee, *Story*（1997）— 场景价值翻转、beat、sequence。
- Jack Bickham, *Scene and Structure*（1993）— scene/sequel 结构。
- William Goldman — enter late, leave early。
- 本项目 `docs/script-delivery-spec-v2.md`、`docs/w52-storyboard.md`、`references/stage-shots.md` — 机位/运镜枚举、一镜一动作、时长契约。

# S5 场景 Scene Forge

## LLM 角色：导演（约束求解器）

场景卡是生成剧本的**合同**：模型写剧本时不需要猜"这场戏要干嘛"，只需把合同执行得好看。

## 输入

- structure/hooks.yaml 中本集的钩子（question_raised / question_left_open / value 翻转）
- 本集上一集的 state.yaml（人物在哪、知道什么、持有什么）
- 相关人物卡与关系边
- 决策日志

## 产出：episodes/eNN/cards.yaml（场景卡数组，每集 1~3 张）

按 data-model.md 的 scene card schema。**每张卡的五要素**：

### 1. 价值翻转（Story Grid 五 commandment）

每场戏内部按五步走：

1. **Inciting Incident**：打破平衡
2. **Turning Point**：原有策略失效
3. **Crisis**：二选一的困境
4. **Climax**：角色做出选择
5. **Resolution**：选择带来代价

卡上体现为：

- `value_before → value_after`：**必须不同**（相同=废戏，校验器打回）
- `turn`：本场的转折一句话
- 价值词从题材价值表选（都市逆袭：控制/筹码/尊严/信任；甜宠：亲近/疏离/心动/心死…）

### 2. 信息差（information_delta）

四栏必填：

- 每个在场角色 `knows/believes/suspects` 的变化
- `audience`：观众比角色多知道什么
- `hidden`：谁都不知道的（导演与评审可见，演员层不可见）

### 3. must_happen / must_not_happen

- must_happen：本场必须发生的 2~3 件具体事（不是"推进剧情"这种空话）
- must_not_happen：硬边界（不许揭露 X、不许肢体冲突、不许角色说出某秘密）

### 4. 可拍性约束

- 一集一个主场景（短剧基本盘），2~3 个角色
- `estimated_seconds` ≤ project.yaml 的 seconds_per_episode；且**必须等于**剧本该场节拍时长之和
  （脚本回填阶段以本卡片值为节拍分配的总预算，全集 Σ = 目标 ±2%，QC C13-scene-sum）
- `cliffhanger_type` 仅本集最后一场必填，且必须与 hooks.yaml 本集一致

### 5. 因果链

每场必须能写成"**因为 X，所以 Y，但是 Z**"。只有"然后……然后……"的场景直接打回。

### 6. 场景视觉与结构化字段（QC 硬闸门，C10 v2）

| 字段 | 要求 |
|------|------|
| `scene_ref` | 引用 `bible/scenes.yaml` 场景锚点 id；location 能匹配锚点却没引用 → 违规 |
| `shot_size` | 枚举：远景/全景/中景/中近景/近景/特写 |
| `camera` | 枚举：固定/推/拉/摇/移/跟/环绕/手持（本场主运镜只写一种） |
| `lighting` | ≥6 字，必须含「光」+ 软硬词（柔/硬/直射/漫射/散射/透）：光源方向 + 软硬 + 时段 |
| `palette` | ≥4 字，必须包含锚点 `palette_core` 全部色名（防跨集漂移），可追加本场差异色 |
| `scene_description` | ≥20 字，写**时间/地点/物件/风格**：空间、陈设、光线、声音、气味、人流 |
| `props` | ≥1 件关键物件，元素必须有 `id` + `name`（`state`/`holder` 尽量给） |
| `visual_beats` | ≥2 条必须被镜头看到的细节，且必须服务本场 `turn`，不能纯装饰 |

生成顺序：**先定镜头，再写画面**——
1. 查 `bible/scenes.yaml` 定 `scene_ref`（复用锚点的空间基因、光线基调、固定色板）；
2. 写 `shot_size`/`camera`/`lighting`/`palette`（只写本场差异：时段、特殊布置）；
3. 再落 `scene_description`：只写摄影机拍得到的东西，不写心理活动，
   禁模糊词（`config/fuzzy-words.json`：氛围感/高级感/唯美/仿佛…）。

这些文字字段是剧本 `【场景】` 行的唯一来源，
写剧本时只能压缩、不得新编卡片里没有的关键设定；
`scripts/prompt.py` 会把锚点 + 这些字段 + 人物形象四件套直接拼成生图/生视频提示词。

## 7. S5.5 场景戏剧化 · 冲突地理 · 镜头修辞（必做，C23/C26）

场景卡不只是“场景 + 价值翻转”，还必须是一份**可拍、可执行、下游 AI 视频能消费**的导演合同。每张卡在进入 S6 前补齐：

```yaml
scene_question: 本场戏剧问题（可回答，不能是陈述句）
conflict: { want, against, stakes, tactic, counter_tactic, escalation }
power_before: 场首谁占上风
power_after: 场末谁占上风   # 必须不同
staging: { axis, start_positions, movement, distance_curve, power_geometry }
conflict_carrier: 冲突的可见载体
entry_image: 进场第一画面
exit_image: 离场最后画面
turning_image: 权力翻转的可见瞬间
scene_function: 删掉这场会失去什么
camera_plan: { strategy, progression, power_shot{beat,shot_size,angle,subject,why}, angle_logic }

# 冲突地理：对立面必须在同一空间里可见（C26）
conflict_geography:
  own_side: 我方阵地（人物/摊位/灯光/声音）
  other_side: 对立面阵地（人/店/车/队伍/规则）
  divider: 分界物（门洞/门槛/通道/柜台/马路/秤盘）
  depth: 前景我方 → 中景分界与人群 → 背景对立面
  color_split: 两侧色彩对撞（暖色 vs 冷色）

# 多角度覆盖：≥3 个机位，至少 1 个同框（C26）
coverage_angles:
  - { id: ca1, viewpoint: 从内向外, shot_size: 全景,
      foreground: 我方前景, background: 对立面背景,
      shows_both: true, task: 让观众看见谁压住谁 }
```

完整字段说明、生成六步法、常见误区与 QC 对照见 `references/stage-scene-design.md`；
业界定义与设计依据见 `docs/scene-dramaturgy-camera.md`。

**铁律**：

- `scene_description` 只写环境 = 不合格；必须按“前景→中景→背景”写到 `own_side` / `other_side` / `divider`。
- 只写“市场很旧、对面很吵” = 不合格；`conflict_geography` 必须让对立面落到可拍实体（拱门/宣传车/队伍/红马甲）。
- 多角度不是同一机位换景别：`coverage_angles` 至少 1 个反向机位 + 1 个同框镜头。
- `camera` 只写一个“推/摇” = 不够；必须用 `camera_plan` 说明景别推进与权力镜头。
- `power_shot.angle` 不得为平视；它必须落在本场转折节拍，并在 `beats.yaml` 中真实存在。
- 这些字段不是装饰：`prompt.py --mode image` 会输出每个视角的「场景定格空镜」，`--mode video` 会输出逐镜提示词。

## 8. 场景衔接（S5.6，第二场起必做，C27/C28）

第一场不写 `scene_link`；从第二场起，每张卡必须回答“上一场如何落到本场”。完整方法与关系/转场映射见 `references/stage-scene-design.md` 3.6 节与 `docs/scene-relations-best-practices.md`。

```yaml
scene_link:
  from: 上一场 scene_id
  relation: escalation     # escalation/contrast/consequence/reversal/reveal/parallel/aftermath
  relation_note: 上一场什么局面 → 本场落在哪一侧 → 为什么是这种关系
  space: inside            # same/adjacent/inside/opposite/elsewhere
  time: continuous         # continuous/immediate/later/parallel/flashback
  transition: 硬切          # 硬切/叠化/黑场/跳切/划像
  match: sound_bridge      # hard_cut/match_cut/action_match/eyeline_match/graphic_match/sound_bridge/contrast_cut/cross_cut/smash_cut
  reorient: same_side      # same_side/opposite_side/new_axis
  bridge: 同时接住上一场尾帧与本场首帧的承接物
  power_shift: 上一场谁在上风 → 本场谁夺走/失去
  audience_gain: 观众两场并置后多知道的具体事实
```

三条硬约束：

- 价值链：上一场 `value_after` 必须等于本场 `value_before`（C28-value-chain）。
- 语法自洽：`space=same/inside → same_side`、`space=elsewhere → new_axis`、硬切类 match 必须 `transition: 硬切`。
- 克制：短视频默认硬切；叠化/划像只在时间跳跃、回忆、对照或余波时使用。

同一份信息还要投影到 `beats.yaml` 场景级 `scene_link`（`from/transition/match/bridge/reorient`）与剧本第二场起的 `【场接】` 行；脚本 `scene_link.py` 可给只读建议并用 `--write` 安全补缺。

## 生成步骤

1. 读本集钩子，确定本集价值翻转的起点与终点
2. 把钩子拆成 1~3 个场景，分配价值翻转（每场一个，不许两个场共享）
3. **先做 S5.5**：写 `scene_question` / `conflict` / `power_before→after`，再定 `conflict_geography`、`staging` 与 `conflict_carrier`，最后设计 `camera_plan` 与 `coverage_angles`
4. 每场定 `scene_ref` 锚点与镜头四要素（景别/机位/光线/色调），再写 `scene_description`（前景→中景→背景，两侧同框）
5. 填 `entry_image` / `exit_image` / `turning_image` / `scene_function`、信息差、must/must_not、turn
6. **第二场起写 `scene_link`**：先确认上一场 `value_after`，再定关系、空间、时间、转场、承接物与权力换手；跑 `scene_link.py` 只读建议并人工校正
7. 展示给用户（按卡逐张展示：本场问题、冲突、冲突地理、空间轴、多角度覆盖、权力镜头、删戏代价、与上一场的衔接）

## 用户决策点

确认 / 改写某张卡 / 增删场景 / 换冲突载体 / 换权力镜头 / 换一个同框机位 / 重生成某张卡。

确认后写 cards.yaml，decisions.jsonl 留痕，先跑 `validate.py <slug> --stage cards --episode N`，
再跑 `validate.py <slug> --stage scene --episode N`（C23 场景戏剧化 + C26 冲突地理）→ 请批准 → S6。

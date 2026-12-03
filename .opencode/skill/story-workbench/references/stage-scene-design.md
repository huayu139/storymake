# S5.5 场景戏剧化与镜头修辞 Scene Dramaturgy

> **阶段定位**：S5 场景卡与 S6 剧本之间的设计层。先把“这场戏在争什么、冲突如何在空间里发生、镜头为什么这样拍”定死，再写台词与分镜。
> **LLM 角色**：导演 + 摄影指导（Director / DP）。
> **核心原则**：先定冲突，再定冲突地理，再定空间，再定镜头，最后写台词；场景描述必须让对立面在同一空间里同框，镜头角度必须表达权力变化。
> **设计依据**：`docs/scene-dramaturgy-camera.md`（业界定义、字段规范、QC 原则、来源）。
> **下游用途**：本阶段字段会进入 `beats.yaml`、`prompt.py` 生图/生视频提示词、`export.py` 拍摄稿，是 AI 短视频生成的导演层输入。

---

## 1. 什么时候做

- S5 场景卡通过 `validate.py --stage cards` 后，**先做 S5.5**，再进入 S6 写剧本。
- S6 写完剧本和 `beats.yaml` 后，**再跑一次** `validate.py --stage scene`，做卡片 ↔ 剧本 ↔ 分镜的交叉校验。
- 每一场都要做，不允许“先写剧本再补设计”。

---

## 2. 输入

- `structure/hooks.yaml` 本集钩子（value_before/value_after、question、cliffhanger_type）
- 上一集 `state.yaml`（人物位置、知识状态、道具持有人）
- `bible/characters/*.yaml`（人物形象、声音、习惯动作）
- `bible/relations.yaml`（权力关系、未说出口的话）
- `bible/scenes.yaml`（场景锚点：空间基因、光线、色板）
- `bible/world.md`（空间规则、日常质感）
- `decisions.jsonl`（用户已拍板的选择，不得推翻）

---

## 3. 六步生成法

### 第 1 步：把本集钩子拆成场景问题

本集有一个集级问题（hooks.yaml 的 question）。每场必须回答其中一个子问题。

写法：**“谁能不能/会不会/为什么/凭什么……？”**
反例：`老周很生气`（陈述句，不是问题）
正例：`对手能不能逼主角当众接下这件东西？`

### 第 2 步：写冲突合同

```yaml
conflict:
  want: 谁要什么（具体动作）
  against: 谁/什么阻挡（具体到人或规则）
  stakes: 输赢代价（失去什么/得到什么）
  tactic: 施压方用什么手段
  counter_tactic: 反制方用什么手段
  escalation: 冲突如何升级（一个具体动作/信息）
```

要求：

- `want` 必须是本场能演出来的动作，不能是“想赢”“想证明自己”。
- `against` 必须是人、规则或空间，不能是“命运”“现实”。
- `stakes` 必须写具体损失；禁止“推进剧情/制造冲突/展现人物”。
- `tactic` 与 `counter_tactic` 必须不同；否则不是对抗，是自说自话。
- `escalation` 必须是一个动作或信息，不能是“矛盾加深”。

### 第 3 步：定权力翻转与空间调度

```yaml
power_before: 场首谁占上风（含角色名/权力来源）
power_after: 场末谁占上风（必须不同）

staging:
  axis: 冲突的空间轴（柜台/门槛/桌面/通道/车门……）
  start_positions: 起始站位（谁在内/外、高/低、远/近）
  movement: 走位如何升级冲突
  distance_curve: 距离变化（两步 → 一步 → 半步）
  power_geometry: 谁压谁、谁堵住出口、谁被框在角落

conflict_carrier: 冲突的可见载体（道具/空间/身体）
entry_image: 进场第一画面（晚进）
exit_image: 离场最后画面（早出）
turning_image: 权力翻转的可见瞬间
scene_function: 删掉这场会失去什么
```

### 第 3.5 步：画出冲突地理

在写剧本描述之前，先用俯视图想清楚：这场戏的两侧各是什么？中间那条线是什么？

```yaml
conflict_geography:
  own_side: 我方阵地（人物/摊位/灯光/声音）
  other_side: 对立面阵地（人/店/车/队伍/规则）
  divider: 分界物（门洞/门槛/通道/柜台/马路/秤盘）
  depth: 前景我方 → 中景分界与人群 → 背景对立面
  color_split: 两侧色彩对撞（暖色 vs 冷色）
```

再设计多角度覆盖：

```yaml
coverage_angles:
  - id: e01-sc01-ca1
    viewpoint: 从内向外 / 从外向内反打 / 过肩 / 俯拍
    shot_size: 全景
    foreground: 前景落点
    background: 背景落点（另一侧必须可见）
    shows_both: true
    task: 这个机位让观众看到什么冲突关系
```

自检：

- 把 `own_side` 和 `other_side` 各画一个框，中间是否有 `divider`？如果没有，冲突没有发生的位置。
- `depth` 是否真的把两侧放在前后景？如果两边都在同一层，同框是假的。
- `color_split` 是否能在画面里一眼分清阵营？
- `coverage_angles` 里是否至少有一个反向机位、一个同框、一个近景/特写？
- 把这场描述给没看过剧本的人，他能不能指出“大超市在哪、老市场在哪、冲突在哪儿发生”？

自检：

- 把 `start_positions` 画成俯视图，两个人是否真的在同一个空间轴两侧？
- `movement` 是否让距离/高低/遮挡发生变化？
- `conflict_carrier` 是否是一件能被镜头拍到的东西？如果只能写成“气氛”，重想。
- `turning_image` 是否是一个**画面**，而不是一句解释？

### 第 4 步：设计镜头修辞

```yaml
camera_plan:
  strategy: 本场镜头总策略
  progression: [全景, 中景, 近景, 特写]
  power_shot:
    beat: 3
    shot_size: 特写
    angle: 仰拍
    subject: char-id
    why: 为什么这个景别/角度能表达权力变化
  angle_logic: 本场角度如何随权力易手而变化
```

要求：

- `progression` 至少 3 档，按景别由宽到紧推进；转折镜头不能是最宽的那一档。
- `power_shot.angle` 不得为 `平视`；必须选俯拍/仰拍/过肩/主观之一，并说明它如何表达权力。
- `power_shot.subject` 必须是本场 cast 中的角色。
- `power_shot.why` 必须写“这个角度让观众站在谁的位置、看到谁被压/被抬”，不能写“更有氛围”。
- `angle_logic` 必须写出角度随权力易手的变化，例如“施压时俯拍压主角，反制后仰拍抬主角”。

### 第 5 步：写剧本场景描述与调度行

`script.md` 每场：

```
## 场景 N：地点 · 时间
（角色 A、角色 B）

【人物】…（本集首次出场才写）

【场景】时间：… ｜ 地点：… ｜ 景别：… ｜ 机位：… ｜ 光线：… ｜ 色调：… ｜ 物件：… ｜ 风格：…
≥50 字可拍描述：按「前景 → 中景 → 背景」写，必须同时落到 own_side / other_side / divider，并包含至少一个冲突痕迹（压/逼/堵/挡/挤/围/退/让/占/空/满/堆/封/挂/贴/伸/抵/顶/背/冲/撞/砸/摔/夺/抢/守/卡/夹/悬/停/僵/抖/颤）。

【调度】站位：… ｜ 距离：… ｜ 权力：… ｜ 支点：… ｜ 走位：…
```

要求：

- 场景描述不是环境散文：先写我方阵地，再写分界物，最后写对立面在同一空间里的落点。
- 如果 `other_side` 是“大超市/对面队伍”，正文必须让它可见（拱门、宣传车、红马甲、领蛋队伍），不能只写“对面很吵”。
- `【调度】` 行是从卡片 `staging` + `conflict_carrier` 压缩来的，不是新编。
- 必须出现本场至少 1 个道具名、2 个角色名。
- `权力` 写场首→场末变化；`距离` 写变化；`支点` 写冲突载体；`走位` 写可拍动作。
- 这一行不占表演时长，但必须与剧本动作一致。

### 第 6 步：把设计映射进分镜

`beats.yaml` 场景级：

```yaml
conflict_axis: 谁 vs 谁，争夺什么
turning_shot_id: e01-sc01-b3-s2
```

节拍级：

```yaml
conflict_move: pressure   # pressure/counter/turn/reveal/aftermath
```

镜头级：

```yaml
dramatic_function: turn
power_holder: char-id
blocking: 镜头内站位、距离、遮挡、身体朝向
camera_reason: 为什么用这个景别/角度/运镜
```

映射规则：

- `camera_plan.power_shot.beat` 对应节拍，`turning_shot_id` 必须落在该节拍内。
- `turning_shot_id` 镜头的 `shot_size`/`angle`/`focus_char` 必须与 `camera_plan.power_shot` 一致。
- 转折镜头台词总字数 ≤12，或有 `prop_delta`；不能靠角色解释完成翻转。
- 每场至少 2 种景别；≥3 镜至少 1 个非平视；≥4 镜至少 1 个非固定运镜。
- 首镜 `dramatic_function` ∈ {establish, hook, pressure}；末镜 ∈ {turn, reaction, aftermath, cliffhanger}；全集末镜必须是 turn/cliffhanger。
- `camera_reason` 必须提到该镜头实际使用的角度或运镜；不能写“氛围需要”。

---

## 3.6 第 7 步：写场景衔接（S5.6 / C27 + C28）

> 设计依据：`docs/scene-relations-best-practices.md`。
> 一句话：两场之间不是“然后”，而是**因果 + 价值变化 + 观众信息差**在空间、时间、权力和声音上的可见交接。

### 3.6.1 衔接六问（每场第二场起必答）

| # | 问题 | 落到字段 |
|---|------|----------|
| 1 | 上一场结束后，局面停在什么状态？ | `scene_link.from` + `relation_note` 前半 |
| 2 | 本场从这个状态的哪一侧开始？ | `relation_note` 后半 + `space` / `reorient` |
| 3 | 两场是什么关系？ | `relation`（升级/对照/因果/反转/揭示/平行/余波） |
| 4 | 观众怎么从上一场走到本场？ | `time` + `transition` + `match` |
| 5 | 什么东西从上一场穿到本场？ | `bridge`（道具/声音/动作/台词/颜色/形状/位置） |
| 6 | 权力在两场之间如何换手？观众多知道什么？ | `power_shift` + `audience_gain` |

### 3.6.2 `scene_link` 字段（从第二场起，第一场不写）

```yaml
scene_link:
  from: 上一场 scene_id
  relation: escalation        # escalation/contrast/consequence/reversal/reveal/parallel/aftermath
  relation_note: 上一场是什么局面 → 本场落在哪一侧 → 为什么是这种关系（≥12 字）
  space: inside               # same/adjacent/inside/opposite/elsewhere
  time: continuous            # continuous/immediate/later/parallel/flashback
  transition: 硬切             # 硬切/叠化/黑场/跳切/划像
  match: sound_bridge         # hard_cut/match_cut/action_match/eyeline_match/graphic_match/sound_bridge/contrast_cut/cross_cut/smash_cut
  reorient: same_side         # same_side/opposite_side/new_axis
  pov_type: whole_to_part     # C29 视角关系：whole_to_part/same_pov/other_side/parallel
  shared_anchors:             # C29 两场共享客观锚点 ≥2 条（逐字出现在两场描述/道具与提示词）
    - 同一段时间/事件
  pov_delta: 本场视角多看到的具体事实（≥8 字，不能空泛）
  transition_token: Camera cut to  # C31 转场关键词（四词白名单：Cut to / Camera cut to / Shot Switch / Camera switching）
  audio_bridge: continuous        # C31 声音桥：j_cut/l_cut/continuous/none
  bridge: 同时接住上一场尾帧与本场首帧的承接物
  power_shift: 上一场谁在上风 → 本场谁夺走/失去（可见位置变化）
  audience_gain: 观众两场并置后多知道的具体事实（必须含「观众」）
```

### 3.6.3 关系与转场语法对照

| relation | 观众应感到 | 推荐 match | 避免 |
|----------|------------|------------|------|
| escalation | 同一股压力加码、战场深入 | hard_cut / action_match / sound_bridge | 无动机叠化 |
| contrast | 两边相反、互相映照 | contrast_cut / hard_cut / graphic_match / smash_cut | 平滑叠化抹平对立 |
| consequence | 上一场直接导致本场 | hard_cut / action_match | 跳切造成因果断裂 |
| reversal | 权力/认知倒转 | hard_cut / smash_cut / graphic_match | 用台词解释代替画面翻转 |
| reveal | 观众看到此前不知道的事 | hard_cut / sound_bridge / 主观镜头 | 提前泄露 |
| parallel | 两件事同时发生、互相加压 | cross_cut / hard_cut | 缺时间标记 |
| aftermath | 灾难之后的反应与决定 | 叠化 / hard_cut / 空镜 | 直接跳到新目标 |

约束：

- `space=same/inside` → `reorient=same_side`；`space=opposite` → 不得 `same_side`；`space=elsewhere` → `new_axis`。
- `relation=parallel` → `time=parallel`，且 `match` 优先 `cross_cut`。
- `pov_type=whole_to_part` → 本场 `scene_ref` 必须是上一场的子孙节点（场景树，C30-pov-tree）；
  `pov_type=parallel` → `time=parallel`。
- 硬切类匹配（`hard_cut/contrast_cut/smash_cut/cross_cut`）→ `transition=硬切`。
- 短视频默认硬切；`叠化/划像` 只在时间跳跃、回忆、对照或余波时使用，否则 C28 WARN。
- `transition_token` 按 pov_type 推荐映射（C31 白名单）：`whole_to_part→Camera cut to`，
  `same_pov→Cut to`，`other_side→Cut to / Shot Switch`，`parallel→Camera switching`；
  转场词后必须接新场描述（主体/空间/光线一行）。
- `audio_bridge` 枚举 `j_cut/l_cut/continuous/none`；`parallel` 必须声明（推荐 `j_cut`/`continuous`）；
  同地点默认 `continuous`（主音景 bed 逐字贯穿）；`none` 仅用于刻意硬切声音的表达。

### 3.6.4 三层投影（缺一层或多层对不上 = C27/C29 阻断）

1. **卡片层**：`cards.yaml` 的 `scene_link`（完整字段）+ 每场顶层 `pov / pov_level / pov_note`。
2. **分镜层**：`beats.yaml` 场景级 `scene_link`，投影 `from/transition/match/bridge/reorient` + `pov_type/shared_anchors`。
3. **剧本层**：`script.md` 每场在【场接】前加一行【视角】；第二场起【场接】追加「视角关系」段：

```
【视角】视角人物 ｜ 层级（宏观格局/局部点位/中景） ｜ 本场视角多看到什么
【场接】上承：上一场 scene_id + 地点 ｜ 关系：关系类型 + 一句话 ｜ 空间：… ｜ 时间：… ｜ 转场：硬切 ｜ 承接：承接物 ｜ 重定位：… ｜ 权力：… ｜ 视角关系：局部视角/同一视角/对立侧视角/平行视角——一句话
```

每场（含第一场）顶层必须写视角声明：`pov`（视角人物，已有字段）、`pov_level`（macro 全景格局 / micro 局部点位 / medium 中景）、`pov_note`（≥8 字：谁在看、看哪一侧、看什么层级）。

第一场不写 `scene_link`；其 `【场接】` 必须以「开篇：」起头，并交到下一场（写「下一场」或点出下一场地点）。

### 3.6.5 自动创建

```bash
# 只读建议：推导空间/时间/转场/匹配/重定位/承接物，并给出 value 链检查
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/scene_link.py <slug> --episode N

# 安全写入：只补缺失字段，不覆盖已有内容
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/scene_link.py <slug> --episode N --write
```

脚本只推断“可机械判断的部分”；`relation`、`relation_note`、`power_shift` 必须由模型/人确认。

---

## 3.7 场景树与道具关联（C30）

> 事实源：`bible/scenes.yaml` 的 `parent`（场景树）与 `bible/props.yaml`（道具唯一事实源）。
> 构建期：`scripts/relations_tree.py` 只读建议 + 安全写入（环/孤儿/别名冲突直接报错；
> 新场景给候选父节点，新道具给登记与归属候选，由人确认）。

- 场景卡 `scene_ref` 必须命中树节点；
- 卡片 `props`、镜头 `prop_ids`、人物卡 `props_owned` 一律引用 `props.yaml` 的 `id`；
- `props.yaml.owner_scene` 必须位于该场景或其子树；`owner_char` 与人物卡 `props_owned` 双向一致；
- `pov_type=whole_to_part` 依赖场景树做机械校验（本场是上一场的子孙）。

---

## 4. QC 对照表

运行：

```bash
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/validate.py <slug> --stage scene --episode N
```

| 规则 | 拦截内容 |
|------|----------|
| C23-question | `scene_question` 缺失/过短/不是问题 |
| C23-conflict | `conflict` 六项缺失或空话；want==against |
| C23-power | `power_before`/`power_after` 缺失或相同 |
| C23-staging | 站位/走位/距离/权力几何缺失或不具体 |
| C23-carrier | `conflict_carrier` 缺失或无法落到道具/空间 |
| C23-entry-exit | 进场是问候、离场=进场、翻转画面与 turn 不对应 |
| C23-function | `scene_function` 缺失或没有不可逆变化 |
| C23-camera-plan | 景别推进不足、权力镜头平视、主体不在场、理由空泛 |
| C24-conflict-axis | `conflict_axis` 缺失或没有两个对立角色 |
| C24-turning-shot | `turning_shot_id` 不存在/不在转折节拍/与 power_shot 不一致 |
| C24-beat-move | `conflict_move` 缺失或场景缺少 pressure/counter/turn |
| C24-shot-function | `dramatic_function` 缺失或越界 |
| C24-shot-power | `power_holder` 缺失或无法解析 |
| C24-shot-blocking | `blocking` 缺失或不具体 |
| C24-shot-reason | `camera_reason` 缺失或没有提到实际角度/运镜 |
| C24-coverage | 全场景别单一/全平视/全固定 |
| C24-turn-visual | 转折镜头台词过多且无道具流转 |
| C24-entry-exit | 首镜/末镜功能不对 |
| C25-staging-line | 剧本缺 `【调度】` 行或标签不全 |
| C25-scene-carrier | 场景描述没有冲突载体/冲突痕迹 |
| C25-turn-on-page | `turning_image` 没有在剧本场景正文中落地 |
| C25-exit-on-page | 全集末镜没有落在 `exit_image`/`turning_image` |
| C26-geography | `conflict_geography` 缺项/过短/落不到可拍空间 |
| C26-sides | `own_side` 与 `other_side` 相同或不可区分 |
| C26-divider | 分界物落不到门/门槛/通道/柜台/秤盘 |
| C26-depth | 纵深没有同时写出前景与背景 |
| C26-color-split | 只有一种颜色，或没有写出对撞关系 |
| C26-geography-on-page | 卡片场景描述没有落到两侧阵地 |
| C26-both-on-page | 剧本正文没有落到两侧阵地（只写在卡片里） |
| C26-divider-on-page | 分界物没有在场景描述/剧本正文落地 |
| C26-depth-on-page | 场景描述没有写出至少两层纵深 |
| C26-coverage | 视角 <3、缺字段、景别不足、没有同框或同框无效 |
| C27-link | 第二场起缺 `scene_link`、字段缺失、`from` 指错、枚举越界 |
| C27-relation-note | 注没有同时接住上一场与本场（双向 2-gram 重叠 <2），或没体现关系类型 |
| C27-transition | 转场与匹配自洽（硬切类匹配必须硬切；入场转场 = 上一场末镜） |
| C27-reorient | 空间与重定位自洽（同空间同侧、对立空间异侧、另一地点新轴线） |
| C27-bridge | 承接物没有同时接住上一场尾帧/道具与本场首帧/道具 |
| C27-power | 权力换手没有角色、没有变化、含心理词 |
| C27-audience | 观众收益过短或没写「观众」 |
| C27-beats-link | `beats.yaml` 缺投影或与卡片不一致 |
| C27-link-line | 剧本缺 `【场接】`、标签不全、或与卡片对不上 |
| C28-value-chain | 上一场 `value_after` ≠ 本场 `value_before` |
| C28-relation-transition | 平行/对照关系用了不匹配的转场语法 |
| C28-transition-restraint | 叠化/划像没有时间跳跃、回忆或对照理由（WARN） |
| C28-audience-source | 观众收益没有落到本场信息差或转折 |
| C29-pov | 缺 `pov`/`pov_level`/`pov_note`、枚举越界、note 过短 |
| C29-pov-type | `scene_link.pov_type` 缺失或不在枚举 |
| C29-anchor | `shared_anchors` <2，或锚点未同时出现在两场场景描述/道具（双向 2-gram） |
| C29-delta | `pov_delta` 过短、空泛或与本场描述脱节 |
| C29-beats | beats.yaml 缺 `pov_type`/`shared_anchors` 投影或与卡片不一致 |
| C29-script-line | 剧本缺【视角】行或【场接】缺「视角关系」段、与卡片对不上 |
| C30-tree | `parent` 指向不存在、成环、孤儿；场景卡 `scene_ref` 未命中树节点 |
| C30-scene-prop | 卡片 props 未登记 `props.yaml`；`owner_scene` 不在本场景或其子树 |
| C30-char-prop | 人物卡 `props_owned` 与 `props.yaml.owner_char` 双向不一致（`signature` 未登记为 WARN） |
| C30-pov-tree | `pov_type=whole_to_part` 但本场 `scene_ref` 不是上一场的子孙节点 |
| C31-token | `scene_link.transition_token` 不在四词白名单（Cut to / Camera cut to / Shot Switch / Camera switching） |
| C31-audio | `scene_link.audio_bridge` 不在枚举（j_cut / l_cut / continuous / none） |
| C31-parallel | `pov_type=parallel` 但未声明 `audio_bridge`（WARN：交叉剪辑缺声音缝合） |

---

## 5. 下游 AI 短视频怎么用

`prompt.py --mode image` 会读取：

- 卡片 `conflict_geography` / `staging` / `conflict_carrier` / `entry_image` / `turning_image` / `exit_image` → `[冲突地理]` / `[调度]` / `[首帧/翻转帧/尾帧]` 段；
- `camera_plan` → `[镜头意图]` 段；
- `coverage_angles` → 每个视角一条「场景定格空镜」提示词，含同框冲突帧。

`prompt.py --mode video` 会额外读取 `beats.yaml` 的逐镜 `blocking` / `camera_reason` / `dramatic_function` → `[分镜]` 段。

因此写字段时遵守三条：

1. **可拍**：只写摄影机看得见/听得到的东西，不写心理活动。
2. **可执行**：写清楚“谁在哪、离多远、朝哪、挡住什么、镜头怎么动”，不要写“气氛紧张”。
3. **可同框**：同框视角必须前景一侧、背景另一侧；不要把两个词并列当成同框。

---

## 6. 用户决策点

每场做完，向用户展示：

- 本场戏剧问题一句话；
- 冲突合同（want/against/stakes）；
- 空间轴与权力翻转；
- 权力镜头（景别/角度/主体/为什么）；
- 这一场删掉会失去什么。

用户可：确认 / 改写某场 / 换一个冲突载体 / 换一种权力镜头 / 重生成。确认后写入 `cards.yaml`，追加 `decisions.jsonl`，再进入 S6。

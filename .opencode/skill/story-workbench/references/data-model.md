# 数据模型与文件约定

> 给外部系统消费时，先看 `docs/deliverables.md`（交付件分类、集成方式、API 契约、兼容约定）。

## 1. 项目目录

```
projects/<slug>/
├── project.yaml          # 项目配置（init 时创建）
├── decisions.jsonl       # 决策日志，追加式，每行一个 JSON
├── bible/
│   ├── premise.md        # S1 产物：logline + 引擎 + 选择理由
│   ├── characters/*.yaml # S2 产物：一人一卡
│   ├── extras.yaml       # 群演/画外说话人登记表（台词说话人解析用，可选）
│   ├── relations.yaml    # S3 产物：关系边数组
│   ├── scenes.yaml       # 场景锚点库：常市场景的空间/光线/色板（跨集一致性根基）；
│   │                     #   parent 字段构成场景树（整体/局部，C30）
│   ├── props.yaml        # 道具登记表：道具唯一事实源（外观锚点 + 归属，C30）
│   ├── world.md          # 世界规则（S1/S2 间补充）
│   └── voice.md          # 文风与禁用词（S1 时确定）
├── structure/
│   ├── movements.yaml    # S4 产物：五乐章
│   ├── hooks.yaml        # S4 产物：分集钩子表
│   └── threads.yaml      # S4 产物：伏笔账本
├── episodes/eNN/
│   ├── cards.yaml        # S5 产物：场景卡数组
│   ├── script.md         # S6 产物：剧本正文（节拍标题带 `约 X 秒` 时长）
│   ├── beats.yaml        # S6 产物：机器可读节拍/镜头表（时长事实源，QC C13/C14）
│   ├── state.yaml        # S6 产物：集末状态 + 知识状态
│   └── review.yaml       # S7 产物：8 维评审
├── ideation/             # S0 选题池（可丢弃）
│   ├── idea-*.yaml       # 候选卡，恰好一个 selected: true
│   └── research-*.yaml   # 可选调研报告；写了就必须有 claim+source
├── .index/               # 记忆检索索引（memory.py 生成，派生缓存，可删）
├── .snapshots/           # 项目快照（snapshot.py 生成，派生备份，可删）
├── MARKET.md             # 市场档案快照（market.py --write 生成，非事实源）
├── ANALYSIS.md           # 拆稿分析快照（analyze.py --write 生成，非事实源）
├── ANALYTICS.md          # 质量趋势快照（analytics.py --write 生成，非事实源）
├── STATUS.md             # 状态看板快照（status.py --write 生成，非事实源）
├── PROJECT.md            # 项目总览快照（overview.py --write / status.py --write 生成，非事实源）
├── CONTINUITY.md         # 连续性巡检快照（continuity.py --write 生成，非事实源）
└── exports/
```

## 2. 阶段状态判断（读文件即知进度）

| 判据 | 所处阶段 |
|------|----------|
| 无 bible/premise.md | S1 立意 |
| premise.md 有，characters/ 不足 3 份 | S2 人物 |
| characters 齐，relations.yaml 无 | S3 关系 |
| relations 有，structure/hooks.yaml 无 | S4 结构 |
| hooks 有，episodes/e01/cards.yaml 无 | S5 场景卡（从 e01 开始） |
| cards 有，e01/script.md 无 | S6 剧本 |
| script 有，e01/review.yaml 无 | S7 评审 |
| review verdict=approved | 下一集的 S5，或全季完成 |

> 想一次看全季进度、伏笔、人物与评审状态：运行 `scripts/status.py <slug>`（只读汇总，见 `stage-status.md`）。
> 想看跨集是否接得上：运行 `scripts/continuity.py <slug>`（集末状态账本 + K1–K8 巡检，见 `stage-continuity.md`）。
> 需要文件时加 `--write`，生成 `projects/<slug>/STATUS.md` 或 `CONTINUITY.md`；两者只是快照，事实源仍是上面的 YAML/Markdown。

## 3. 核心 Schema（YAML）

### project.yaml

```yaml
slug: dashang-jie
title: 待定
genre: 都市逆袭
platform: 竖屏短剧
episodes: 10            # 首季集数
seconds_per_episode: 90
audience: 25-35 女性
taboos: [过度血腥, 明星影射]
created: 2026-11-03
```

### character.yaml（bible/characters/<id>.yaml）

```yaml
id: lin-wan
name: 林晚
role: protagonist        # protagonist/antagonist/supporting
want: 找到姐姐车祸的真相        # 外在目标
fear: 发现真相会毁掉唯一还在的人 # 内在恐惧
secret: 她三年前隐瞒了一段通话记录
lie: 我只是想查清楚，不为别的   # 对自己撒的谎
wound: 姐姐车祸当晚她没接电话   # 创伤
arc: 从逃避到直面             # 人物弧线一句话
persona: 从逃避到直面的反面…  # 个性：压力下的行为倾向（可执行指令）
appearance: 28 岁偏瘦，眼下发青  # 外表：年龄感、体型、脸与手（可拍）
wardrobe: 旧夹克袖口磨白      # 穿着：标志性穿戴，可随 progressions 变化
signature: 说谎前先摸耳垂     # 特征：习惯动作、身体标记（随身物登记到 props_owned）
props_owned: [earring]        # 随身道具：引用 bible/props.yaml 的 prop_id（与 props.yaml.owner_char 双向一致，C30-char-prop）
aliases: [晚晚]               # 可选：剧本在场行里他的简称/外号
voice_samples:              # 5 句只有他会说的话
  - 我不要解释，我要证据。
  - 你早就知道了，对吧？
voice_rules: [短句, 不用感叹号, 偶尔自嘲]
never_say: [你听我解释]      # 5 句他绝不会说的话（至少 2 句）
progressions:               # NovelCrafter 式：状态随时间变化
  - { at: e01, state: "对顾彦辰半信半疑" }
  - { at: e06, state: "确认顾彦辰在隐瞒" }
visible_from: 1             # 该卡从第几集起对模型可见（防剧透）
version: 1
```

### extras（bible/extras.yaml，群演/画外说话人登记表）

台词说话人必须解析到人物卡或本表（QC C12-speaker）。只登记会说话的次要声音，
不建完整人物卡（无弧线/声音指纹要求），字段保持稳定：

```yaml
extras:
  - { id: zhao-supplier,  name: 老赵,     note: 电话里的鱼货供应商（e03） }
  - { id: tan-supplier,   name: 老谭,     note: 电话里的邻县鱼塘老板（e03） }
  - { id: youxian-clerk,  name: 优鲜店员, note: 优鲜生活店员（e02） }
  - { id: vendor-a,       name: 摊主甲,   note: 群像摊主（e09/e10） }
```

- `name` 即台词冒号前的说话人；电话/画外声音在剧本里写 `老赵（电话）：`，基名匹配。
- 群像若在场行出现且有完整戏份，升级为正式人物卡（如刘婶/阿贵的处理）。

### relation（bible/relations.yaml 数组元素）

```yaml
from: lin-wan
to: gu-yanchen
type: 前恋人/现任对峙
power_diff: gu-yanchen 占优    # 权力差谁占优
dependency: 林晚需要他的资源    # 依赖关系
unsaid: 他三年前就见过姐姐     # 未说出口的话
tension: 每次对话都在试探
flip_episode: 6                # 预计翻脸/反转集（0=未定）
```

### hook（structure/hooks.yaml 数组元素）

```yaml
episode: 3
movement: 2                     # 所属乐章 1-5
question_raised: 姐姐的通话记录里为什么有顾彦辰？
question_left_open: 谁把存储卡拿走了？   # 必填，结尾必须留问题
cliffhanger_type: 揭露          # 揭露/反转/倒计时/闯入 四选一，相邻集不得重复
value_before: 信任
value_after: 怀疑
pinned: false                   # 是否钉死集（付费卡点/中点/一无所有/大结局）
```

### thread（structure/threads.yaml 数组元素）

```yaml
id: t-01
type: 伏笔/悬念
planted_at: 1                   # 埋设集
planned_payoff: 6               # 计划回收集（必须 > planted_at）
status: planted                 # planted/building/paid/dropped
description: 行车记录仪的存储卡
```

### scenes（bible/scenes.yaml 场景锚点库）

跨集画面一致性的根基：每个常市场景定义一次，场景卡用 `scene_ref` 引用，
本场只写差异（时段、特殊布置）。QC 见 C10 v2。

```yaml
scenes:
  - id: fish-stall                 # 锚点 id（scene_ref 引用它）
    name: 老周鱼摊（B7）
    aliases: [老周鱼摊, 老周鱼摊前, 幸福里菜市场 · 老周鱼摊]   # 卡片 location 归一用
    parent: market-street          # 可选：所属更大空间（场景树整体/局部关系，C30；
                                   #   无 parent = 根；root 集合允许多根森林）
    space: 一排白炽灯照案板，电子秤与鱼摊水箱，泡沫箱沿口结水汽…  # 可拍的空间基因
    lighting_anchor: 白炽灯顶光偏硬，暖黄；夜里改单盏台灯      # 固定光源语义
    palette_core: [水泥灰, 暖黄, 泡沫箱白]   # 固定色板：本场 palette 必须全含
    ambience: 水氧机嗡嗡、刀落案板声         # 环境音（提示词声音三件套）
    vertical: 竖屏：案板前景、通道纵深        # 9:16 构图提示
```

场景树约束（C30-tree）：`parent` 必须指向已登记场景；不得成环；别名不得跨节点重复；
场景卡 `scene_ref` 必须命中树节点；`pov_type=whole_to_part` 时本场 `scene_ref`
必须是上一场 `scene_ref` 的子孙节点。

### props（bible/props.yaml，道具登记表）

道具**唯一事实源**：场景卡 props、人物卡随身物、状态流转一律引用这里的 `id`，
不重复登记事实。外观锚点是 AI 防漂移的一部分（逐字进入提示词）。

```yaml
props:
  - id: recording-pen              # 全局唯一（prop_id 引用它）
    name: 录音笔
    aliases: [录音笔, 笔]           # 剧本/卡片名称归一用
    owner_char: lin-wan            # 随身道具归属人物（可空=非随身）
    owner_scene: garage            # 常驻场景锚点 id，必须位于该场景或其子树（可空=流动道具）
    look: 黑色金属笔身，顶端红灯规律微闪   # 外观锚点：主色/材质/形状/固定细节（≥8 字）
```

### scene_card（episodes/eNN/cards.yaml 数组元素）

```yaml
scene_id: e01-sc01
pov: lin-wan                    # 视角人物（既有字段；无人物视角时可写 camera）
pov_level: macro                # 视角层级：macro 全景格局 / micro 局部点位 / medium 中景（C29）
pov_note: 本场谁在看、看哪一侧、看什么层级   # ≥8 字（C29）
location: 地下车库
time: 夜
cast: [lin-wan, gu-yanchen]
scene_ref: garage               # bible/scenes.yaml 锚点 id（C10 v2 必填）
shot_size: 中近景                # 远景/全景/中景/中近景/近景/特写（C10 v2 必填）
camera: 固定                    # 固定/推/拉/摇/移/跟/环绕/手持（C10 v2 必填）
lighting: 冷白灯管顶光，柔        # ≥6 字，含「光」+ 软硬词（C10 v2 必填）
palette: 水泥灰、冷白、暖黄灯影   # ≥4 字，含锚点 palette_core 全部色名（C10 v2 必填）
scene_description: |          # ≥20 字：时间/地点/物件/风格，可拍（C10 必填）
  深夜的地下车库，灯管嗡嗡响，只有她那辆车顶积着灰，
  远处电梯口的指示灯是唯一的暖色。
props:                        # 本场关键物件 ≥1 件（C10 必填）
  - { id: dashcam, name: 行车记录仪, aliases: [记录仪], state: 被拿走, holder: gu-yanchen }
visual_beats:                 # ≥2 条必须被镜头看到的细节（C10 必填，仅场景级视觉参考）
  - 车顶积灰被她擦掉一块，指印清晰
  - 录音笔的红点在副驾一闪一闪

# —— S5.5 场景戏剧化（C23；下游 AI 短视频的导演层）——
scene_question: 她能不能在车被开走前拿到存储卡？   # 本场戏剧问题，不能是陈述句
conflict:                     # 冲突合同
  want: 林晚要拿到行车记录仪里的存储卡
  against: 顾彦辰先到一步，站在车门旁
  stakes: 卡被拿走，姐姐车祸的真相就再也查不到
  tactic: 顾彦辰用寒暄拖住她，挡住车门
  counter_tactic: 林晚假装放弃，暗中把录音笔留在副驾
  escalation: 她拉开车门，卡槽已经空了
power_before: 顾彦辰占上风：他先到、堵住车门，林晚被挡在车外
power_after: 林晚夺回主动：她留下录音笔，拿到下一轮证据
staging:                      # 场面调度
  axis: 车门与副驾之间的门槛
  start_positions: 林晚在车门内侧，顾彦辰在车门框外，两人隔着一道车门
  movement: 顾彦辰向车门贴近半步，林晚退到副驾旁，借关门把录音笔推进缝隙
  distance_curve: 两步 → 一臂 → 车门关上
  power_geometry: 顾彦辰堵住车门出口，林晚被框在车门与座椅之间
conflict_carrier: 副驾夹缝里红灯微闪的录音笔

# —— C26 冲突地理：同一空间里「我方 vs 对立面」的宏观格局 ——
conflict_geography:
  own_side: 车内副驾与林晚的包：暖黄阅读灯、录音笔
  other_side: 车门外的顾彦辰：深灰夹克、车钥匙、电梯口冷白灯
  divider: 车门与门槛
  depth: 前景副驾夹缝与录音笔 → 中景车门与两人的手 → 背景电梯口冷白灯
  color_split: 暖黄 vs 冷白，在车门缝处对撞

# —— C26 多角度覆盖：≥3 个机位，至少 1 个同框 ——
coverage_angles:
  - id: e01-sc01-ca1
    viewpoint: 车内副驾朝车门外（从内向外）
    shot_size: 全景
    foreground: 副驾夹缝与录音笔红灯
    background: 车门外的顾彦辰与电梯口
    shows_both: true
    task: 让车内的暖黄证据被车门外的冷白与顾彦辰压住
  - id: e01-sc01-ca2
    viewpoint: 车门外朝车内（从外向内反打）
    shot_size: 全景
    foreground: 顾彦辰的手与车钥匙
    background: 副驾座椅与林晚的包
    shows_both: true
    task: 反打顾彦辰视角，让观众看见他堵住车门
  - id: e01-sc01-ca3
    viewpoint: 车门缝俯拍
    shot_size: 特写
    foreground: 车门缝与录音笔红灯
    background: 两人的手与车门框
    shows_both: true
    task: 把证据与阻挡压在同一条门缝上

entry_image: 林晚一把按灭车钥匙红灯，车灯闪烁          # 晚进：跳过寒暄
exit_image: 录音笔红灯在副驾夹缝里规律微闪               # 早出：落在结果
turning_image: 林晚借关车门把录音笔推进副驾夹缝           # 与 turn 对应
scene_function: 删掉这场，观众就看不到她第一次留下反制证据，后面的倒计时失去起点
camera_plan:                  # 镜头修辞
  strategy: 先用车门两侧的正反打交代权力，再推近门缝让证据成为落点
  progression: [全景, 中景, 近景, 特写]
  power_shot:
    beat: 3
    shot_size: 特写
    angle: 俯拍
    subject: lin-wan
    why: 俯拍把林晚藏录音笔的手压到画面低处，让观众替她屏住呼吸
  angle_logic: 前半平视正反打交代车门两侧，结尾俯拍压住藏证据的手

estimated_seconds: 40         # 本场时长 = script.md 该场 Σ「约 X 秒」= beats.yaml Σ duration_sec（QC C13-scene-sum，全集 Σ = seconds_per_episode ±2%）
objective: 林晚要拿到行车记录仪   # 本场目标
obstacle: 顾彦辰先到一步，且知道她在找什么
value_before: 被动/被控制
value_after: 主动/掌握筹码       # 必须 != value_before
must_happen:
  - 林晚发现存储卡已经被拿走
  - 她说出"你早就知道"的试探
must_not_happen:
  - 不能揭露顾彦辰是幕后的人
  - 不能发生肢体冲突
information_delta:              # 信息差：谁知道什么
  lin-wan: 确认顾彦辰在隐瞒
  gu-yanchen: 知道林晚开始怀疑
  audience: 看到顾彦辰口袋里的卡
  hidden: 顾彦辰的真实身份       # 观众和角色都不知道的
turn: 林晚假装放弃，却在车上留下录音笔
cliffhanger_type: 揭露          # 仅该集最后一场必填
```

#### scene_link（`scene_card` 子结构，第二场起必填，C27/C28）

第一场不写。字段枚举与关系/转场映射见 `references/stage-scene-design.md` 3.6 节：

```yaml
scene_link:
  from: e01-sc01                 # 上一场 scene_id
  relation: escalation           # escalation/contrast/consequence/reversal/reveal/parallel/aftermath
  relation_note: 上一场什么局面 → 本场落在哪一侧 → 为什么是这种关系（≥12 字）
  space: inside                  # same/adjacent/inside/opposite/elsewhere
  time: continuous               # continuous/immediate/later/parallel/flashback
  transition: 硬切                # 硬切/叠化/黑场/跳切/划像
  match: sound_bridge            # hard_cut/match_cut/action_match/eyeline_match/graphic_match/sound_bridge/contrast_cut/cross_cut/smash_cut
  reorient: same_side            # same_side/opposite_side/new_axis
  pov_type: whole_to_part        # C29：whole_to_part（本场是上一场的局部视角）/same_pov/other_side/parallel
  shared_anchors:                # C29：两场共享的客观锚点 ≥2 条，逐字出现在两场描述/道具与提示词
    - 同一段时间/事件
    - 包含关系/同一道具/同一权力状态
  pov_delta: 本场视角多看到的具体事实（≥8 字，不能空泛）
  transition_token: Camera cut to  # C31：转场关键词（四词白名单：Cut to / Camera cut to / Shot Switch / Camera switching；
                                   #   由 pov_type 推荐映射，直接进入提示词与整段多镜头语法）
  audio_bridge: continuous        # C31：声音桥（j_cut 下场声音先入 / l_cut 本场声音延续 /
                                  #   continuous 主音景无缝延续 / none 刻意硬切声音）
  bridge: 承上启下的道具/声音/动作（同时接住上一场尾帧与本场首帧）
  power_shift: 上一场谁在上风 → 本场谁夺走/失去（可见位置变化）
  audience_gain: 观众两场并置后多知道的具体事实（必须含「观众」）
```

约束：

- `value_before` 必须等于上一场 `value_after`（C28-value-chain）。
- 硬切类 `match`（`hard_cut/contrast_cut/smash_cut/cross_cut`）→ `transition: 硬切`。
- `space=same/inside → reorient=same_side`；`space=opposite` 不得 `same_side`；`space=elsewhere → new_axis`。
- `relation=parallel → time=parallel`，`match` 优先 `cross_cut`。
- `pov_type=whole_to_part → scene_ref` 必须是上一场的子孙节点（C30-pov-tree）；`pov_type=parallel → time=parallel`。
- `transition_token` 按 pov_type 推荐映射：`whole_to_part→Camera cut to`，`same_pov→Cut to`，
  `other_side→Cut to / Shot Switch`，`parallel→Camera switching`（C31 白名单；转场词后必须描述新场景）。
- `audio_bridge`：`parallel` 必须声明（推荐 `j_cut`/`continuous`，交叉剪辑靠同一条 bed 缝合，C31-WARN）；
  对照/对立剪辑可选 `none`（刻意硬切声音是表达）；同地点默认 `continuous`。
- `beats.yaml` 场景级投影 `from/transition/match/bridge/reorient` + `pov_type/shared_anchors`（C29）；
  `transition_token`/`audio_bridge` 由下游直接读卡片。

### beats（episodes/eNN/beats.yaml，S6 机器可读节拍/镜头表）

时长与切点的**事实源**，下游按它直接建 beat/shot，不再从散文猜镜头、猜时长。
完整格式与镜头规则见 stage-script.md「镜头表」一节；字段速查：

```yaml
episode: 1
target_seconds: 90                     # = project.yaml seconds_per_episode
scenes:
  - scene_id: e01-sc01                 # 与 cards.yaml 一致
    estimated_seconds: 40              # = Σ beats.duration_sec = 卡片 estimated_seconds
    scene_ref: market-gate             # 场景锚点（同卡片）
    screen_direction: 宣传车从右向左驶过门口   # 画面方向（跨镜一致性）
    eyeline: 老周盯着段志远递卡的手            # 视线方向
    conflict_axis: 老周 vs 优鲜的开业人流，争夺市场大门口的主顾  # C24
    turning_shot_id: e01-sc01-b3-s2            # 权力翻转落在哪个镜头
    scene_link:                                # C27/C29 投影（第二场起；第一场不写）
      from: e01-sc01
      transition: 硬切
      match: sound_bridge
      bridge: 承上启下的道具/声音/动作
      reorient: same_side
      pov_type: whole_to_part                  # C29 投影
      shared_anchors: [同一段时间, 同一事件]      # C29 投影，与卡片逐字一致
    start_state: { fish-tank: 水面漂着鞭炮纸屑 }  # 道具状态起
    end_state:   { scale: 秤盘上压着优鲜会员卡 }  # 道具状态止（与 state.yaml 流转衔接）
    beats:
      - beat_id: e01-sc01-b2           # 全局唯一：场景id-bN
        marker: 冲突升级                # = script.md 节拍名（QC C13-beats-sync）
        beat_type: conflict             # hook/setup/conflict/turn/payoff
        conflict_move: pressure         # C24：pressure/counter/turn/reveal/aftermath
        duration_sec: 20                # = 标题「约 20 秒」
        action: 黄会长攥着紫砂壶挤过来，转着壶盖。
        shots:                          # 每镜 4–10 秒，Σ = duration_sec
          - shot_id: e01-sc01-b2-s1
            duration_sec: 6
            shot_size: 全景              # 枚举：大远景/远景/全景/中景/中近景/近景/特写/大特写
            camera_motion: 摇            # 枚举：固定/推/拉/摇/移/跟/环绕/手持
            angle: 平视                  # 枚举：平视/俯拍/仰拍/过肩/主观
            focus_char: huang-guoping    # 主焦点角色 ID
            action: 黄会长攥着紫砂壶挤过来，转着壶盖。
            transition: 硬切             # 枚举：硬切/叠化/黑场/跳切
            dramatic_function: pressure   # C24：establish/hook/pressure/counter/reveal/turn/reaction/aftermath/cliffhanger
            power_holder: huang-guoping   # 本镜头谁占上风；群像/环境用 ensemble/environment
            blocking: 黄会长从通道外侧向内挤半步，老周在柜台内侧不动  # 镜头内站位/遮挡/朝向
            camera_reason: 平移中景把两人框在同一空间轴上，交代谁在逼近、谁在守位  # 必须提到实际角度/运镜
            sound: { sfx: 水花声, ambience: 喇叭声 } # 音效与环境音
            dialogue:
              - { speaker: 黄会长, text: 锣鼓敲到案板上了，这势头……, delivery: 压低声音，试探, pause_sec: 0.5 }
            prop_ids: [scale]           # 镜头级连续性（可选）
            costume_ids: [zhou-liping]  # 即角色 id（服装版本走 wardrobe progressions）
            segment: { index: 1, total: 2, continuation: true }   # >10s 续拍分段（可选）
            prop_delta: { prop_id: scale, from: "0.00", to: "压上卡" } # 道具状态变更（可选）
```

约束（QC C13/C14）：beat/dialogue 与 script.md 逐条一致；镜头 4–10 秒且求和 = 节拍；
`beat_id`/`shot_id` 全局唯一；场景 `estimated_seconds` = Σ 节拍 = 卡片值。

### state（episodes/eNN/state.yaml）

```yaml
characters:
  lin-wan:
    location: 车内
    injured: false
    holds: [录音笔]
    relationship_changes: ["与顾彦辰信任 → 怀疑"]
    knows:                      # 生成对白时只注入这三项
      - 顾彦辰今晚出现在车库
      - 行车记录仪被人动过
    believes:
      - 顾彦辰在替别人做事
    suspects:
      - 顾彦辰和姐姐的死有关
    must_not_know:              # 硬约束，写进演员提示
      - 顾彦辰的真实身份
      - 存储卡在他口袋里
props:
  dashcam: { status: 被拿走, holder: gu-yanchen }
open_threads: [t-01]            # 本集结束时未回收的伏笔
```

### review（episodes/eNN/review.yaml）

```yaml
round: 1
scores:                          # 每项 1-5，必须附 evidence
  hook: { score: 4, evidence: "开场 3 秒婚礼现场冲突" }
  causality: { score: 5, evidence: "因为存储卡缺失，所以她试探顾彦辰" }
  character_consistency: { score: 4, evidence: "…" }
  voice_distinctness: { score: 4, evidence: "…" }
  value_shift: { score: 5, evidence: "被动 → 掌握筹码" }
  information_management: { score: 3, evidence: "第 3 段台词疑似泄底" }
  emotional_payoff: { score: 4, evidence: "…" }
  originality: { score: 4, evidence: "…" }
issues:
  - code: info-leak
    severity: warning            # blocker/warning
    evidence: "台词直接说出了顾彦辰的身份"
    location: script.md#L42
verdict: needs_revision          # needs_revision/approved
total: 33
```

## 4. 决策日志（decisions.jsonl，每行一个 JSON）

```json
{"ts":"2026-11-03T12:00:00Z","stage":"premise","action":"select","chosen":"dashang-logline-03","alternatives":["…"],"reason":"引擎能自产 30 个转折","persona":"爽感派","model":"agent"}
```

action 取值：`select`（选中）/ `revise`（修改后选中）/ `regenerate`（重生成）/ `reject`（否决）/ `approve`（批准进下一阶段）/ `force_pass`（带理由强放行）。

**后续阶段生成时必须读取决策日志，尊重已有选择，不推翻。**

## 5. 可见性规则（防剧透）

1. `visible_from`：设定/人物卡从指定集起才可注入上下文，之前完全不给模型看。
2. `must_not_know`：角色知识硬约束，写进演员层提示。
3. `hidden`（information_delta）：仅评审和导演层可见，演员层不可见。
4. 伏笔 `planned_payoff` 之前，回收相关细节不进任何生成上下文。

## 6. 版本约定

- 产物不可变：修改 = 生成 v2，YAML 里 `version` 字段 +1，旧内容记入 decisions.jsonl 的 reason。
- state.yaml 每集一份，不覆盖历史。

## 上游交付字段（additive，2026-12-02）

> 对应 `docs/upstream-story-requirements.md` 与 `--stage upstream`。
> 全部为增量字段；旧字段继续有效（回退规则见 `docs/qc-upstream-mapping.md`）。

### episode 级

```yaml
model_policy:            # 可回退 project.yaml 同名配置
  native_audio: true     # 所有声音由视频模型原生生成
  vo_count: 0            # 禁止外挂 TTS/VO
  language: zh-CN
```

### scene 级新增

```yaml
anchor: 固定空间锚点           # 同场对话镜共享（如门框/柜台边缘）
lighting: 冷白顶光，柔          # 与 cards.yaml lighting 一致
scene_lock:
  master_ref: <scene_ref>#master   # 16:9 场景母图引用
  camera_axis: 机位方向说明
  light_direction: 主光方向
```

### beat 级新增

```yaml
purpose: action | reveal | reaction | explain   # 每集 explain ≤1，禁止连续两拍 explain
```

### shot 级新增

```yaml
face_ratio: 0.5                  # 对话镜必填，0.4–0.6
anchor: 固定空间锚点              # 可继承 scene.anchor
axis_side: left | right          # 对话镜必填；相邻对话镜相反，越轴写 reorient_reason
eyeline: 本镜视线关系             # 可继承 scene.eyeline
references:                      # CU/ECU 必填
  - { role: portrait, ref: "<char_id>#portrait" }
  - { role: face_crop, ref: "<char_id>#face" }
ots:                             # angle=过肩 时必填
  foreground: 前景是谁
  background: 后景是谁
  speaker: 谁在说
  listener: 谁在听
audio:                           # 可回退旧字段 sound
  sfx: 音效
  ambience: 环境音
prop_delta:                      # 支持单个 dict 或 list
  prop_id: <id>
  start: 镜初状态
  end: 镜末状态
```

### dialogue 级新增

```yaml
language: zh-CN                  # 缺省视为 zh-CN
offscreen: false                 # 画外/电话必须 true
```

### character 级新增

```yaml
immutable_description: 不可变外貌   # 可回退 appearance
costume_id: <costume-id>           # 本集服装 id
voice_id: <voice-id>               # 音色 id
portrait_ref: "<char_id>#portrait" # 可选，CU/ECU 脸部锚点
```

### card.information_delta 新增

```yaml
information_delta:
  audience: 观众看到的关键信息
  visualized_in: [<shot_id>]       # 关键信息必须有对应画面
```

### 约束

- 上述字段全部参与 `--stage upstream`；旧集在 `--stage all` 只聚合 WARN。
- 交付包（`exports/eNN/delivery/`）为可选：存在时校验 26/28，不存在只 WARN。
- 字段值禁止写具体剧情硬编码；由项目事实源提供。

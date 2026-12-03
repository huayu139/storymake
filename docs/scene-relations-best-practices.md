# 场景关系与场景衔接：业界最佳实践与平台落地

> 本文回答一个问题：**两场戏之间除了“然后呢”，还应该有什么关系？**
> 结论先放前面：场景关系不是转场特效，而是**因果链 + 价值变化 + 观众信息差**在空间、时间、权力和声音上的可见交接。
> 本文只讨论抽象方法，不含任何具体故事内容；具体字段与硬闸门见 `references/stage-scene-design.md` 与 `scripts/validate.py` 的 C27/C28。

---

## 1. 业界共识：场景是什么

| 来源 | 核心定义 | 对本平台的启示 |
|------|----------|----------------|
| Jim Mercurio《Craft of Scene Writing》（经 StudioBinder 转述） | 场景是“由时间与空间统一、包含单一动作、并以变化收束”的故事小单位；变化同时发生在故事和人物上 | 每场戏必须有 `value_before → value_after`，没有变化就是废戏 |
| Dwight V. Swain《Techniques of the Selling Writer》 | 场景 = 目标（goal）→ 冲突（conflict）→ 灾难（disaster）；续场（sequel）= 反应（reaction）→ 两难（dilemma）→ 决定（decision），续场把上一场的灾难翻译成下一场的目�标 | 两场之间要么是“灾难→新目标”，要么是“反应→两难→决定”；不能只是地点换了 |
| Scripta《Scene Transitions》 | 转场控制节奏、建立连接、维持动能、管理时空；最好的转场由前一场的结尾自然引出后一场的开头 | 衔接不是贴标签，而是让上一场的结尾“欠下”下一场的开头 |
| Story2Board《Scene Transitions for Storyboards》 | 每个转场都在回答一个关系问题：直接连续、闭合、比较、图形/概念桥、冲击、声音先行、平行 | 先写“观众该感到什么关系”，再选转场名称 |
| Celtx《How to Write Scene Transitions》 | CUT TO 最常用于突出对照；DISSOLVE 表示时间/情绪过渡；MATCH CUT 用相似视觉连接；转场不可滥用 | 短视频默认硬切；叠化/划像必须有明确理由 |
| Wikipedia《Scene and sequel》 | 每场戏都应是对前一场的回应；前一场的结尾触发后一场的开头；场景推进、续场消化 | 场景链必须是“因为/但是”，不能是“然后……然后……” |
| StudioBinder《How to Write a Scene》 | 场景像一部短片：建立 → 催化 → 上升 → 高潮 → 余味；场景还要承担情节功能 | 场景内部有节拍，场景之间也要有“余味/钩子”交接 |

---

## 2. 六条可执行原则

### 原则 1：场景链是因果链，不是地点清单

- 上一场的 **value_after** 必须是下一场的 **value_before**。
- 上一场的 **turn / exit_image** 必须“欠下”下一场的 **entry_image / scene_question**。
- 自检句式：**因为上一场发生了 X，所以本场必须做 Y；但是 Z 挡在路上。**
- 反例：上一场在门口吵架，下一场在鱼摊聊天——只有“然后”，没有“因为/但是”。

### 原则 2：先定关系，再选转场

转场不是装饰，而是关系注脚。先回答“两场之间是什么关系”，再决定怎么切：

| 关系 | 观众应感到 | 常用转场/匹配 | 不应出现 |
|------|------------|----------------|----------|
| 升级 escalation | 同一股压力加码、战场深入 | 硬切、动作匹配、声桥 | 无动机的叠化 |
| 对照 contrast | 两边相反、互相映照 | 对立剪辑、硬切、图形匹配 | 平滑叠化把对立抹平 |
| 因果 consequence | 上一场直接导致本场 | 硬切、动作匹配、道具承接 | 跳切造成因果断裂 |
| 反转 reversal | 权力/认知倒转 | 硬切、冲击剪辑、图形匹配 | 用解释性台词代替画面翻转 |
| 揭示 reveal | 观众看到此前不知道的事 | 硬切、声桥、主观镜头 | 提前泄露秘密 |
| 平行 parallel | 两件事同时发生、互相加压 | 交叉剪辑、硬切 | 时间标记缺失 |
| 余波 aftermath | 灾难之后的反应与决定 | 叠化、硬切、空镜 | 直接跳到下一场目标 |

### 原则 3：承接物必须同时接住两边

- 承接物可以是**道具、声音、动作、台词、颜色、形状、位置**。
- 它必须同时出现在：上一场的 `exit_image / props / scene_description`，以及本场的 `entry_image / props / scene_description`。
- 只写“镜头一转”“与此同时”不算承接；观众要能看见同一个东西从上一场穿到本场。
- 好的承接物会**改变意义**：同一张纸，上一场是证据，本场是陷阱。

### 原则 4：空间与时间是关系的一部分

- 同空间/相邻空间/深入内侧/对立空间/另一地点，决定观众如何重定位。
- 紧接/随即/稍后/同时/闪回，决定观众如何理解因果与压力。
- 同侧/异侧/新轴线，决定观众是否还站在原来的阵营。
- 空间切换必须让观众一眼分清“我方/对立面/分界线”，否则同框是假的。

### 原则 5：观众信息差决定转场的悬念或惊讶

- 切之前观众知道什么？切之后多知道什么？
- 观众比角色多知道 → 悬念；观众和角色一起不知道 → 惊讶。
- `audience_gain` 必须写出**具体多知道的事实**，不能写“更有张力”。

### 原则 6：晚进早出，但不要切掉因果

- 进场跳过寒暄，离场落在结果/悬念。
- 但不能为了快而切掉“上一场如何导致本场”的那一步；切得太早会让观众迷失，切得太晚会稀释余味。
- 短视频节奏下，默认硬切；叠化/划像只在时间跳跃、回忆、对照或余波时使用。

---

## 3. 常见反模式（QC 应拦截）

| 反模式 | 表现 | 平台对应 |
|--------|------|----------|
| 任意跳转 | 两场之间没有因果、对照、主题或情绪连接 | `relation_note` 接不住上一场/本场 DNA |
| 转场炫技 | 每场都叠化/划像/环绕，节奏被拖慢 | `C28-transition-restraint` |
| 关系与语法打架 | 平行叙事却用普通硬切且无交叉；对照关系却用叠化抹平 | `C28-relation-transition` |
| 价值链断裂 | 上一场结束时“不安”，本场开始时“团结” | `C28-value-chain` |
| 承接物造假 | 只在注里写“承接”，画面里找不到同一个东西 | `C27-bridge` 双向 2-gram 校验 |
| 观众收益空泛 | “观众会觉得很紧张” | `C28-audience-source` |
| 时间逻辑缺失 | 上一场清晨、本场深夜，却不给时间标记 | `C27-link` 的 `time` 枚举 |
| 切太早/太晚 | 情绪未落地就切，或结果已说完还拖 | 人工评审 + 删戏测试 |

---

## 4. 平台落地：C27 + C28

### 4.1 数据结构（`cards.yaml` 的 `scene_link`）

从第二场起，每场必须写一份 `scene_link`，回答六个问题：

```yaml
scene_link:
  from: 上一场 scene_id            # 接谁
  relation: escalation             # 什么关系（升级/对照/因果/反转/揭示/平行/余波）
  relation_note: …                 # 上一场什么局面 → 本场落到哪一侧 → 为什么是这种关系
  space: inside                    # 同空间/相邻/深入内侧/对立/另一地点
  time: continuous                 # 紧接/随即/稍后/同时/闪回
  transition: 硬切                  # 硬切/叠化/黑场/跳切/划像
  match: sound_bridge              # 硬切/匹配/动作/视线/图形/声桥/对立/交叉/冲击
  reorient: same_side              # 同侧/异侧/新轴线
  bridge: …                        # 同时接住上一场尾帧与本场首帧的承接物
  power_shift: …                   # 谁在上风 → 谁夺走/失去（可见位置变化）
  audience_gain: 观众…             # 两场并置后观众多知道的具体事实
```

### 4.2 三层投影

同一份衔接信息必须同时存在于：

1. **卡片层** `cards.yaml`：`scene_link`，供设计/评审/提示词使用；
2. **分镜层** `beats.yaml`：场景级 `scene_link` 投影 `from/transition/match/bridge/reorient`，供剪辑/AI 视频使用；
3. **剧本层** `script.md`：第二场起的 `【场接】` 行，供导演/演员/拍摄稿使用：
   `上承｜关系｜空间｜时间｜转场｜承接｜重定位｜权力`。

三层缺一层，或多层对不上，C27 直接阻断。

### 4.3 自动创建

`scripts/scene_link.py` 提供**只读建议**与**安全写入**：

```bash
# 只打印建议，不改文件（默认）
python .opencode/skill/story-workbench/scripts/scene_link.py <slug> --episode N

# 把缺失的 scene_link / beats 投影 / 【场接】行写入文件
python .opencode/skill/story-workbench/scripts/scene_link.py <slug> --episode N --write
```

自动创建只做“可推断的部分”：空间/时间/转场/匹配/重定位、价值链、承接物、观众收益。
`relation`、`relation_note`、`power_shift` 由模型基于场景卡生成，**必须由人确认**；脚本只给候选，不替代创作判断。

### 4.4 QC 硬闸门

```bash
python .opencode/skill/story-workbench/scripts/validate.py <slug> --stage scene --episode N
```

| 规则 | 拦截内容 |
|------|----------|
| C27-link | 缺 `scene_link`、字段缺失、`from` 指错、枚举越界 |
| C27-relation-note | 注没有接住上一场/本场（双向 2-gram 重叠 <2），或没体现关系类型 |
| C27-transition | 转场与匹配自洽（硬切类匹配必须硬切） |
| C27-reorient | 空间与重定位自洽（同空间同侧、对立空间异侧、另一地点新轴线） |
| C27-bridge | 承接物没有同时接住上一场尾帧/道具与本场首帧/道具 |
| C27-power | 权力换手没有角色、没有变化、含心理词 |
| C27-audience | 观众收益过短或没写“观众” |
| C27-beats-link | `beats.yaml` 缺投影或与卡片不一致 |
| C27-link-line | 剧本缺 `【场接】` 或标签不全、与卡片对不上 |
| C28-value-chain | 上一场 `value_after` ≠ 本场 `value_before` |
| C28-relation-transition | 平行/对照关系用了不匹配的转场语法 |
| C28-transition-restraint | 叠化/划像没有时间跳跃、回忆或对照理由（WARN） |
| C28-audience-source | 观众收益没有落到本场信息差或转折 |

---

## 5. 场景视角关系：同一事件的多个视角（split-POV）

> 本文前面四章回答"两场如何**顺承**"；本章回答"两场如何**互为视角**"。
> 一句话：视角关系场不是两个故事，而是 **视角 A 的版本 + 视角 B 的版本 + 观众合成的第三版本**；
> 写作时必须拆清两类信息——**共享客观事实（锚点）**与**视角差异（delta）**，AI 视频生成才能既不漂移又不失真。

### 5.1 业界共识

| 来源 | 核心做法 | 对本平台的启示 |
|------|----------|----------------|
| 黑泽明《罗生门》 | 同一事件多个主观重述，互相矛盾 | 每个版本对叙述者必须"情感必然"；矛盾本身就是人物刻画 |
| 《The Affair》双段叙事 | 每集分两段，同一时段换 POV 重放，细节（穿着、停顿、光线）随视角改变 | 差异要落在**可见细节**上，不能只写"换个角度看" |
| The Orchard Project《Split-POV 四型》 | **镜像**（分歧记忆）/ **时钟**（分歧时间线）/ **平行**（两线相撞）/ **反转**（第二视角重写前半意义） | 视角类型决定转场语法与信息差设计 |
| Eric Heisserer（《降临》）转场自检 | 删掉场景标题行，检查两场是否靠视觉/声音/物件真正咬合 | 视角切换场尤其需要硬承接物，否则观众迷失 |
| Cowgill《The Art of Plotting》 | 场景链只有"因为/但是"，没有"然后" | 视角场也必须推进因果链，不能为炫技而重述 |
| Scene card checklist | 每场写清 POV character / goal / obstacle / turning point | 每场必须有视角声明，第一场也不例外 |

### 5.2 四种视角关系类型（`pov_type`）

| pov_type | 含义 | 观众应感到 | 硬性要求 | 推荐 match |
|----------|------|------------|----------|------------|
| `whole_to_part` | 本场是上一场的**局部视角**：同一事件从全景落到其中一个点位 | "原来刚才那条街上的事，就发生在这里" | 本场 `scene_ref` 必须是上一场 `scene_ref` 的**子孙节点**（场景树，见第 7 章）；时间紧接或稍后 | 硬切 / 推近 / 图形匹配 |
| `same_pov` | 同一视角人物顺延进入下一场 | 跟着同一个人走 | 视角人物不变或同行；价值链连续 | 硬切 / 动作匹配 |
| `other_side` | 换到**对立面**（或另一阵营）的视角重看同一事件/同一局面 | "对面原来是这样看的" | 双方锚点共享，`pov_delta` 必须写对立面多知道/多看到什么 | 硬切 / 对立剪辑 / 图形匹配 |
| `parallel` | 同时发生的独立视角，互相加压 | 两件事同时在走 | `time=parallel`，交叉剪辑，双方各有明确钩子 | cross_cut |

### 5.3 锚点-差异模型（写视角场的核心方法）

每个视角关系场必须同时交出两份清单：

1. **共享锚点 `shared_anchors`（≥2 条）**：两场共有的客观事实——同一段时间、同一事件、包含关系（局部在整体之内）、同一批道具、同一权力状态。锚点必须**逐字**出现在两场的场景描述/道具清单里，并逐字进入 AI 生成提示词（一致性锁，见第 6 章）。
2. **视角差异 `pov_delta`（本场专属）**：本场视角**多看到**或**多知道**的具体事实——新的细节、新的人物、新的信息。必须写"看到什么"，不能写"更紧张/更细腻"这类空泛词。

自检句式：**两场共享 X（锚点），但从本场视角多看到 Y（差异）；所以观众现在知道 Z。**

反模式：
- 只重述不推进——pov_delta 为空，观众看了两遍同样的事（C29-delta 拦截）；
- 锚点漂移——两场说同一事件，但时间/道具/人物状态对不上（C29-anchor 拦截）；
- 假视角——声称局部视角，实际空间与上一场毫无包含关系（C30-tree 联动拦截）。

### 5.4 数据结构

**每场（含第一场）卡片顶层新增视角声明（`pov: <人物id>` 为既有字段，此处扩展）：**

```yaml
pov: zhou-liping          # 视角人物 id（既有字段；无人物视角时可写 camera）
pov_level: macro          # 新增：macro 全景格局 / micro 局部点位 / medium 中景
pov_note: 新增：本场谁在看、看哪一侧、看什么层级（≥8 字）
```

**`scene_link`（第二场起）新增三个字段：**

```yaml
scene_link:
  pov_type: whole_to_part   # whole_to_part/same_pov/other_side/parallel
  shared_anchors:           # 两场共享的客观锚点，≥2 条，逐字可复用
    - 同一段时间/事件
    - 包含关系/同一道具/同一权力状态
  pov_delta: 本场视角多看到的具体事实（≥8 字）
```

### 5.5 三层投影

视角信息与 scene_link 一样三层同步，缺一层即 C29 阻断：

1. **卡片层**：`pov` + `scene_link.pov_type / shared_anchors / pov_delta`；
2. **分镜层**：`beats.yaml` 场景级投影 `pov_type` 与 `shared_anchors`；
3. **剧本层**：每场在【场接】前新增一行 `【视角】`；第二场起的【场接】追加「视角关系：」段：
   `【视角】谁 ｜ 层级 ｜ 本场多看到什么`、`【场接】… ｜ 视角关系：局部视角——…`。

### 5.6 QC（C29）

| 规则 | 拦截内容 |
|------|----------|
| C29-pov | 缺 `pov` 声明、字段缺失、枚举越界 |
| C29-pov-type | `pov_type` 缺失或不在枚举 |
| C29-anchor | `shared_anchors` <2，或锚点未同时出现在两场场景描述/道具（双向 2-gram 校验） |
| C29-delta | `pov_delta` 过短、空泛（无具体事实）或与本场描述脱节 |
| C29-beats | beats.yaml 缺 `pov_type`/`shared_anchors` 投影或对不上 |
| C29-script-line | 剧本缺【视角】行、【场接】缺「视角关系」段或与卡片对不上 |
| C28 扩展 | `whole_to_part` 用了无动机叠化/划像 |

### 5.7 转场语法：把关系写成模型能执行的关键词

> 业界共识（Seedance 2.0 多镜头指南）：转场关键词是多镜头提示词的骨架，模型对不同关键词有**分级行为**；
> 「描述两场的关系」最终要落到**一个可执行的转场词**上，AI 生成才知道切的方式与节奏。

| 关键词（`transition_token`） | 模型行为 | 适用的视角关系 |
|------------------------------|----------|----------------|
| `Cut to` | 硬切，快节奏、戏剧性揭示 | `same_pov` 顺延、`other_side` 对立揭示 |
| `Camera cut to` | 明确的机位重摆 | `whole_to_part` 落点位（机位显式迁移） |
| `Shot Switch` | 带视觉桥的转场 | 叙事性视角切换（共享锚点作视觉桥） |
| `Camera switching` | 渐进式视角变化 | 多角度覆盖、`parallel` 交叉前的铺垫 |

规则：

1. **关系 → 转场词映射**：第二场起 `scene_link.transition_token` 必须取自上表四词（C31 白名单）；
   视角关系类型决定推荐词（`whole_to_part`→`Camera cut to`，`same_pov`→`Cut to`，`other_side`→`Cut to`/`Shot Switch`，`parallel`→`Camera switching`）。
2. **转场词后必须描述新场景**——业界反模式：只写 "Cut to" 不写切到了什么，模型缺上下文（规则：转场词 + 新场主体/空间/光线一行）。
3. 转场词进入【场接】段与提示词（`scene_link.py` 投影），关系不再只停留在中文描述。

---

## 6. AI 短视频跨场景防漂移

> 剧本写完只是起点；AI 视频模型**每次生成都重新采样**，跨镜头的身份、服装、空间、道具、光线都会漂移。
> 本章把业界防漂移实践收敛为平台规则：**锚点固定、差异放行、逐字复用、帧间交接**。
> 落地：`prompt.py` 输出的「一致性锁」块；锚点取材：场景锚点库 + 人物四件套 + `props.yaml` 外观锚点 + `shared_anchors`。

### 6.1 业界共识

| 来源 | 核心做法 |
|------|----------|
| ReelDouble《Consistent Characters》 | 三层控制：参考图定身份 + **逐字冻结的身份段落**（每镜复制粘贴，禁止改写）+ 首尾帧控制（模型填中间，两端不给它发挥空间） |
| Infiknit《Storyboard → Consistent AI Video》 | 每个面板拆成 **连续性锚点**（身份/服装/屏幕方向/出场帧）与 **呈现**（裁切/背景/镜头感）两张清单；只继承"已验收"的帧 |
| Seedance 2.0《Storyboard Guide》 | 提示词骨架固定（景别/机位/主体/动作/环境/光线/风格/情绪/**连续性注记**）；填不出 continuity note 的镜头就是没接上 |
| Seedance 2.0《CRAFTS 框架》 | Context/Reference/Action/Framing/Timeline/Style；主体用 2–3 个稳定特征命名，**全程同一称呼、逐字复用** |
| video-prompt-engineer skill | 固定资产提前冻结统一命名；衔接锚点六类：动作/视线/声音/物件/光色/遮挡；每条提示词**独立可执行**，禁止依赖"上一镜" |
| 阿里云 Vera1.1 工程实践 | 4–7 秒短段生成；每 2–3 镜补一张标准参考帧；一次性生成越长漂移越大；分镜标注镜头类型/运镜幅度匹配参数 |
| aistudio《AI Storyboarding》 | 光线/镜头/色调子句**逐字相同**，只变景别/主体/动作——风格漂移多源于每镜改写风格子句 |

### 6.2 平台规则：一致性锁

**规则 1：锚点与呈现分离。** 场景锚点库（空间基因/光线基调/固定色板）、人物形象四件套、道具外观锚点、`shared_anchors` 属于**锚点**，逐字复用；景别、机位、动作、裁切属于**呈现**，允许按镜头变化。

**规则 2：逐字复用，禁止改写。** 同一锚点在所有镜头提示词中措辞完全一致；改一个词就是一次漂移邀请。

**规则 3：帧间交接。** 每场卡片的 `exit_image` 就是下一场的**开场证据**；提示词中显式携带上一场末帧状态（"上一场结束时：…"），下一场从该状态出发，不重新发明。

**规则 4：提示词独立可执行。** 每条提示词自带全部必要信息（人物块/场景锚点/一致性锁/负面约束），不引用"刚才那个镜头"。

**规则 5：短段 + 单焦点。** 一次生成 4–8 秒、一个视觉焦点、一个主要动作；复杂动作拆镜；同空间拆镜必须给出可追踪的衔接锚点。

**`prompt.py` 输出的一致性锁块结构：**

```
【一致性锁】
共享锚点：…（shared_anchors 逐字）
承接上场：…（上一场 exit_image，逐字）
必须不变：人物身份与形象四件套锚点 ｜ 服装 ｜ 场景空间基因与色板 ｜ 道具外观与位置关系 ｜ 屏幕方向/轴线
禁止出现：换脸/换装/换道具/风格切换/新增人物/轴线翻转
```

### 6.3 生成期检查表（对应分镜/生成评审）

| 检查 | 内容 |
|------|------|
| identity lock | 人物块措辞与参考一致、无改写 |
| spatial logic | 道具位置、包含关系、轴线方向未漂移 |
| visual logic | 光线方向、时段、色板与锚点库一致 |
| edit logic | 首帧接上一场末帧；continuity note 填得出来 |
| drift repair | 只重修失败镜头；修不好先修关键帧，再改提示词，最后才换参数 |

---

## 7. 场景树、道具登记与人物-道具关联

> 视角关系与防漂移都需要一个**结构事实源**：哪里是整体、哪里是局部、道具归谁/在哪个场景、谁随身带什么。
> 本章定义三张关系表；构建时由 `scripts/relations_tree.py` 自动建议（人确认后写入），运行时由 C30 硬闸门守护。

### 7.1 场景树（`bible/scenes.yaml` 扩展 `parent`）

- 每条场景锚点可选 `parent: <scene_id>`，构成树；允许多根森林（不同街区/不同建筑各自成根）。
- 根 = 最大空间单元；子节点 = 局部点位。场景卡 `scene_ref` 必须命中树节点。
- 用途：
  1. `pov_type=whole_to_part` 的**机械校验**（本场必须是上一场的子孙）；
  2. 空间锚点继承——子场景的空间基因/光线基调在根场景基础上只写差异；
  3. AI 生成挂载——提示词按场景节点取锚点，同树节点天然同基因。
- 约束：无环、无孤儿（parent 必须存在）、别名不得跨节点重复。

### 7.2 道具登记（`bible/props.yaml`，道具唯一事实源）

```yaml
props:
  - id: prop-…                 # 全局唯一
    name: 名称
    aliases: [别名]
    owner_char: char-…          # 随身道具的归属人物（可为空）
    owner_scene: scene-…        # 常驻场景（必须位于该场景或其子树，可为空=流动道具）
    look: 主色/材质/形状/固定细节  # 外观锚点，逐字进入提示词
```

- 场景卡 `props` 与人物卡随身物一律**引用 prop_id**，不重复登记事实；
- 道具状态流转（`start_state/end_state/prop_delta`）仍按集内记录，引用同一 prop_id；
- 道具外观锚点是防漂移的一部分（道具也是重灾区）。

### 7.3 人物-道具关联（双向一致）

- 人物卡新增 `props_owned: [prop_id]`（从原 `signature` 自由文本中的随身物结构化而来；`signature` 保留习惯动作与身体标记）；
- `props.yaml.owner_char` 与人物卡 `props_owned` 必须双向一致（C30-char-prop）。

### 7.4 构建期自动生成（`scripts/relations_tree.py`）

```bash
# 只读建议：建树校验 + 挂载/登记建议
python .opencode/skill/story-workbench/scripts/relations_tree.py <slug>

# 安全写入：只补缺失字段，不覆盖已有内容
python .opencode/skill/story-workbench/scripts/relations_tree.py <slug> --write
```

- 建树校验：环/孤儿/别名冲突/parent 指向不存在 → 直接报错；
- 导入挂载：按场景卡 `location` 别名匹配树节点；新场景 → 给出候选父节点；
- 道具登记：新道具 → 建议登记 `props.yaml`，并从出场人物随身物与场景描述推断 `owner_char`/`owner_scene` 候选；
- `relation`/归属判断由人确认，脚本只给候选（与 scene_link.py 同一约定）。

### 7.5 QC（C30）

| 规则 | 拦截内容 |
|------|----------|
| C30-tree | `parent` 指向不存在、成环、孤儿节点；场景卡 `scene_ref` 未命中树节点 |
| C30-scene-prop | 卡片 props 未登记 `props.yaml`；`owner_scene` 不在本场景或其子树 |
| C30-char-prop | 人物卡 `props_owned` 与 `props.yaml.owner_char` 双向不一致；`signature` 提到随身物未登记（WARN） |
| C30-pov-tree | `pov_type=whole_to_part` 但本场 `scene_ref` 不是上一场的子孙节点 |

---

## 9. 帧接力与镜头链（frame chaining / shot chain）

> 第 6 章解决「单条提示词不漂移」；本章解决「**多场连成一条生成链**」。
> 业界共识：帧接力是跨镜头连续性**最强**的手段——上一镜的末帧就是下一镜的首帧，
> 光线、服装、地理、色调**自动随帧传递**，不再靠文字复述。文字的任务从「描述长什么样」变成「**描述变了什么**」。

### 9.1 业界共识

| 来源 | 核心做法 |
|------|----------|
| Pruna《Scene Chaining 工作流》 | 每段视频以上一段的**末帧**为起点生成，串成一部连续短片；第一段质量决定全链质量，末帧须逐帧审查 |
| Cinematic Brain《Engine 2: Frame chaining》 | 审批帧起链；末帧=参考帧；新镜头提示词**只写相对变化**（新动作/门开了/呼气成雾）；被否决的镜头要从**最近一个 APPROVED 帧**重新起链 |
| Alex Nikulin《Sequential Consistency》 | 镜头链是「场景内的线性链、场景间无依赖」：链内靠**参考继承**，场景间靠**共享角色/风格参考**；文本只写变化，重复描述身份会与图像信号**竞争**；链上限 **3–6 镜**，超过漂移累积 |
| Scenario Academy《video prompt》 | 首帧已给足外观，提示词只写「什么在变、镜头怎么跟、什么声音」；再描述一遍外观只会让模型偏离首帧 |
| i2v-prompting（motion-over-still law） | 模型**看得见源帧**，重写帧内内容=浪费 token+诱导重生成；只写运动（主体动/镜头动/环境动） |
| Kling 4.0 首尾帧公式 | 一句话交代两帧（@Image1 首帧 / @Image2 末帧）+ 一句话写中间的**变化过程** + 一句话写**固定不变项**（身份/布景/产品形状） |
| Veo 3.1 `last_frame` 钳制 | 官方文档承认的 i2v 抗漂移机制：首尾帧相同，模型只能在两端之间插值，漂移无处可去 |
| Domer AI《shot-list》 | 每镜一行固定字段；**连续性注记**（上一镜结束时谁手里拿什么、往哪走）是最常被漏的字段 |

### 9.2 平台规则：链式锁（prompt.py）

**规则 A：链式场只写变化。** 同一 `scene_tree` 根内相邻场（或 `pov_type` 为承接关系的两场）视为一条链：
- 上场 `exit_image` 与本场共享的锚点**不再在正文中重述**（已由一致性锁逐字携带）；
- 正文只写本场相对上场的**变化**：新动作、新信息（`value_after`/`pov_delta`）、空间推进。

**规则 B：光照是唯一值得重述的 delta。** 同一场景的光照行（光源方向/色温/时段）**逐字复制**进链上每条提示词，禁止凭记忆改写（业界「One light logic per scene」）。

**规则 C：链上限与重置点。** 一条链最多 **6 场**；链在**地点切换**（scene_tree 换根）处强制重置——新地点写完整 OPENING（场景锚点全量），不接力。

**规则 D：APPROVED 帧起链。** 交接行声明的上场末帧必须是**已验收**的 `exit_image`；被否决的场不得作为接力源（评审不过 → 重新生成该场，再续链）。

**规则 E：首尾帧钳制（可选增强）。** 每场输出提示词附「首帧=上场末帧；末帧=本场 `exit_image`」两行，供支持首尾帧输入的模型（Kling/Veo/Luma）做钳制生成。

**链式场提示词新增「交接行」结构：**

```
[交接] 首帧 = 上场 exit_image（逐字）
[变化] 本帧相对上帧：…（pov_delta / value_after / 新动作，一行）
[固定] 身份与四件套 ｜ 场景基因与色板 ｜ 道具外观 ｜ 屏幕方向（不变项）
[末帧] 本场 exit_image 目标状态：…（供 next 场接力/首尾帧钳制）
```

### 9.3 接力决策树（写提示词前先判）

```
本场与上场是否同一 scene_tree 根？
├─ 否（换地点）→ 重置：完整 OPENING，不接力
└─ 是 → 同地点连续动作？
   ├─ 是 → 链式：[交接]+[变化]+[固定]，正文去重，光照逐字
   └─ 否（新节拍/时间跳跃）→ 硬切：本场作为新 OPENING，但仍逐字带光照行
```

反模式：链上提示词重述外观（与图像信号竞争）；用 teleport/突然消失类措辞（模型会硬造空间跳变）；
屏幕方向（走位/视线左右）在无动机时翻转——跨切方向必须继承或显式写明动机。

---

## 10. 声音连续性（J-cut / L-cut / 主音景）

> 画面有帧接力，**声音有声音桥**。业界共识：多段拼接作品最常见的听感缺陷是「每段自带音频、
> 每个切点硬切声音」——一条街上两个镜头给出两种车流声。声音连续性规则与画面连续性同等重要。

### 10.1 业界共识

| 来源 | 核心做法 |
|------|----------|
| Medium《Grammar of the Cut》 | J-cut（下场声音先入）/ L-cut（上场声音延后）是 AI 短片必备语法；提示词 token：`sound bridge`、`voice carries over`、`ambient audio continues seamlessly`、`audio precedes visual` |
| Prompt Architects（Veo 3.1） | 三类提示分离成**独立句子**：对白（引号）/ 音效 SFX / 环境音 Ambient；字面内联标签写在镜头块内 |
| Seedance 2.5 官方语法 | 括号分层：`()` 音乐 `<>` 音效 `{}` 对白（非中文先标语言）`【】` 字幕；「注意时间线连续性，不留空隙」 |
| nodetool《one clip, one bed》 | 生成 clip 的音频在自身边界**硬切**；声音要跨场，就用**一条主音景 bed** 贯穿，或整段一次生成（"cut to" 写在同一提示词内） |
| Effct《sound effects》 | 同地点全部镜头共用**一条连续 ambience bed**，换地点才换 bed；切点交叉淡化几帧；设计音效放在 sound design 而非音乐 cue（cue 会在切点重启） |
| Versely / Prompt2Screen / visualsandbox | J/L-cut 在原生音频模型上不可直接做时间错位——技法是「**一条跨切点的轨道**」：bed/旁白/音乐铺过切点，画面切、声音不切 |

### 10.2 平台规则

**规则 1：三层分离。** 每场音频提示词分三行写：`对白`（人物+情绪温度）、`音效`（来源+时机，一个动作一个声）、`主音景 bed`（地点环境声，同地点逐字复用）。

**规则 2：主音景统一。** 同一 `scene_tree` 根内所有场的 bed 行**逐字相同**；换地点才换 bed（与光照行同一纪律——复制，不改写）。

**规则 3：声音桥声明（`scene_link.audio_bridge`）。**

| 值 | 含义 | 提示词 token |
|----|------|--------------|
| `j_cut` | 下场声音先入本场画面 | `下场声音先于画面` / `audio precedes visual` |
| `l_cut` | 本场声音延入下场画面 | `本场声音延续到下一镜` / `sound bridge; voice carries over` |
| `continuous` | 主音景无缝延续（默认） | `环境音跨切点无缝延续` / `ambient audio continues seamlessly across cut` |
| `none` | 刻意硬切声音（断裂是表达） | 无 token，正文注明「声音在此硬切」 |

**规则 4：平行关系用声音桥缝合。** `pov_type=parallel` 的交叉剪辑必须声明 `audio_bridge`（推荐 `j_cut`/`continuous`）——两条视觉线靠同一条 bed 听起来是「同时」（C31-WARN）。

**规则 5：整段生成的声音优势。** 需要声音跨场连续时，优先用整段多镜头模式（第 10.3 节）**一次生成**，而非逐段拼接；逐段拼接时 bed 必须逐字一致并在编辑期交叉淡化。

### 10.3 整段多镜头提示词（`build_sequence_prompt`，Seedance 2.0 语法）

业界（Seedance 2.0 多镜头指南）的固定骨架：

```
[镜头 1: 主体+动作+镜头方向]
[转场关键词]
[镜头 2: 主体+动作+镜头方向+新场细节]
[转场关键词]
[镜头 3: …]
```

平台落地规则：

1. **shot order 而非秒数**——Seedance 2.0 只响应镜头编号不响应 timestamp（2.5 才支持整数秒）；
2. **镜头内顺序固定**：运镜/转场 → 主体动作表情 → 位置空间变化 → 音频（`{}`/`()`/`<>` 括号分层）；
3. **每镜单一职责**（establish / advance / close-up / resolve 四选一）、单一运镜；
4. **镜头尾锁定行**：光照 ｜ 身份 ｜ 位置 ｜ 朝向 ｜ 屏幕侧——逐字重复，跨镜不变；
5. 转场词后必须接新场描述（见 5.7 规则 2）；整段以同一 bed 行开头并贯穿（规则 2）。

### 10.4 QC（C31，启用即校验）

| 规则 | 拦截内容 |
|------|----------|
| C31-token | `scene_link.transition_token` 不在四词白名单（Cut to / Camera cut to / Shot Switch / Camera switching） |
| C31-audio | `audio_bridge` 不在枚举（j_cut / l_cut / continuous / none） |
| C31-parallel | `pov_type=parallel` 但未声明 `audio_bridge`（WARN：交叉剪辑缺声音缝合） |

---

## 11. 参考来源

- StudioBinder, *How to Write a Scene — Elements of a Great Scene Explained*：https://www.studiobinder.com/blog/how-to-write-a-scene/
- StudioBinder, *What is a Scene — Definition and Examples*：https://www.studiobinder.com/blog/what-is-a-scene-definition/
- Scripta Docs, *Scene Transitions*：https://docs.scriptahq.com/en/scenes/scene-transitions/
- Scripta Docs, *Scene Goals*：https://docs.scriptahq.com/en/scenes/scene-goals/
- Story2Board, *Scene Transitions for Storyboards: Plan The Cut Before Editing*：https://story2board.com/blog/scene-transitions-storyboard-guide
- Celtx Blog, *How to Write Scene Transitions: A Guide for Screenwriters*：https://blog.celtx.com/scene-transitions-in-film/
- Wikipedia, *Scene and sequel*：https://en.wikipedia.org/wiki/Scene_and_sequel
- Dwight V. Swain, *Techniques of the Selling Writer* (1965)
- Jim Mercurio, *The Craft of Scene Writing*
- The Orchard Project, *Two Sides of the Same Heart: The Power of Split-POV Storytelling*：https://orchardproject.com/2026/02/19/two-sides-of-the-same-heart-the-power-of-split-pov-storytelling/
- The Hollywood Reporter, *'The Affair' Creator Sarah Treem on Dual Narrative*：https://www.hollywoodreporter.com/tv/tv-news/affair-creator-sarah-treem-dual-741758/
- SNARK's Script Nuggets（Eric Heisserer 转场自检，《降临》）：http://snarksscriptnuggets.blogspot.com/2017/02/2017-oscars-arrival-2016-what-they-dont.html
- Linda J. Cowgill, *The Art of Plotting*
- ReelDouble, *How to keep an AI character consistent across every scene (2026 workflow)*：https://reeldouble.com/learn/consistent-characters
- Infiknit, *Turn a storyboard into consistent AI video scenes*：https://infiknit.app/blog/turn-a-storyboard-into-consistent-ai-video-scenes/
- Seedance 2.0, *Storyboard: A Creator's Guide to AI Video*：https://www.seedance.tv/blog/seedance-2-0-storyboard
- Morphic, *Seedance 2.0 完整指南（CRAFTS 框架）*：https://morphic.com/zh/resources/how-to/seedance-2-guide
- videotok, *AI Video Character Consistency Across Multiple Clips*：https://www.videotok.app/blog/ai-video/how-to-create-consistent-characters-and-scenes-with-ai
- AI Studio, *AI Storyboarding 2026: From Script to Shot List*：https://aistudio.com.sg/blog/ai-storyboarding-guide-2026.html
- Arch-Dog/video-prompt-engineer（固定资产冻结与衔接锚点六类）：https://github.com/Arch-Dog/video-prompt-engineer
- 阿里云开发者社区，*如何最大限度降低人物变脸、身份漂移概率*：https://developer.aliyun.com/article/1757779
- Pruna, *How to create a movie from one idea using scene chaining*：https://docs.pruna.ai/en/stable/docs%5Fpruna%5Fendpoints/performance_models/workflows/scene_chaining.html
- The Cinematic Brain, *Polished Filmmaking: Continuity & Coherence*：https://faimglobal.com/cinematicbrain/chapters/continuity.html
- Alex Nikulin, *Sequential Consistency via Prompt Architecture*：https://www.alexnix.com/en/articles/sequential-consistency-prompt-architecture-paper
- Scenario Academy, *Write video prompts*：https://learn.scenario.com/methods/prompt-video/article
- mikefluff/skills, *i2v-prompting*（motion-over-still law / 首尾帧接力）：https://github.com/mikefluff/skills/blob/main/skills/video-prompt/references/i2v-prompting.md
- Molyin AI, *Kling 4.0 Prompt Guide: First and Last Frame*：https://molyin.com/guide/kling-4.0
- Domer AI, *Prompt Engineering for AI Video: A Practical Shot-List Method*：https://domer.io/blog/ai-video-prompt-engineering-shot-list-method
- SeedanceTips, *Seedance 2.0 Multi-Shot Storytelling Guide*（Cut-to 转场关键词表）：https://seedancetips.com/guides/multi-shot-storytelling/
- Prompt Architects, *AI Video Sound Design: Prompts for Veo, Seedance, Kling and Vidu*：https://prompt-architects.com/blog/246-sound-design-prompts-for-ai-video
- nodetool, *video-audio-continuity*（one clip, one bed）：https://skillsmp.com/creators/nodetool-ai/nodetool/packages-system-skills-video-audio-continuity
- Micheal Lanham, *Learn AI Filmmaking with Seedance 2.0 — Day 6: The Grammar of the Cut*（J-cut/L-cut token）：https://medium.com/@Micheal-Lanham/learn-ai-filmmaking-with-seedance-2-0-day-6-the-grammar-of-the-cut-08e39527f79c
- Effct, *Sound effects for Kling, Veo and Seedance video*（同地点一条 bed）：https://www.effct.io/blog/add-sound-effects-to-kling-veo-seedance-video
- Versely, *J-cuts and L-cuts with generated audio*：https://www.versely.studio/blog/j-cuts-and-l-cuts-with-generated-audio
- Prompt2Screen Journal, *How to Use J-Cuts and L-Cuts in an AI Short Film*：https://prompt2screen.com/blog/j-cuts-l-cuts-ai-short-film

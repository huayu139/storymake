# S6 对白演出 Director-Actor

## LLM 角色：导演 + 演员（IBSEN 式两层分离）

- **导演层**：给目标、阻碍、转折、信息边界——管剧情走向
- **演员层**：只知道自己知道的，用台词和动作演出来——管角色声音

两层分离的原因：不分离时所有角色都像作者一个人在说话。

## 输入

- episodes/eNN/cards.yaml（本集场景卡，合同——含 scene_ref/shot_size/camera/lighting/palette 与 scene_description/props/visual_beats）
- episodes/eNN 前一集的 state.yaml（知识状态）
- bible/characters/*.yaml（声音指纹 + 形象四件套）
- bible/extras.yaml（群演/画外说话人登记表，台词说话人解析用）
- bible/scenes.yaml（场景锚点：空间基因/光线基调/固定色板，供 scene_ref 引用与色调核对）
- bible/world.md（空间与日常质感，写【场景】描述的依据）
- bible/voice.md（文风）
- visibility 规则（data-model.md 第 5 节）

## 生成流程（逐场进行，不许整集一次生成）

对每张场景卡：

### 第一步：导演层

产出 3 个节拍（beat），标注转折在第几拍，并给每拍分配整数秒时长（≈台词 4.5 字/秒 + 3.5 秒/动作行，场景内求和等于卡片 `estimated_seconds`）：

```
节拍 1：（铺平衡）约 4 秒
节拍 2：（冲突升级 / 原策略失效）← 转折 约 20 秒
节拍 3：（选择与代价）约 20 秒
```

同时输出本场的**信息注入清单**：每个角色本场允许知道什么。

### 第二步：演员层（每个角色一次，信息隔离）

给该角色的提示只包含：

- `knows + believes + suspects`（本场允许部分）
- `must_not_know` 作为硬约束明写："你绝不知道 X，任何台词不得暗示 X"
- 他的 voice_samples + voice_rules + never_say
- 本场目标（他想要什么，不给导演的全局意图）

输出格式：

```
【动作】（可拍的肢体行为，不写心理活动）
【台词】≤3 句，潜台词化，不解释自己为什么这么说
```

禁止：写心理活动、解释潜台词、旁白式说明。

### 第三步：组装

按卡片顺序把节拍与台词组装成 `episodes/eNN/script.md`：

```markdown
# 第 N 集剧本（暂定标题）

## 场景 1：地下库 · 夜
（林晚、顾彦辰）

【人物】林晚｜个性：信证据不信人，被噎住时反而更安静｜外表：28 岁，瘦，眼下有熬出来的青，指节有旧握笔茧｜穿着：男友风旧夹克，袖口磨白，口袋里那支录音笔露半截｜特征：撒谎前先摸一下耳垂，说真话时直视对方不眨眼

【场景】时间：深夜 ｜ 地点：小区地下车库 B2 层 ｜ 景别：中近景 ｜ 机位：固定 ｜ 光线：冷白灯管顶光，柔 ｜ 色调：水泥灰、冷白低饱和 ｜ 物件：行车记录仪、录音笔、车库门禁卡 ｜ 风格：冷白灯管下的空旷，回声比人声晚半拍
灯管嗡嗡响，只有她那辆车顶还积着一层灰。远处电梯口的指示灯是唯一的暖色，水泥地上留着两道新鲜的轮胎印。

【调度】站位：林晚在驾驶座门外，顾彦辰在电梯口内侧 ｜ 距离：三步 → 一步 → 半步 ｜ 权力：顾彦辰先堵住出口，林晚后借车门反压 ｜ 支点：行车记录仪 ｜ 走位：顾彦辰向前半步，林晚绕到车门后把记录仪举到两人之间

【节拍 1 · 打破平衡】约 8 秒
林晚走向自己的车，顾彦辰已经站在电梯口。

林晚：（靠在车边，没回头）你来得比我想的早。
顾彦辰：（把玩车钥匙）我怕有人比我更早。

【节拍 2 · 冲突升级 ← 转折】约 20 秒
……

（末场收尾 = 本集悬念，与 hooks.yaml 一致）
```

三行说明块的写法（QC 硬闸门 C10/C11/C25）：

- **`【人物】` 行**：每个角色**本集首次出场**的那场写一次，之后不重复。
  格式 `【人物】显示名｜个性：…｜外表：…｜穿着：…｜特征：…`，内容与人物卡的
  `persona/appearance/wardrobe/signature` 一致（可压缩，不得改人物事实）。
- **`【场景】` 行**：每场必写，8 标签格式
  `【场景】时间：…｜地点：…｜景别：…｜机位：…｜光线：…｜色调：…｜物件：…｜风格：…`
  （景别/机位走枚举，光线含「光」+ 软硬词，色调 ≥4 字，值与场景卡一致），
  紧跟其后是 ≥50 字可拍描述，按「前景 → 中景 → 背景」写，
  必须同时落到卡片的 `conflict_geography.own_side` / `other_side` / `divider`，
  来源是卡片的 `scene_description`，不得新编卡片之外的关键设定；
  描述必须带**冲突痕迹**（压/逼/堵/挡/挤/围/退/让/占/空/满/堆/封/挂/贴/伸/抵/顶/背/冲/撞/砸/摔/夺/抢/守/卡/夹/悬/停/僵/抖/颤），
  只写“环境很漂亮”不合格（C25-scene-carrier / C26-both-on-page）。
- **`【调度】` 行**：每场必写，5 标签格式
  `【调度】站位：…｜距离：…｜权力：…｜支点：…｜走位：…`
  （从卡片的 `staging` + `conflict_carrier` 压缩；至少 1 个道具名、2 个角色名；
  `权力` 写出场首→场末变化；`距离` 写出变化；`支点` 对应冲突载体；`走位` 可拍）。
  这是给导演、摄影、下游 AI 视频生成看的调度注，不占表演时长（C25-staging-line）。
- 这些说明块是给美术、摄影、演员看的**说明**，不占表演时长（时长估算会自动扣除），
  但仍禁止心理活动、旁白与模糊词（`config/fuzzy-words.json`：氛围感/高级感/仿佛…）。
- 完整可粘贴的生图/生视频提示词不必手写：`scripts/prompt.py` 会自动拼装。

## 节拍与时长（机器可读，下游直接建 beat）

依据：上游《剧本交付要求 v1》——时长写成数字，不让下游按字数比例去猜。

```markdown
【节拍 1 · 打破平衡】约 4 秒
鞭炮纸屑飘进鱼摊水箱，老周刀一捞——手停了半秒。

【节拍 2 · 冲突升级 ← 转折】约 20 秒
黄会长攥着紫砂壶挤过来，转着壶盖。

黄会长：锣鼓敲到案板上了，这势头……
老周：（甩掉纸屑）敲他的，咱卸咱的。
黄会长：稳字当头啊老周。对面来头不小。
老周：（瞥他一眼）冲谁来的，秤上见。

【末 5 秒 · 悬念】约 5 秒
老周捏刀的手停住。晓帆镜头猛推向秤盘上的卡。
```

- 节拍标题格式 `【节拍 N · 名称】约 X 秒`，**时长必填**（整数秒，QC C12-beat-duration）。
- 编号在场景内唯一、名称稳定（打破平衡/冲突升级/选择与代价，转折加 `← 转折`），供下游映射 `hook/conflict/turn/payoff`。
- **一个节拍 = 一段连续戏剧动作**，不按说话人拆分；一个节拍内可以有多条台词。
- **时长是事实源**：
  - 每场 Σ 节拍时长 = 场景卡 `estimated_seconds`（QC C13-scene-sum）；
  - 全集 Σ 节拍时长 = `project.yaml seconds_per_episode` ±2%（QC C13-episode-sum）；
  - `estimate_seconds()`（台词 4.5 字/秒 + 3.5 秒/动作行，说明块不计）只作标注合理性的参照，偏离标注 >25% 报 W6。

## 动作（Action）写法：一句一镜

依据：Runway/Figma AI 视频规范（一条 prompt 一个动作、4–10 秒、一个主运镜）与编剧侧「一句一镜」。

- 只写**镜头里看得见、听得到**的内容；现在时；短句。
- **一个动作句 = 一个连续动作簇**，不要写「然后/接着/随后/最后」（QC C12-action-chain）。
- **不要用分号把多个不相关动作串在一起**（同样 C12-action-chain）；需要切镜就拆镜头。
- **不用标点暗示切镜**：跨镜切换显式写独立行 `（切：优鲜店内，屏显：…）`，或进镜头表；逗号/破折号只许连接同一个连续动作。
- 动作行里**不写**时间/地点/光线/色板标签与道具清单（QC C12-action-scene），场景信息归【场景】说明块。
- 不要把同一句台词在动作行里再复述一遍。
- **微动作必须绑定它所属的台词**，二选一：
  - `老周（甩掉纸屑）：敲他的，咱卸咱的。`（动作放说话人后括号）
  - `老周：（瞥他一眼）冲谁来的，秤上见。`（动作放冒号后、紧跟台词，同一行绑定）
  - 独立一行 `（老周甩掉纸屑）` 紧贴该台词也可以，但不许悬空在几行之外。
- 冒号后的括号只放表演/语气提示（delivery：压低声/对镜头/低声…）。
- 每节拍 ≥1 条 ≥6 字可拍动作行（C12-beat-action）、每行 ≤60 字（W11-action-long）、
  至少 1 条动作行含环境/道具状态变化（W11-env-change，光线/声音/人流/物件至少变一处）。
- 禁心理活动与模糊词（C12-action-psych / C12-action-fuzzy）。

## 台词（Dialogue）写法

- 一行一条，`角色名：台词`；**禁止多说话人合写**（`老周、黄会长：…` → C12-speaker）。
- 说话人必须能解析到唯一角色：人物卡 `name` / 括号前基名 / `aliases`，或 `bible/extras.yaml`
  登记的群演/画外名（QC C12-speaker）。
- 电话、画外等特殊声音写成 `老赵（电话）：…`——基名 `老赵` 须在 extras 登记。
- 动作与台词**不许混行**：`老周把鱼塞进她袋子：卡你办…` → 拆成动作行 + 台词行（C12-mixed-line）。
- 冒号后括号 = 表演提示，可作为可选 `delivery` 供后期 TTS（不单独建字段，沿用括号写法）。

## 镜头表（episodes/eNN/beats.yaml，必交）

节拍超过一个镜头、或下游要直接建 beat/shot 时，散文不能承担分镜职责——切点与时长全部进镜头表。
每集 S6 完成时必须产出 `beats.yaml`（QC C13-beats-missing / C13-beats-sync / C14）：

```yaml
episode: 1
target_seconds: 90
scenes:
  - scene_id: e01-sc01
    estimated_seconds: 40          # = Σ beats.duration_sec
    scene_ref: market-gate         # 场景锚点
    screen_direction: 宣传车从右向左驶过门口
    eyeline: 老周盯着段志远递卡的手
    start_state: { fish-tank: 水面漂着鞭炮纸屑 }
    end_state:   { scale: 秤盘上压着优鲜会员卡 }
    conflict_axis: 段志远 vs 老周，争夺"秤盘上的规矩"
    turning_shot_id: e01-sc01-b3-s2
    beats:
      - beat_id: e01-sc01-b2       # 全局唯一 = 场景id-b节拍号
        marker: 冲突升级            # 与 script.md 节拍名一致
        beat_type: conflict         # hook/setup/conflict/turn/payoff
        conflict_move: pressure     # pressure/counter/turn/reveal/aftermath
        duration_sec: 20            # = 标题「约 20 秒」
        action: 黄会长攥着紫砂壶挤过来，转着壶盖。
        shots:
          - shot_id: e01-sc01-b2-s1
            duration_sec: 6         # 每镜 4–10 秒
            shot_size: 中景
            camera_motion: 移
            angle: 平视             # 平视/俯拍/仰拍/过肩/主观
            focus_char: huang-guoping # 主焦点角色 ID
            action: 黄会长攥着紫砂壶挤过来，转着壶盖。
            transition: 硬切        # 硬切/叠化/黑场/跳切
            dramatic_function: pressure  # establish/hook/pressure/counter/reveal/turn/reaction/aftermath/cliffhanger
            power_holder: huang-guoping  # 本镜头谁占上风；群像/环境用 ensemble/environment
            blocking: 黄会长从通道外侧向内挤半步，老周在柜台内侧不动
            camera_reason: 平移中景把两人框在同一空间轴上，交代谁在逼近、谁在守位
            sound: { sfx: 水花声, ambience: 喇叭声 }
            dialogue:
              - { speaker: 黄会长, text: 锣鼓敲到案板上了，这势头……, delivery: 压低声音，试探, pause_sec: 0.5 }
          - shot_id: e01-sc01-b2-s2
            duration_sec: 6
            shot_size: 近景
            camera_motion: 固定
            angle: 过肩
            focus_char: zhou-liping
            action: 老周甩掉纸屑，抬眼看黄会长。
            transition: 硬切
            dramatic_function: counter
            power_holder: zhou-liping
            blocking: 老周在柜台内侧抬眼，黄会长的肩线压在前景
            camera_reason: 过肩近景把观众放在老周肩后，让黄会长的逼近变成被反看的压力
            dialogue:
              - { speaker: 老周, text: 敲他的，咱卸咱的。, delivery: 冷静，不容置疑, pause_sec: 0.3 }
            prop_ids: [scale]       # 镜头级连续性字段（可选）
            costume_ids: [zhou-liping]
```

镜头表规则（依据：`docs/script-delivery-spec-v2.md` + `docs/scene-dramaturgy-camera.md`）：

- 场景级必须写 `conflict_axis`（谁 vs 谁、争什么）与 `turning_shot_id`（权力翻转落在哪个镜头）。
- 每个节拍必须写 `conflict_move`（pressure/counter/turn/reveal/aftermath）；每场至少包含 pressure、counter、turn 各一次（少于 3 个节拍的场次至少 turn + 一个 pressure/counter）。
- 每个镜头必须写 `dramatic_function`、`power_holder`、`blocking`、`camera_reason`：
  - `dramatic_function`：establish/hook/pressure/counter/reveal/turn/reaction/aftermath/cliffhanger；
  - `power_holder`：本镜头谁占上风（角色 id；群像/环境用 ensemble/environment）；
  - `blocking`：镜头内站位、距离、遮挡、身体朝向，必须可拍；
  - `camera_reason`：为什么用这个景别/角度/运镜，必须提到实际使用的角度或运镜。
- `turning_shot_id` 必须落在 `camera_plan.power_shot.beat` 对应的节拍内，且该镜头的
  `shot_size`/`angle`/`focus_char` 必须与卡片 `camera_plan.power_shot` 一致（C24-turning-shot）。
- 转折镜头台词总字数 ≤12，或有 `prop_delta`；不能靠角色解释完成翻转（C24-turn-visual）。
- 每场至少 2 种景别；≥3 镜至少 1 个非平视；≥4 镜至少 1 个非固定运镜（C24-coverage）。
- 首镜 `dramatic_function` ∈ {establish, hook, pressure}；末镜 ∈ {turn, reaction, aftermath, cliffhanger}；
  全集末镜必须是 turn/cliffhanger（C24-entry-exit）。
- 每镜**一个连续动作 + 一个主运镜**，4–10 秒；Σ 镜头时长 = 节拍 `duration_sec`（C14-shot-duration）。
- 一个镜头 = 一个动作行（或同一动作簇的相邻动作行）+ 紧随其台词；台词按剧本顺序分配进镜头，
  镜头 dialogue 拼回后必须与 script.md 该节拍台词逐条一致（C13-beats-sync）。
- 镜头视角 `angle` 必填且符合枚举（平视/俯拍/仰拍/过肩/主观），主焦点角色 `focus_char` 必在在场人物中。
- 同一连续动作超过 10 秒 → 标 `segment: { index: 1, total: 2, continuation: true }` 续拍分段，
  不要改写成新动作。
- 不要把「挤过来 / 转壶盖」这种半句动作拆成独立镜头——同一个连续动作在同一镜内完成。
- `shot_size`/`camera_motion` 走枚举（同卡片景别/机位枚举）；跨场景插入（如 `（切：优鲜店内…）`）
  在镜头表里是该节拍的独立镜头。
- 场景级连续性字段：`scene_ref`/`screen_direction`/`eyeline`/`start_state`/`end_state`（道具状态流转）。
- 镜头级道具变更：若动作引起道具状态改变，标注 `prop_delta: { prop_id: id, from: 旧, to: 新 }`。

## 上游自检清单（validate.py 自动化对照）

| 自检项 | QC |
|--------|-----|
| 每个节拍都有 `duration_sec`（标题 `约 X 秒`） | C12-beat-duration |
| 全集节拍时长 = 目标（±2%） | C13-episode-sum |
| 场景 `estimated_seconds` = 该场景节拍时长之和 | C13-scene-sum |
| beats.yaml 存在且与 script.md 同步 | C13-beats-missing / C13-beats-sync |
| 镜头 4–10 秒、求和 = 节拍、延续分段标注 | C14-shot-duration |
| 没有按说话人拆节拍 / 每节拍有可拍动作 | C12-beat-action（节拍结构） |
| 说话人可解析、无多说话人合写、无混行 | C12-speaker / C12-mixed-line |
| 每镜只有一个连续动作（无串联词/分号/标点暗示切镜） | C12-action-chain / C12-action-scene |
| 括号微动作绑定台词 | 人工评审（C12-mixed-line 兜底） |
| 无「然后/接着/最后」时间串联 | C12-action-chain |
| 动作、台词、镜头不重复描述 | 人工评审 |
| 场景信息不写进动作行 | C12-action-scene |
| 每场有 `【调度】` 行且 5 标签齐全 | C25-staging-line |
| 场景描述有冲突载体与冲突痕迹 | C25-scene-carrier |
| 场景描述落到冲突两侧与分界物 | C26-both-on-page / C26-geography-on-page |
| 场景描述有前景/背景纵深 | C26-depth-on-page |
| `turning_image` 在剧本正文落地 | C25-turn-on-page |
| 全集末镜落在 `exit_image`/`turning_image` | C25-exit-on-page |
| 卡片/分镜的冲突轴、权力镜头、镜头理由对齐 | C23 / C24（`--stage scene`） |

## 硬约束

1. **信息隔离**：台词中出现 must_not_know 内容 → blocker，必须重写
2. **声音指纹**：遮住名字要能认出说话人；三角色同场时句式必须拉开
3. **前 5 秒钩子**：本集第一行必须是冲突或异常，不许铺垫性开场
4. **末 5 秒悬念**：最后一句/动作必须留下 hooks.yaml 的 question_left_open
5. **价值落点**：本集结尾的价值状态必须等于 hooks.yaml 的 value_after
6. **潜台词**：角色不许说出自己的秘密、不许直接说明本场意图
7. **场景与人物可拍**：每场 `【场景】` 8 标签齐全且有 ≥30 字描述；每个角色本集首次出场有 `【人物】` 四要素行——缺项 `validate.py` 直接判 blocker，不得靠"读起来有画面"蒙混
8. **时长是数字**：节拍标题必带 `约 X 秒`；每场 Σ=场景卡 `estimated_seconds`，全集 Σ=目标 ±2%——缺或错是 blocker（C12-beat-duration、C13-scene-sum、C13-episode-sum）
9. **场景必须承载冲突**：每场 `【调度】` 行、`staging`、`conflict_carrier`、`camera_plan.power_shot` 与 `beats.yaml` 的 `turning_shot_id` 必须互相对齐；只写环境质感、不写冲突调度，`--stage scene` 直接判 blocker（C23/C24/C25）
10. **对立面必须同框**：场景描述按前景→中景→背景写到 `conflict_geography` 两侧与 `divider`；`coverage_angles` 至少 3 个机位、至少 1 个同框；只写“对面很吵”而不写具体拱门/宣传车/队伍，`--stage scene` 直接判 blocker（C26）
11. **一句一镜**：动作行禁时间串联词与分号（C12-action-chain）、禁用标点暗示切镜、禁把场景标签写进动作行（C12-action-scene）；切镜显式写 `（切：…）` 或进镜头表
12. **说话人可解析**：台词说话人必须对上人物卡/aliases/extras 登记，禁多说话人合写、禁动作台词混行（C12-speaker、C12-mixed-line）
13. **镜头表同步**：每集必交 `episodes/eNN/beats.yaml`，与 script.md 节拍/时长/台词一致，每镜 4–10 秒且求和等于节拍（C13-beats-*、C14-shot-duration）
14. **前 3 秒生理学奇观（C18-three-second-hook）**：全片第 1 镜头必须 ≤4 秒且禁远景，前 3 秒内必须输出核心视听抓手（特写、强动效、动作爆点），防止手机观众滑走。
15. **长镜动态与节拍上限（C17）**：单节拍严禁超过 5 分钟 (300s)；单镜头若 >5 秒（如 6.0s 等），严禁无声静态死机位，必须配置纵深推进、手持运镜或核心微表情爆发。
16. **全要素时长测算与偏差硬关卡（C19-script-duration-tolerance）**：采用短剧全要素表演模型（台词 4.2字/秒 + 标点微停顿 0.3s + 动作行 3.5s/行），估算时长偏离目标时长（如 90s）严禁超过 $\pm 15\%$（即 76.5s ~ 103.5s）。
17. **单句台词上限封顶（C20-single-dialogue-cap）**：角色单句对白纯汉字严禁超过 25 字，严禁长篇说教与演讲式大段台词，超 25 字必须拆分为短句或插入动作反打。
18. **台词纯净与动作镜头彻底解耦（C22-dialogue-clean）**：说话中严禁增加动作描写（严禁在台词行中插入动作括号）；台词保持语言完整纯粹；动作描述必须结合摄影机机位/景别独立成行。语言与视听各司其职，精准适配短视频分镜切片、配音录制（TTS）与镜头蒙太奇剪辑。

## 用户决策点

逐场展示，用户可：改台词 / 换节拍顺序 / 只重写某角色的台词 / 整场重生成。

确认后写 script.md + `beats.yaml`（节拍/镜头表，见上文）+ 本集 `state.yaml`（集末人物状态、道具状态、知识状态增量、open_threads），
decisions.jsonl 留痕，`validate.py <slug> --stage script --episode N` → 请批准 → S7。

## state.yaml 的写法

每集结束时更新（详见 data-model.md）：

- 人物位置、伤势、持有物、关系变化
- knows/believes/suspects 增量（**从本集剧本中实际透露的内容提取，不许超写**）
- must_not_know 不变，除非本集正式揭露
- props 状态流转、open_threads

state.yaml 是下一集 S5/S6 的输入，也是连续性校验的依据。

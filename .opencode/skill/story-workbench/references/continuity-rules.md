# 连续性规则（人机共同参照）

这些规则由 `validate.py` 硬校验，同时供创作时自查。**模型自查不是闸门，脚本才是。**

## 一、阻断级（BLOCKER，必须修复才能推进）

### C1 死人/退场人物出场
`state.yaml` 中标记 `dead: true` 或 `written_out: true` 的角色，不得出现在后续集的 cards.yaml cast 或 script.md 对话中。
（处理方式：闪回需在卡上标 `flashback: true` 并注明时间点。）

### C2 先回收后埋
thread 的 `planted_at >= planned_payoff` 即违规。回收必须发生在埋设之后。

### C3 价值无翻转
场景卡 `value_before == value_after` → 废戏，打回重写。

### C4 信息泄露（剧透）
剧本台词或 must_happen 中出现该角色 `must_not_know` 的内容 → 必须重写该场。
（`hidden` 内容只有导演层/评审层可见，演员层出现即违规。）

### C5 未解锁即可见
设定/人物卡的 `visible_from > 当前集数`，却已出现在当前集上下文产物中 → 违规。

### C6 钩子缺失
- hooks.yaml 某集 `question_left_open` 为空
- 本集剧本结尾没有留下该问题
- 相邻两集 `cliffhanger_type` 相同

### C7 人物字段缺失
character.yaml 缺 want/fear/secret/lie/wound/voice_samples（少于 3 句）/never_say（少于 2 句）。

### C8 关系字段缺失
relation 缺 power_diff/dependency/unsaid/tension；或 power_diff 写成"均等/对称"。

### C9 状态跳变未记录
人物位置、持有物在相邻集之间无剧本依据地突变（eNN 在车库，eNN+1 无过渡却在家中）→ 至少要有一句交代或记为 warning 由人确认。

### C10 场景视觉与提示词字段（QC，v2）
设计依据：`docs/scene-prompt-design.md`（2026-11-12 调研：万相/可灵/Seedance/Sora 官方公式）。

**结构化字段（场景卡必填）**
- `scene_description` ≥20 字（时间/地点/物件/风格，可拍）、`props` ≥1 件（带 `id`+`name`）、`visual_beats` ≥2 条。
- `scene_ref` 必须是 `bible/scenes.yaml` 里的锚点 id；`location` 能匹配到某锚点却没引用 → 违规；引用的锚点与 `location` 对不上（alias 无交集）→ 违规。
- `shot_size` ∈ {远景,全景,中景,中近景,近景,特写}；`camera` ∈ {固定,推,拉,摇,移,跟,环绕,手持}（带"机位/镜头"后缀自动归一）。
- `lighting` ≥6 字且必须含「光」+ 软硬词（柔/硬/直射/漫射/散射/透）——光线是提示词必填维度。
- `palette` ≥4 字且必须包含锚点 `palette_core` 的全部色名（防跨集画面漂移）。

**剧本【场景】行 v2（8 标签）**
- `【场景】时间：…｜地点：…｜景别：…｜机位：…｜光线：…｜色调：…｜物件：…｜风格：…`，缺一即违规；景别/机位走枚举，光线含「光」与软硬词，色调 ≥4 字。
- 其后仍需 ≥30 字**可拍**描述，来源是卡片 `scene_description`（可压缩，不得新编）。

**模糊词黑名单（C10-fuzzy）**
- `scene_description` 与剧本描述段命中 `config/fuzzy-words.json`（氛围感/高级感/唯美/仿佛…）即违规：
  只写摄影机拍得到的可观察描述，不写心理活动，主观模糊词等于没描述。

**提示词导出**
- `scripts/prompt.py <slug> --episode N [--scene K] [--mode image|video] [--write]`
  把锚点 + 卡片字段 + 人物形象四件套拼成可直接粘贴的生图/生视频提示词（含 9:16、保持项、负向词）。
- 红线：`must_not_happen` / `must_not_know` / `hidden` 结构性排除，永不进入提示词。

### C11 人物描述缺失（QC）
- 人物卡必须有 `persona`（个性）/ `appearance`（外表）/ `wardrobe`（穿着）/ `signature`（特征），每项 ≥6 字。
- 剧本中每个角色**本集首次出场**的那一场，必须有其 `【人物】` 行：
  `【人物】老周｜个性：…｜外表：…｜穿着：…｜特征：…`
- 四要素缺一、或内容只有一两个字，即违规。同一集只写一次，后续场次不重复。
- 在场人物行里的显示名要能对上人物卡（`name` / 括号前基名 / `aliases`），对不上记 W10。

### C12 节拍动作与台词（QC，为竖屏短视频服务）
设计依据：上游《剧本交付要求 v1》+ 业界「一句一镜」实践（详见 stage-script.md）。

- **C12-beat-action**：每个【节拍/【末】块 ≥1 条非台词的可拍动作行，且最长一条 ≥6 字。缺 → 违规（节拍是戏剧单位，光说话没有画面）。
- **C12-action-psych**：动作行命中 `config/fuzzy-words.json` 的 `psych_words`（心想/意识到/觉得/犹豫…）→ 违规。心理活动必须转化为可拍动作或交给台词。
- **C12-action-fuzzy**：动作行命中 `fuzzy_words`（氛围感/仿佛/意境…）→ 违规。
- **C12-mixed-line**：动作与台词混行（`老周把鱼塞进她袋子：卡你办…`，前缀 ≥5 字不是角色名）→ 违规。拆成动作行 + `角色：台词` 两行。
- **C12-beat-duration**：节拍标题必须带整数秒时长 `约 X 秒`（如 `【节拍 2 · 冲突升级】约 20 秒`）→ 缺即违规。时长是机器可读事实源，不许让下游按字数猜。
- **C12-speaker**：台词说话人必须解析到人物卡 `name`/括号前基名/`aliases` 或 `bible/extras.yaml` 登记名；禁止多说话人合写（`老周、黄会长：…`）→ 违规。电话/画外写 `老赵（电话）：`，基名登记。
- **C12-action-chain**：动作行用时间串联词（然后/接着/随后/紧接着/最后）或分号 `；` 把多个不相关动作串在一起 → 违规。要切镜就拆镜头（镜头表或 `（切：…）` 显式行）。
- **C12-action-scene**：动作行里写场景标签（含 `｜` 或以 时间：/地点：/光线：/色调： 开头）→ 违规。地点时间光线色板归【场景】说明块。

### C13 时长与镜头表（QC，v1 硬闸门）
- **C13-scene-sum**：每场 script.md 节拍时长之和 ≠ 场景卡 `estimated_seconds` → 违规。
- **C13-episode-sum**：全集节拍时长之和偏离 `project.yaml seconds_per_episode` 超过 ±2% → 违规。
- **C13-beats-missing**：`episodes/eNN/beats.yaml`（机器可读节拍/镜头表）缺失 → 违规。
- **C13-beats-sync**：beats.yaml 与 script.md 不同步（节拍数、`duration_sec`≠标题时长、`marker`≠节拍名、台词 speaker/text 逐条不一致、场景 `estimated_seconds`≠Σ节拍）→ 违规。

### C14 镜头表质量（QC）
- **C14-shot-duration**：每个镜头 `duration_sec` 须 4–10 秒；Σ 镜头时长 = 所属节拍 `duration_sec`；同一连续动作超 10 秒必须标 `segment: {index, total, continuation: true}` 续拍分段，而不是改写成新动作。
- `beat_id`/`shot_id` 全局唯一（场景前缀编码，如 e01-sc01-b2-s1）。
- **C14-shot-enum**：景别、机位、视角、转场必须落在标准枚举内。
- **C14-focus-char**：锁定视觉焦点人物必须存在于人物卡中。
- **C14-prop-delta**：道具流变标注必须在场景卡 props 登记。

### C15 竖屏景别与对白（QC，短视频最优实践）
- **C15-far-shot-ratio**：全片远景/全景镜头总时长在全集中占比不得超过 25%。竖屏 9:16 画幅应以中近景/特写为主，过多远景造成人像与微表情过小，严重伤害手机端留存率。
- **C15-dialogue-shot**：重要交锋台词（单句 $\ge 12$ 字）所在镜头严禁为“远景”。保证核心对白交锋时观众能看清角色面部表情与发音嘴型。

### C16 机位运镜与时长（QC，短视频最优实践）
- **C16-duration-motion-match**：单镜头时长 $\le 4$ 秒严禁声明“环绕”运镜。物理时间不足以平稳完成环绕，易造成画面剧烈眩晕失控。

### C17 节拍上限与长镜头动态（QC，短视频工业硬关卡）
- **C17-beat-duration-cap**：单节拍时长严禁超过 5 分钟 (300s)；短剧严防单节拍戏剧拖沓停滞。
- **C17-shot-duration-dynamic**：单镜头时长超过 5 秒（如 6.0s、7.0s）时，严禁静止固定机位且无台词/道具流转；超 5s 镜头必须配置纵深推镜头（Push）、手持呼吸移镜头（Track）或核心动作对白，杜绝画面停滞造成手机端用户流失。

### C18 前 3 秒生理学奇观契约（QC，短视频完播生死线）
- **C18-three-second-hook**：全片开场第 1 镜头时长严格 $\le 4$ 秒，且景别严禁为“远景”；必须在手机第 1 屏（前 3 秒）内呈现具有极高辨识度的特写、近景或视听冲突爆点，杜绝慢热散步开场。

### C19 剧本全要素表演时长控制（QC，业界短剧工业测算硬关卡）
- **C19-script-duration-tolerance**：剧本全要素表演时长估算模型（对白纯字数 / 4.2字/秒 + 标点微停顿 × 0.3s + 动作行数 × 3.5s/行）偏离全片目标时长（如 90s）严禁超过 $\pm 15\%$（即允许区间 76.5s ~ 103.5s）。彻底杜绝传统剧本虚标时长、实际拍摄严重超载或严重缺量的质量失控。

### C20 短视频单句台词上限封顶（QC，高频切分原则）
- **C20-single-dialogue-cap**：角色单句对白有效汉字（扣除提示后）严禁超过 25 字。竖屏短视频手机端观众注意力极易疲劳，严禁长篇说教与演讲式大段台词，超 25 字必须拆分为短句或插入动作反打打断。

### C22 台词纯净与动作镜头彻底解耦（QC，短视频视听工业铁律）
- **C22-dialogue-clean**：台词行中严禁夹带任何动作、道具流转或副语言描述（如 `老周：（甩掉纸屑）...` 属严重违规）。台词必须保持语言完整纯粹，动作描述必须独立成行并与摄影机机位/镜头画面紧密结合。精准服务于短视频分镜切片、配音录制（TTS）与镜头蒙太奇剪辑。

### C29 场景视角关系（QC，split-POV / 整体→局部）

设计依据：`docs/scene-relations-best-practices.md` 第 5 章。

- **C29-pov**：每场（含第一场）必须写视角声明 `pov`（视角人物 id 或 camera）、`pov_level`（macro 全景格局/micro 局部点位/medium 中景）、`pov_note`（≥8 字：谁在看、看哪一侧、看什么层级）。
- **C29-pov-type**：第二场起 `scene_link.pov_type` 必填，枚举 `whole_to_part`（本场是上一场的局部视角）/`same_pov`（同视角顺延）/`other_side`（对立面视角重看）/`parallel`（同时平行）。
- **C29-anchor**：`shared_anchors` ≥2 条；每条锚点必须同时出现在上一场与本场的场景描述/道具清单（双向 2-gram 校验）——锚点是 AI 生成的逐字复用材料，对不上就是假共享。
- **C29-delta**：`pov_delta` ≥8 字且必须写"本场视角多看到的具体事实"，禁用"更紧张/更细腻"类空泛词。
- **C29-beats**：beats.yaml 场景级投影 `pov_type`/`shared_anchors`，与卡片一致。
- **C29-script-line**：script.md 每场有【视角】行（人物｜层级｜多看到什么）；第二场起【场接】含「视角关系」段且与卡片 `pov_type` 对得上。

### C30 场景树与道具关联（QC）

设计依据：`docs/scene-relations-best-practices.md` 第 7 章。

- **C30-tree**：`bible/scenes.yaml` 的 `parent` 必须指向已登记场景、不得成环、不得孤儿；场景卡 `scene_ref` 必须命中树节点。
- **C30-scene-prop**：卡片 `props` 必须登记在 `bible/props.yaml`（道具唯一事实源）；`props.yaml.owner_scene` 必须位于该场景或其子树。
- **C30-char-prop**：人物卡 `props_owned` 与 `props.yaml.owner_char` 双向一致；`signature` 中提到的随身物未登记 → WARN。
- **C30-pov-tree**：`pov_type=whole_to_part` 时，本场 `scene_ref` 必须是上一场 `scene_ref` 的子孙节点。

### C31 转场关键词与声音桥（QC，启用即校验）

设计依据：`docs/scene-relations-best-practices.md` 第 5.7 / 9 / 10 章。
门控：本集任一 `scene_link` 声明 `transition_token` 或 `audio_bridge` 即启用；未启用时静默跳过，不强求旧数据。

- **C31-token**：`scene_link.transition_token` 必须在四词白名单
  （`Cut to` / `Camera cut to` / `Shot Switch` / `Camera switching`）；缺失或越界即违规。
- **C31-audio**：`scene_link.audio_bridge` 必须在枚举 `j_cut/l_cut/continuous/none`；缺失或越界即违规。
- **C31-parallel**：`pov_type=parallel` 但未声明 `audio_bridge` → WARN（交叉剪辑必须靠声音桥缝合）。

### C32 场景描述无人物描述（QC）

场景描述（卡片 `scene_description` / 剧本【场景】行 + 描述段）只写摄影机拍得到的可观察事实；
人物只以「在场」出现，人物名、动作、形象穿着表情一律留给【人物】卡/【人物】行/【节拍】。
确定性三层扫描（词表见 `config/scene-qc.json`）：

- **C32-desc**：命中人物描述标志词（形象/五官/穿着/表情/神态/服装等，
  `char_desc_markers`，含「马甲」「围裙」「西装」等）→ BLOCKER。
- **C32-name**：命中人物卡 `name`/括号前基名/`aliases`（动态读取人物卡，禁止写死）→ BLOCKER；
  名字后紧跟地名指示词（`char_name_place_suffix`：摊/店/铺/馆/屋/档口/市场，
  如「老周鱼摊」「老周档口」）视为地名，豁免。
- **C32-action**：同一分句内出现「人物主体 + 动作动词」
  （`action_subjects`：他/她/他们/她们/人群/人流/队伍/路人/摊主/顾客/围观者/有人/谁/大爷/大妈…
  + `action_verbs`：站/走/挤/拎/递/捏/刮/切/看/盯…）→ BLOCKER。
  裸动词无人称主语时不触发（如场景里的「叫卖」「切掉一半」），避免误报。

（人物描述只属【人物】卡/【人物】行；场景描述只写摄影机拍得到的可观察事实）

## 二、警告级（WARN，需用户知情）

### W1 伏笔超期
`status=planted` 且距 `planted_at` 已过 ≥3 集未推进（未变 building/paid）→ 提醒排回收。

### W2 悬念类型单一
最近 3 集 cliffhanger_type 相同（C6 拦相邻，W1 拦连续 3）。

### W3 角色同质化
三角色 voice_samples 的平均句长/句式结构过于接近 → 建议拉开。

### W4 AI 味词
script.md 命中 config/aiisms 高频词（"眼中闪过一丝""不禁""仿佛在诉说着"等）→ 建议润色。

### W5 桥段黑名单
任意产物命中 config/cliches.json → 提醒确认是否有意为之。

### W6 时长标注与表演密度不符
时长事实源是节拍标题的 `约 X 秒`（硬闸门 C13 求和）；W6 只校验**标注合理性**：
按台词 4.5 字/秒 + 动作行 3.5 秒/行估算的 `estimate_seconds()`，偏离标注总时长 >25%
→ 提醒标注与表演密度不符（要么改标注，要么加台词/动作）。

### W11 节拍表演密度与环境变化（QC）
- **W11-action-long**：动作行 >60 字 → 拆成两镜（竖屏单条动作提示上限）。
- **W11-dialogue-dense**：单节拍内连续 ≥5 行台词无动作/反应穿插 → 对白过密，竖屏字幕会吃掉表演，插入动作行。
- **W11-env-change**：节拍动作行全部不含环境/道具状态变化动词（`config/fuzzy-words.json` 的 `env_change_verbs`：亮/灭/响/挤/压/飘…）→ 提醒至少让光线、声音、人流或物件状态变一处；环境是布景时，节拍里必须有变化。

### W12 视听防视觉疲劳（QC，短视频最优实践）
- **W12-shot-variety**：连续 3 个镜头景别完全相同（如连续 3 镜均为中景）→ 触发警告。竖屏快节奏剪辑极易产生单调感，提示创作者交替推进景别与情绪。

### W7 决策未尊重
本阶段产物与 decisions.jsonl 中已 select 的决策冲突且无 `revise` 记录 → 提醒。

### W10 在场人物对不上人物卡
剧本某场在场人物行里的名字，在 `bible/characters/` 里找不到对应 `name` / 基名 / `aliases`
→ 提醒补 `aliases` 或核对名字；未匹配的角色不参与 C11 首次出场检查。

## 三、信息隔离速查（生成剧本时贴在演员提示里）

```
你知道：（knows + believes + suspects 的本场部分）
你绝不知道：（must_not_know 全部）——任何台词、动作不得暗示这些
观众知道但你不知道：（audience 栏）—— 不许利用
```

## 四、校验命令

```bash
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/validate.py <slug> [--stage <阶段>] [--episode N]
```

退出码：0 = 无 blocker（可有 warning）；1 = 存在 blocker。

## 五、上游交付 QC（U-* / DLG-* / FRAME-* / OTS-* / CHAR-* / AXIS-* / PROP-* / AUD-* / SUB-* / PKG-*）

> 对应对外文档：`docs/upstream-story-requirements.md`；对内映射：`docs/qc-upstream-mapping.md`。
> 实现：`scripts/upstream_qc.py`；配置：`config/upstream-qc.json`。

### 运行口径

- `--stage upstream --episode N`：严格模式，命中即 BLOCKER。
- `--stage all`：旧集兼容模式，每集只输出一条 `U-LEGACY-SUMMARY` WARN，不改变退出码。
- `--stage shots`：保持原 C14/C15/C16/C17 口径，不叠加本组规则。
- 规则 26/28 仅在 `exports/eNN/delivery/` 存在时校验；不存在只 WARN。

### 规则表

| 规则 | 编号 | 判定 |
|---|---|---|
| 单集一个转折 | `U1-ONE-TURN` | `beat_type=turn` 恰好 1 个；`turning_shot_id` 命中 |
| 每拍状态变化 | `U2-BEAT-DELTA` | beat 内 `prop_delta.start != end` 或动作含状态动词 |
| 关键信息视觉化 | `U3-VISUAL-INFO` | `information_delta.visualized_in` 命中真实镜头 |
| 揭示后反应 | `U4-REVEAL-REACTION` | `reveal` 下一镜为主角 CU/ECU |
| 前 3 秒钩子 | `U5-HOOK` | 第 1 镜无台词、≤4s、有动作 |
| 不连续解释 | `U6-EXPLAIN` | 连续两拍 `purpose=explain`；全集 explain ≤1 |
| 一回合一镜 | `DLG-SPLIT` | 同 beat 连续台词镜；非 OTS 一镜多说话人 |
| 台词镜 6–8s | `DLG-DUR` | 台词镜时长越界 |
| ≤2 句/≤24 字 | `DLG-LEN` | 句数或汉字数越界 |
| 4s 禁台词 | `DLG-4S` | `duration==4` 且有台词 |
| 只 CU/ECU/OTS | `DLG-SIZE` | 台词镜景别不合规 |
| OTS 四要素 | `OTS-BLOCK` | `ots.*` 四项 + `blocking` + `screen_direction` |
| 口型/画外 | `DLG-OFFSCREEN` | 说话人不在画面且未标 `offscreen` |
| 脸部锚点 | `FRAME-FACE-REF` | CU/ECU 缺 `portrait/face_crop` |
| blocking 同尺度 | `FRAME-BLOCK` | CU/ECU 命中全身/空间词 |
| face_ratio | `FRAME-FACE-RATIO` | 对话镜不在 0.4–0.6 |
| 同场锚点 | `FRAME-ANCHOR` | 同场对话镜 `anchor` 不一致 |
| 母图/光源 | `SCENE-LOCK` | `scene_lock.*` 或 `lighting` 不合规 |
| 角色三锁定 | `CHAR-TRIPLE` | `immutable_description/costume_id/voice_id` 缺失 |
| 视线/轴线 | `AXIS-EYELINE` | 缺 `eyeline/axis_side` 或相邻对话镜同侧 |
| 逐镜道具 | `PROP-PER-SHOT` | 关键道具在镜内缺 `prop_delta.start/end` |
| 原生音频 | `AUD-NATIVE` | `model_policy` 不合规或包内有独立音频 |
| 简体中文 | `LANG-ZH` | `language != zh-CN` 或含英文整句 |
| 每镜 SFX+ambience | `AUD-SFX` | `audio.sfx` / `audio.ambience` 为空 |
| 字幕按镜 | `SUB-PER-SHOT` | cue 数或归属不合规 |
| 包完整 | `PKG-FIELDS` | 交付包缺必填文件 |
| 自检五项 0 | `SELFCHECK-ZERO` | 五项计数任一 >0 |
| 版本可追溯 | `PKG-VERSION` | `manifest` 缺版本/变更/来源 |

### 7 / 25 折中

- 普通镜头：一镜一说话人；A→B 用正反打两镜。
- OTS 同框：允许一镜内 A→B，但 `ots` 四要素必须齐全；字幕按说话人拆条。
- 任何字幕 cue 不得跨镜头。

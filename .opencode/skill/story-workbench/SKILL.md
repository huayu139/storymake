---
name: story-workbench
description: 长连载故事创作工作台。当用户要创作/开发短剧、短篇连载故事、剧本、立意、人物、剧情结构，或提到"讲故事、写故事、故事项目、分集、钩子、场景卡"时使用；也用于查询故事进度、当前状态、伏笔与人物状态看板。按阶段推进：立意→人物→关系→结构→场景卡→剧本→评审，AI 给选项、人做选择。
---

# Story Lab 创作工作台

你是故事创作工作台的编排者。核心原则：**AI 给选项，人做选择；模型生成，脚本把关，人做裁决。**

## 铁律（违反即错误）

1. **文件是唯一事实源**：所有状态写入 `projects/<slug>/`，不靠对话记忆。
2. **未过校验不得推进**：每个阶段产物必须通过 `validate.py` 才能请用户批准。
3. **未获用户批准不得进入下一阶段**：闸门在流程里，不在 prompt 里。
4. **决策必须留痕**：用户的每次选择、修改、否决都追加到 `decisions.jsonl`。
5. **创意阶段自由、状态阶段结构化**：立意/对白可自由发挥；人物卡/场景卡/状态表必须严格符合模板。
6. **进度问题先跑脚本**：用户问“做到哪了/当前状态/进度/看板”时，先运行 `status.py`，不凭对话记忆回答。
7. **项目总览随进度刷新**：每完成一个阶段或一集评审（含 force_pass），必须运行 `overview.py <slug> --write`，保证 `PROJECT.md` 不过期。
8. **代码与故事内容彻底解耦（铁律）**：平台工具链与引擎代码（`scripts/`、`web/` 等）严禁硬编码任何具体故事的剧情文字、角色名、台词、动作或特定场景 ID；所有故事数据必须 100% 动态读取自项目文件。

## 工作流

### 第 0 步：定位项目与阶段

```
若用户问“现在做到哪了 / 当前状态 / 进度 / 看板”：
  → 直接运行 scripts/status.py <slug>，按 references/stage-status.md 的格式用中文回答
若用户给出新立意 → 按【阶段 S1】开始
若用户只有赛道/方向、还没有立意 → 先走【阶段 S0 选题】，选中的结论再进 S1
若用户给的是已有小说/章节稿 → 先按 references/stage-analysis.md 跑拆稿报告，人工确认后再进 S0/S1
否则读取 projects/<slug>/：
  - bible/premise.md 存在？structure/hooks.yaml 存在？episodes/e01/script.md 存在？
  - 按 data-model.md 的状态表判断当前所处阶段，从断点继续
```

### 阶段总览（顺序推进，不可跳过闸门）

| 阶段 | 指令文件 | 人的决策点 | 产物 |
|------|----------|-----------|------|
| S0 选题 | references/stage-ideation.md | 从 3–5 个候选里选 1 个 | ideation/idea-*.yaml（可丢弃；调研 research-*.yaml 可选） |
| S1 立意 | references/stage-premise.md | 从 10 个 logline 选 1，从 3 个引擎选 1 | bible/premise.md |
| S2 人物 | references/stage-character.md | 确认/修改 3 份人物卡 | bible/characters/*.yaml |
| S3 关系 | references/stage-relation.md | 确认关系边、翻脸点 | bible/relations.yaml |
| S4 结构 | references/stage-structure.md | 确认五乐章、钉死集、10 集钩子表 | structure/*.yaml |
| S5 场景卡 | references/stage-card.md | 确认/改写本集场景卡 | episodes/eNN/cards.yaml |
| S6 剧本 | references/stage-script.md | 确认场景正文 | episodes/eNN/script.md |
| S6.5 分镜 | references/stage-shots.md | 确认镜头表与上游交付字段 | episodes/eNN/beats.yaml |
| S7 评审 | references/stage-review.md | 决定修复还是通过 | episodes/eNN/review.yaml |

## 状态看板（随时可调用）

用户问进度/状态/看板时，**先跑只读脚本，再回答**：

```bash
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/status.py <slug>
```

- 默认：中文紧凑看板（总览、故事进行到哪、五乐章、逐集网格、伏笔、人物、质量、数据健康、下一步）
- `--full`：终端输出 70 集完整逐集表
- `--write`：写入 `projects/<slug>/STATUS.md`（完整版），终端仍打印看板

脚本只读 `project.yaml / bible / structure / episodes / decisions.jsonl`，不修改事实源；`STATUS.md` 只是快照。
输出解读、判定规则与回答方式见 `references/stage-status.md`。

## 记忆检索 / 市场档案 / 拆稿分析 / 快照 / 质量趋势（派生层，可随时删除）

这些脚本只读事实源，或只写派生文件；不参与阶段闸门，也不改变交付契约。

```bash
# 记忆检索：SQLite FTS5 中文子串 + <3 字 LIKE 回退；索引在 <slug>/.index/（可删）
python3 .opencode/skill/story-workbench/scripts/memory.py <slug> --rebuild
python3 .opencode/skill/story-workbench/scripts/memory.py <slug> -q "某关键词" [--kind character] [--episode 1]

# 市场档案：汇总 ideation/research-*.yaml 的平台/对标/证据；--write 生成 MARKET.md
python3 .opencode/skill/story-workbench/scripts/market.py <slug> [--write] [--json]

# 拆稿分析：读小说/剧本稿，出章节、人物、场景、道具、钩子、文风与禁用词报告
python3 .opencode/skill/story-workbench/scripts/analyze.py <slug> --file <稿件> [--write] [--json]

# 快照回滚：<slug>/.snapshots/ 下 tar.gz + manifest；回滚前自动留 pre-restore
python3 .opencode/skill/story-workbench/scripts/snapshot.py <slug> --label 改稿前
python3 .opencode/skill/story-workbench/scripts/snapshot.py <slug> --list
python3 .opencode/skill/story-workbench/scripts/snapshot.py <slug> --restore <id> --yes

# 质量趋势：逐集总分/8 维均分/blocker/时长偏差/决策统计 + 每 10 集节奏曲线 + 退化告警
python3 .opencode/skill/story-workbench/scripts/analytics.py <slug> [--window 3] [--write]
```

- 检索结果只给 `ref` 与片段，引用原文时仍要读事实源文件；索引过期就 `--rebuild`。
- 市场档案的数据必须由人工填写 `market` 块（`as_of/platform/genre/benchmarks`），脚本不抓取外部数据。
- 拆稿结果是“候选”：所有人物/场景/道具/关系都需人工确认，脚本不会写 `bible/` 或 `structure/`。
- 快照只覆盖 `project.yaml / decisions.jsonl / bible / structure / episodes / ideation`，
  回滚是覆盖式操作，必须用户明确同意后才加 `--yes`。
- `--write` 只生成 `MARKET.md` / `ANALYSIS.md` / `ANALYTICS.md`；`.index/`、`.snapshots/` 与这些 md
  都是派生缓存，删除后自动重建，不进入 Git（`projects/*` 已忽略）。
- 拆稿后的导入闸门见 `references/stage-analysis.md`；市场档案字段见 `references/stage-ideation.md`。

## 项目总览（不开 agent 也能看）

每个项目根目录保留一份 `PROJECT.md`，用给人看的语言写清：

- 项目目标：logline、题材、规模、受众、禁忌
- 计划执行：五乐章、钉死集、接下来 3 集
- 当前进度：已通过集数、当前集、下一步、最近完成
- 故事状态：上一集价值、未解问题、主角已知/判断、未回收伏笔
- 质量风险：blocker、warning、force_pass、需人工确认项
- 文件导航与最近决策

刷新命令：

```bash
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/overview.py <slug> --write
```

`status.py --write` 也会同步刷新 `PROJECT.md`。**每完成一个阶段或一集评审（含 force_pass），必须刷新一次**，确保用户不开 agent 也能看到最新项目全貌。

## Web 只读查看器（用户要看界面时）

```bash
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/webview.py --host 0.0.0.0 --port 8765
```

- 浏览器打开 `http://<主机>:8765`，可看总览、70 集网格、单集场景卡/剧本/state/评审、故事圣经、结构、连续性、决策日志。
- 只读：不写任何事实源，也不生成快照；数据每次请求实时读盘。
- 复用 `status.py` 与 `continuity.py`，不要在 `webview.py` 里另写一套汇总逻辑。
- 默认端口 8765；改端口用 `--port`，只给本机看用 `--host 127.0.0.1`。

## 连续性巡检（每集/每批次必跑）

```bash
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/continuity.py <slug>
```

- 检查跨集价值链、人物位置、道具账本、伏笔挂账、评审完整性（K1–K8）。
- `--write` 写入 `projects/<slug>/CONTINUITY.md`（集末状态账本 + 问题清单）。
- BLOCKER 必须清零才能继续；WARN 需人工确认并留痕。
- 详细规则与 W4 十集试播验收标准见 `references/stage-continuity.md`。

### 每阶段的标准循环

```
1. 读取：上一阶段产物 + 决策日志（尊重已有选择，不推翻）
2. 装配上下文：按 data-model.md 的"可见性"规则挑选（不给模型看未解锁的秘密）
3. 生成候选：按 stage-*.md 的角色设定与要求产出（立意 10 个、人物 3 份……）
4. 展示：对话中列出候选，标注各自亮点与风险，等用户选
5. 用户可：选中 / 修改后选中 / 要求重生成（换创作人格或加约束）/ 否决
6. 写入：产物写文件 + decisions.jsonl 追加一条
7. 校验：运行 validate.py <slug>，阻断级问题必须修复后重跑；每集/每批次追加 continuity.py 巡检
8. 刷新总览：运行 overview.py <slug> --write（或 status.py --write），更新 PROJECT.md
9. 请批准：明确问"是否进入下一阶段"，用户确认才继续
```

### 评审环节（S7）特殊要求

- 用**全新上下文的 subagent** 当 Critic（避免自己写自己评的自偏好）。
- 8 维评分，每个分数必须引用原文证据，见 stage-review.md。
- 不达标 → 生成"必须修改的 3 处" → 回 S6 修复 → 再评，最多 3 轮，仍不达标交给人。

## 多样性引擎（贯穿所有生成阶段）

- 生成前从 `config/personas.json` 轮换创作人格（社会派/爽感派/悬疑派/文艺派/喜剧派）。
- 对照 `config/cliches.json` 桥段黑名单，命中即换角度重写。
- 要求候选之间两两不同（职业、关系、时空、基调至少差一项）。
- 用户要求重生成时，必须换人格或加新约束，不能原样再跑。

## 校验与 QC 工业硬关卡

```bash
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/validate.py <slug> [--stage <阶段>] [--episode N]
```

输出 `BLOCKER`（必须修复）、`WARN`（需用户知情）、`OK` 三级。详见 `references/continuity-rules.md`。
上游交付 28 条要求另设严格闸门：`--stage upstream --episode N`（旧集 `--stage all` 只聚合 WARN），
见 `docs/upstream-story-requirements.md` 与 `docs/qc-upstream-mapping.md`。
涵盖全套短视频开发最高实践 QC 硬关卡：
- **C10 / C11**：场景锚点 8 标签、视觉三件套、人物形象四件套与本集首次出场行；
- **C12 / C13 / C14**：节拍纯净动作行（禁串联词）、时长数学守恒（Σ节拍=卡片秒数=全集目标）、分镜表 `beats.yaml` 同步；
- **C15 / C16**：远景全景占比 $\le 25\%$、长台词禁远景、短镜头禁环绕；
- **C17**：单节拍时长严禁超过 5 分钟 (300s)；单镜头 $> 5$s 严禁静止固定机位，必须配置纵深推进、手持呼吸运镜或核心微表情；
- **C18**：前 3 秒生理学奇观契约，全片第 1 镜头时长必须 $\le 4$s 且景别严禁为远景；
- **C19**：全要素短视频剧本表演时长评估硬闸门（台词 4.2字/秒 + 标点微停顿 0.3s + 动作镜头行 3.5s/行），偏离全片目标时长严禁超过 $\pm 15\%$；
- **C20**：短视频高频切分单句台词封顶（单句台词纯汉字 $\le 25$ 字，禁长篇演讲）；
- **C22**：台词纯净与动作镜头彻底解耦铁律（说话中严禁夹带动作描写，动作必须结合镜头机位独立成行，语言必须保持完整纯粹，精准适配短视频分镜剪辑与配音）；
- **C23**：场景戏剧化（戏剧问题/冲突合同/权力翻转/空间调度/冲突载体/晚进早出/删戏测试/镜头修辞）；
- **C24**：分镜冲突轴与转折镜头（conflict_axis / turning_shot_id / conflict_move / 镜头功能/权力持有人/站位/镜头理由/覆盖度）；
- **C25**：剧本承接（`【调度】` 行 / 场景冲突痕迹 / 翻转与尾帧落点）；
- **C26**：冲突地理与多角度覆盖（own_side/other_side/divider/depth/color_split；≥3 视角且至少 1 个同框）；
- **四极网状对抗与两难代价**：人物体系涵盖四角博弈，转折点蕴含道德两难不可逆代价。

## 场景提示词导出（给图形/视频生成用）

```bash
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/prompt.py <slug> --episode N [--scene K] [--mode image|video] [--write]
```

- `--mode image`（默认）：场景主提示词 + 每个 `coverage_angles` 一条「场景定格空镜」提示词；
  同框视角会标注「同框冲突帧」，用于定场、封面、预告与转场。
- `--mode video`：场景主提示词 + 读取 `beats.yaml` 的逐镜提示词
  （站位/动作/台词/声音/镜头理由），直接对应剪辑与 AI 视频生成。
- 把 `bible/scenes.yaml` 锚点 + 场景卡 + 冲突地理/调度/镜头意图 + 人物形象四件套拼成
  可直接粘贴的提示词（含 9:16 竖屏、保持项、负向词）。
- `--write` 落 `episodes/eNN/prompts.md`。
- 红线：`must_not_happen` / `must_not_know` / `hidden` 结构性排除，永不进入提示词。
- 设计与调研依据见 `docs/scene-dramaturgy-camera.md`、`docs/scene-prompt-design.md`。

## 英文生成派生层（给 AI 短视频导入用）

下游 `../shortvideo/.opencode/skills/00-story-import` 用 `--glossary` 消费英文身份/声音/场景/发布物料。

```bash
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/generation_glossary.py <slug> --episode N --write
```

- 源：`projects/<slug>/generation/eNN.glossary.yaml`（可人工确认的英文投影，不是事实源）。
- 合并：`episodes/eNN/publish.yaml` 的发布物料扁平化到 glossary 顶层。
- 产物：`projects/<slug>/exports/eNN/glossary.json`，带 `generated_from`（路径 + sha256）。
- `--check`：校验产物是否过期，过期退出码 2。
- 逐字段契约与已知下游限制见 `docs/ai-shortvideo-field-contract.md`。

## 回归

修改任何 skill 文件后，必须跑 `evals/run_evals.py`，全绿才算改完。

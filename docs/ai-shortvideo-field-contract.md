# AI 短视频导入字段契约（storymake → shortvideo/00-story-import）

> 版本：v1.0 · 2026-11-26
> 上游：`projects/<slug>/`（事实源）
> 下游：`../shortvideo/.opencode/skills/00-story-import`（导入）、01-brief、02-script、03-characters、04-storyboard、05-assets、06-clips、07-assembly、08-delivery
> 验证素材：`projects/cha-wu-ci-ren/episodes/e01/`（平台定型前唯一测试集）
> 相关：`docs/deliverables.md`（文件级交付契约）、`.opencode/skill/story-workbench/references/data-model.md`（字段样例）

---

## 0. 这份文档解决什么

00-story-import 对上游做 204 字段对账：**57 直接用 + 66 转写 + 81 无对应**。
数字本身不是问题；真正影响成片的是下面四类：

| 类型 | 表现 | 后果 |
|---|---|---|
| **有位置、没数据** | `sound`、`start_state/end_state`、`costume_ids`、`prop_delta`、`segment` 在 10 集里都是 0 条 | 导入已经支持，却永远走通用兜底 |
| **有数据、没消费** | 44 个 A 类字段只写进 `source-constraints.json`，04/05/06 输入清单不含它，承诺的 DR-07 未实现 | 导演层白写，只存不读 |
| **完全没有** | 角色英文视觉身份、音色画像、镜头级英文动作、发布物料、道具/场景英文锚点 | 03/04/05/06 的共同瓶颈 |
| **语义错误** | `beat_type` 机械填位置、`screen_direction/eyeline` 模板句、`scene_link` 被覆盖、钩子文案被截断 | 跨镜连续性、钩子、AI 生成重复 |

本契约把每一项落到**字段名 / 现状 / 落点 / 优先级 / 验收标准**，并明确哪些由上游补、哪些必须下游配合。

---

## 1. 三层数据模型（先分清职责）

```text
事实源层（人工/工作台维护，中文为主）
  projects/<slug>/project.yaml
  projects/<slug>/bible/{characters,scenes,props,relations}.yaml
  projects/<slug>/episodes/eNN/{cards,beats,state,review}.yaml
  projects/<slug>/episodes/eNN/script.md
  projects/<slug>/episodes/eNN/publish.yaml        ← 本契约新增
        │
        │  通用导出器（不硬编码剧情）
        ▼
生成派生层（英文为主，可人工确认，可重建）
  projects/<slug>/generation/eNN.glossary.yaml      ← 本契约新增（源）
  projects/<slug>/exports/eNN/glossary.json         ← 本契约新增（产物）
        │
        │  00-story-import --glossary
        ▼
下游工程层
  02-script/script.json + prompt-intent.json
  03-characters / 04-storyboard / 05-assets / 06-clips / 07-assembly / 08-delivery
```

**铁律**

1. `bible/` 与 `episodes/` 仍是唯一事实源；`generation/` 只是可重建的英文投影，不反向改写事实源。
2. 派生产物必须带 `generated_from`（源文件哈希），源变了才提示重建，避免手改漂移。
3. 工具链严禁硬编码任何具体剧情（角色名、道具名、台词、场景 id）；导出器只做“读文件 + 结构映射”。
4. 未知字段下游只报告、不阻断；上游只增不改。

---

## 2. 字段清单（按优先级）

### P0 · 不补就很难出好片

| 字段 | 现状 | 落点 | 验收标准 |
|---|---|---|---|
| 角色英文视觉身份 | 只有中文 `appearance/wardrobe/signature`；导入退化成 “A recurring protagonist…” | `generation/eNN.glossary.yaml` → `characters.<id>.immutable_descriptor / fixed_short_descriptor / appearance / costume_id / consistency_anchors` | 导入后 4 个角色描述两两不同，且含年龄/体型/服装/标志动作；`fixed_short_descriptor` 不是 `the protagonist` |
| 角色音色画像 | `voice_id=""`，`voice_style="urban Mandarin, conversational"` | 同上 → `voice_name / voice_style / voice_description`；`voice_id` 由 03 绑定运行时音色 | `voice_description` 为英文、可执行（音高/语速/口音/情绪）；03 必须能从预设映射到真实 `voice_id` |
| 镜头级英文动作/画面 | `prompt_intent.image/video` 是中文，与 `prompt_language=en` 矛盾 | `beats.yaml` 新增可选 `action_en` / `image_prompt_en`；`generation` 层提供逐镜英文 | 导入后 intent 中不再出现中文；同一 `beat_type` 的不同镜头描述不同 |
| 镜头级声音 | `sound` 文档有、数据 0 条 → `sfx=[]`、`ambience="market ambience"` | `beats.yaml` `shots[].sound.{sfx[],ambience}`；`glossary.sfx/ambience` 中文→英文映射 | 每个镜头 `sfx` 非空且与该镜动作对应；`ambience` 来自 `scenes.yaml.ambience` 或本场差异 |
| 发布物料 | 完全没有；导入硬编码 `#菜市场`、`第N集：剧名` | `episodes/eNN/publish.yaml` → `glossary.cover_text/post_copy/hashtags/comment_pin/cta` | `release_package` 六字段全部来自 `publish.yaml`，无硬编码 |
| 道具/场景英文锚点 | `name_en` 靠规则猜、`material="physical prop"`、`establishing_prompt=""` | `glossary.props.<id>.{name_en,material,look,keywords}`、`glossary.scenes.<sid>.{location_en,lighting,palette,set_dressing,atmosphere_en}` | 每个出场道具 `name_en` 不是 id 替换；`material` 不是 `physical prop`；场景 `lighting` 五要素齐全 |

### P1 · 明显降低生成质量

| 字段 | 现状 | 落点 | 验收标准 |
|---|---|---|---|
| 场景起止状态 | 文档 §3.9 有，数据 0 条 | `beats.yaml` 场景级 `start_state/end_state`（`{prop_id: 状态}`） | 导入后 `scene.start_state/end_state` 非空，`prop_delta` 可推导 |
| 表演层 | 无 `emotion/expression/performance_beat/pace` | `beats.yaml` `beats[].pace`、`shots[].emotion/expression` | 导入后 `beat.emotion/pace`、intent `action.performance_beat/expression` 不再是固定值 |
| 镜头语言 | 只有 `shot_size/camera_motion/angle/blocking` | `beats.yaml` `shots[].lens/dof/composition`（可选） | 04 能直接取到三字段，不再靠猜 |
| 场景空间锚点 | `scenes.yaml` 只有散文 `space/vertical` | `bible/scenes.yaml` `landmarks[]`（≥2 远景刚性锚点 + 近景道具锚点） | 04 `scene_lock`、SB-14 有机器可读锚点 |
| 场间衔接扩展 | `cards.scene_link` 16 键，`beats.yaml` 只投 7 键 | `beats.yaml` 同步 `space/time/audio_bridge/pov_delta/relation/relation_note/power_shift/transition_token/audience_gain` | beats 与 cards 的 `scene_link` 键集合一致或做 union |
| 枚举映射 | M6 只登记 `shot_size/camera_motion` | 平台输出 canonical `angle/transition`；下游补 M6 | 新值不落入 D 类人工转写 |
| 服装/续拍/道具迁移 | 文档有，数据 0 条 | `shots[].costume_ids`、`shots[].segment`、`shots[].prop_delta` | 换装、>10s 续拍、道具状态变化可导入 |

### P2 · 决定“像不像成片”

| 字段 | 现状 | 落点 | 验收标准 |
|---|---|---|---|
| 逐镜信息差/验收约束 | `information_delta/must_*` 只在场景级 | 镜头级 `reveal/hidden/must_happen/must_not_happen` | DR-07 能逐镜扫描（需下游实现） |
| 关系/调度/覆盖机位 | 只进 `source-constraints` | 场景级结构化 `relations/staging/coverage_angles/camera_plan` 给 04 | 04 输入清单包含并实际使用 |
| 字幕提示 | 只有台词文本 + `delivery/pause_sec` | `subtitle_hint`、行内断句/强调 | 07 字幕断句稳定 |
| 项目级生成元数据 | `platform/genre` 是自由文本 | `project.yaml` 显式 `aspect_ratio/dialogue_mode/style_id/visual_style/target_platform` | 导入不再靠 M1/M2 猜 |
| 调色分组 | 无 | `scenes.yaml` `grade_group` | 07 配光统一 |
| 双人镜角色列表 | `focus_char` 单值 | `shots[].characters[]` + `focus_char` | 双人镜能登记两个主体 |

---

## 3. `publish.yaml` 契约（新增）

```yaml
# projects/<slug>/episodes/eNN/publish.yaml
episode: 1
title: "第 1 集标题"
cover_text: "封面大字（≤12 字，冲突/悬念）"
post_copy: "发布正文（2–3 句，含钩子与价值承诺）"
hashtags:
  - "#话题1"
  - "#话题2"
comment_pin: "置顶评论（引导互动，一句问句）"
cta: "关注引导（一句，带下一集钩子）"
next_episode_hint: "下一集悬念（一句）"
```

- 全部字段可选；缺失时下游回落通用值，但**必须显式报告**，不得静默硬编码。
- `hashtags` 至少 3 个，必须与本集内容相关；禁止跨集复用同一组。
- `cover_text` 与 `hook` 分离：封面是点击理由，hook 是前 3 秒画面。

---

## 4. `beats.yaml` 回填契约

### 4.1 场景级

```yaml
scenes:
  - scene_id: eNN-scNN
    screen_direction: "左/右/前/后 的主体站位与人流方向（真实轴线，禁止模板句）"
    eyeline: "谁看谁、看哪里、何时移开（真实视线关系，禁止模板句）"
    start_state: { <prop_id>: "本场开始时的状态" }
    end_state:   { <prop_id>: "本场结束时的状态" }
```

- `screen_direction/eyeline` 必须能回答“轴线在哪、谁在画左/画右”，否则 DR-05/180° 校验形同虚设。
- `start_state/end_state` 的 key 必须是 `bible/props.yaml` 已登记 id；值是可观察状态。

### 4.2 镜头级

```yaml
shots:
  - shot_id: eNN-scNN-bN-sN
    sound:
      sfx: ["该镜动作直接产生的声音", "…"]
      ambience: "本场环境底噪（可继承 scenes.yaml.ambience）"
    # 可选
    emotion: "情绪词"
    expression: "面部/身体表演"
    lens: "35mm"
    dof: "shallow"
    composition: "主体位置 + 留白 + 字幕安全区"
    costume_ids: [<character-id>]
    prop_delta: { prop_id: <prop-id>, from: "…", to: "…" }
    segment: { index: 1, total: 2, continuation: true }
```

- `sfx` 禁止空数组；无物理音效的镜头写“静场/呼吸/远处环境”也要给一条。
- `ambience` 优先继承 `scenes.yaml.ambience`，本场有差异才覆盖。

---

## 5. `generation/eNN.glossary.yaml` 契约（英文派生层）

> 源文件；由 `scripts/generation_glossary.py` 导出为 `exports/eNN/glossary.json`，供 00-story-import `--glossary` 使用。

```yaml
schema_version: "1.0"
project: <slug>
episode: 1
generated_from:            # 由导出器自动填，手写时可留空
  - bible/characters/*.yaml
  - bible/scenes.yaml
  - bible/props.yaml
  - episodes/e01/cards.yaml
  - episodes/e01/beats.yaml
  - episodes/e01/publish.yaml

characters:
  <character-id>:
    immutable_descriptor: "年龄 + 体型 + 面部 + 固定服装 + 标志动作，一段英文"
    fixed_short_descriptor: "the weathered fishmonger"   # 替换提示词里的 the subject
    appearance: "英文外貌"
    costume_id: "<id>-costume"
    consistency_anchors: ["…", "…", "…"]
    voice_name: "英文名"
    voice_style: "英文音色/语速/口音"
    voice_description: "英文可执行描述"
    # voice_id 留空：由 03 从运行时音色表绑定

props:
  <prop-id>:
    name: "中文名"
    name_en: "英文名"
    aliases: ["同义 id / 中文别名"]
    material: "glass and steel"
    look: "英文外观锚点（逐字进提示词）"
    keywords: ["…"]

scenes:
  sNN:                     # 与 script.md 场景序号一致
    scene_ref: <scene-ref>
    location_en: "英文地点"
    lighting:
      source: "hard overhead incandescent"
      quality: "hard"      # soft / hard
      direction: "top-down"
      color_temperature_k: 3000
      contrast: "high"     # low / medium / high
    palette: "concrete grey, warm amber, plastic red"
    set_dressing: ["…"]
    atmosphere_en: "…"
    screen_direction: "left_to_right"

style:
  medium: "live-action vertical short drama"
  palette: "…"
  grain: "fine 35mm grain"
  style_instruction: "…"
  material_negative_prompt: "…"

# 中文 → 英文映射（导入侧按原文查表，查不到才走通用兜底）
sfx:
  "<中文音效>": "<english sfx>"
ambience:
  "<中文环境音>": "<english ambience>"

release:
  cover_text: "…"
  post_copy: "…"
  hashtags: ["#…"]
  comment_pin: "…"
  cta: "…"
  hook_type: "悬念提问"
```

### 5.1 下游读取口径（已实测）

| glossary 键 | 下游行为 |
|---|---|
| `characters.<id>.*` | 02 草稿直接使用；`immutable_descriptor` 进 DR-01 一致性校验 |
| `props.<id>.*` | `name_en/material/look` 进 script.json；`aliases` 用于 prop id 归一 |
| `scenes.sNN.*` | `location_en/lighting/palette/set_dressing/atmosphere_en` 进 prompt-intent |
| `style.*` | 原样写入 `prompt-intent.style` |
| `sfx` / `ambience` | beats.yaml 路径下按中文原文查表翻译 |
| `release.*` | 进 `script.release_package`（`cta`/`hook_type` 在草稿层读取） |
| `beats.<sNN-bN>.*` | **仅 script.md 回退路径生效**；beats.yaml 路径当前不读，见 §7 |

---

## 6. 验收标准（e01）

```bash
# 1) 上游自检
/home/jaskon139/tools/miniconda3/bin/python3 .opencode/skill/story-workbench/scripts/validate.py \
  cha-wu-ci-ren --stage cards  --episode 1
/home/jaskon139/tools/miniconda3/bin/python3 .opencode/skill/story-workbench/scripts/validate.py \
  cha-wu-ci-ren --stage script --episode 1
/home/jaskon139/tools/miniconda3/bin/python3 .opencode/skill/story-workbench/scripts/validate.py \
  cha-wu-ci-ren --stage shots  --episode 1
/home/jaskon139/tools/miniconda3/bin/python3 .opencode/skill/story-workbench/scripts/validate.py \
  cha-wu-ci-ren --stage scene  --episode 1

# 2) 导出派生层
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/generation_glossary.py \
  cha-wu-ci-ren --episode 1 --write

# 3) 导入侧内存验证（不写下游项目）
cd ../shortvideo
PYTHONPATH=src .venv/bin/python - <<'PY'
from pathlib import Path
from shortvideo.story.reader import StorySource
from shortvideo.story.drafts import build_script
src = StorySource(root=Path('../storymake'), slug='cha-wu-ci-ren')
ep = src.load_episode(1)
glossary = __import__('json').loads(Path(
    '../storymake/projects/cha-wu-ci-ren/exports/e01/glossary.json'
).read_text())
script, intent = build_script(src, ep, 'uc-e01', profile='drama',
                              episode_target=90, glossary=glossary)
PY
```

**通过条件**

- 四个 stage 均 `0 blocker`（warn 允许，但不得新增）。
- 导出器幂等：重复运行 `glossary.json` 字节一致。
- 导入后：
  - 4 个角色 `immutable_descriptor` 两两不同，`fixed_short_descriptor` 非角色名词；
  - 每个镜头 `audio.sfx` 非空，`audio.ambience` 不是 `market ambience`；
  - `release_package` 六字段来自 `publish.yaml`；
  - 道具 `name_en` 不是 id 替换，`material` 不是 `physical prop`；
  - 场景 `lighting` 为结构化对象，`palette` 非默认值。

---

## 7. 已知下游限制（需 shortvideo 侧配合）

> 这些不是上游能单独修的，记录在此避免“上游补了却没生效”。

1. **`ACTION_BY_TYPE` / `SFX_BY_TYPE` / `AMBIENCE_BY_TYPE` 硬编码**
   `beats.yaml` 路径的英文动作、音效兜底来自 `src/shortvideo/story/drafts.py` 的常量表，且含具体剧情词（市场/红纸/秤/卡）。
   → 下游应改为：优先读 `beats.yaml` 的 `action_en/image_prompt_en` 或 `glossary.beats`，常量表只做最后兜底且保持抽象。

2. **`glossary.beats` 在 beats.yaml 路径未生效**
   `_gbeat` 只在 `compose_beats`（script.md 回退）里调用；`compose_from_beats_yaml` 未读。
   → 下游应在 beats.yaml 路径也查 `glossary.beats.<sNN-bN>`。

3. **DR-07 未实现**
   `source-constraints.json` 写出的 `must_not_happen/must_not_know/never_say` 没有 QC 消费。
   → 下游补 DR-07，并让 04/05/06 输入清单包含 `source-constraints.json`。

4. **`scene_link` 覆盖而非 union**
   `beats.yaml` 的 `scene_link` 优先，`cards.yaml` 的扩展键会被丢弃。
   → e01 已把 16 键全部投影到 `beats.yaml`；其余集仍是 7 键。下游应改 union（或上游按 Phase 1 批量投影）。

5. **`hook.text` 用首拍动作截断**
   `structure/hooks.yaml.question_raised` 未被使用。
   → 下游优先用 `question_raised` 作为 `hook.text`。

6. **`prompt-intent` schema 与草稿不一致**
   `shotIntent.additionalProperties=false`，但草稿额外输出 `camera/color/audio`；
   `styleOverride` 只允许 6 个键，`glossary.style` 多了会校验失败。
   → 下游二选一：扩 schema 或收敛草稿输出。

7. **`approved` 与阈值口径**
   存在 `verdict: approved` 但 `total < threshold` 的集。
   → 下游明确：`approved` 必须 `total >= threshold`，强制通过单独标记。

8. **`script.json` 的镜头音效仍是中文**
   `compose_from_beats_yaml` 只把 `sound.sfx/ambience` 翻译进 `prompt-intent.json`；
   `script.json` 的 `shots[].audio.sfx/ambience` 保留中文原文。
   → 若 06-clips 读 `script.json`，下游需同样查 `glossary.sfx/ambience`。

9. **`prop.look` 优先取 bible 中文**
   `build_props` 用 `bible.look or glossary.look`，中文外观锚点会盖掉 glossary 的英文 `look`。
   → 下游改为 `glossary.look or bible.look`，或新增 `look_en` 并让提示词优先取英文。

10. **`publish.yaml.next_episode_hint` 未直接消费**
    下游 `release.next_episode_hint` 取 `glossary.question_left_open` 或 `hooks.yaml`，
    不读 `publish.yaml`；导出器已把它扁平化为 `question_left_open`。
    → 下游若直接读 `publish.yaml`，需补该字段映射。

---

## 8. 后续路线

| 阶段 | 内容 | 状态 |
|---|---|---|
| Phase 0 | 本契约 + e01 派生层 + publish + sound/start_state/end_state | 本批落地 |
| Phase 1 | e02–e10 批量回填 `sound/start_state/end_state`、真实轴线 | 待办 |
| Phase 2 | 镜头级英文动作/表演/镜头语言字段（`action_en/lens/dof/composition`） | 待办 |
| Phase 3 | `landmarks/grade_group/relations/staging` 结构化进 04 | 待办 |
| Phase 4 | 下游配合项（DR-07、ACTION_BY_TYPE 去硬编码、scene_link union） | 跨项目 |

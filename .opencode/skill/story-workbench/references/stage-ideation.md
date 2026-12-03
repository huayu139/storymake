# S0 选题池（可丢弃层）

> 位置：S1 立意之前。产物写 `projects/<slug>/ideation/idea-*.yaml`。
> 原则：**AI 出候选，人做选择；选中才进事实源，其余整目录可删。**

## 1. 为什么单独一层

S1 立意要求"从 10 个 logline 选 1"，但前提是已经有可比较的候选。
S0 只解决一件事：**在几十秒内判断一个选题值不值得写**。
它不写人物、不写场景、不写台词，因此不进入 `validate.py --stage all`。

## 2. 产出

```
projects/<slug>/ideation/
├── idea-01.yaml
├── idea-02.yaml
├── research-<方向>.yaml     # 可选：选题调研报告
└── ...
```

字段见 `templates/idea.yaml`、`templates/topic-research.yaml`。评分只做三件事：

| 维度 | 问什么 |
|---|---|
| `hook` | 前 3 秒能不能用画面说清异常 |
| `originality` | 同赛道是否已有同构爆款 |
| `producibility` | 8 秒网格内能否拍出来（场景数、角色数、道具） |

## 3. 硬规则

1. 一次至少出 3 个候选，最多 5 个；不足 3 个不许开闸。
2. 每个候选必须有 `twist`（单集唯一转折）和 ≥2 条 `evidence`。
3. `knowledge.audience` 不能为空：观众必须比角色先知道点什么。
4. 全项目**恰好一个** `selected: true`。
5. 选中后只把结论写进 `bible/premise.md`，`ideation/` 不参与后续任何阶段。

### 调研报告（可选，写了就强校验）

- 位置：`ideation/research-*.yaml`；模板 `templates/topic-research.yaml`。
- 有候选但没调研：`IDE-RESEARCH`（WARN，不阻断旧流程）。
- 写了调研但字段不全：`IDE-RESEARCH-FIELDS`（BLOCKER）——必须有 `direction`、
  ≥2 条带 `claim` + `source` 的 `findings`、以及 `verdict`。
- `questions` / `audience_signal` / `competition` 缺失只是 `IDE-RESEARCH-THIN`（WARN）。
- `evidence` 每条可以是字符串，也可以是 `{claim, source, url}`；对象缺任一必填项触发
  `IDE-EVIDENCE-FIELDS`（BLOCKER）。

### 市场档案（可选，写了就强校验）

- 位置：`research-*.yaml` 的 `market` 块；字段见 `templates/topic-research.yaml`。
- 必填 `as_of`（YYYY-MM）、`platform`、`genre`、`benchmarks`（≥2 条，每条含 `title`+`source`）。
- 未写 `market` → `IDE-MARKET`（WARN，不阻断旧流程）；写了但字段不全 →
  `IDE-MARKET-FIELDS`（BLOCKER）。
- 汇总报告：`python3 .opencode/skill/story-workbench/scripts/market.py <slug> --write`
  生成 `MARKET.md`，列出方向、时效、对标与证据缺口；数据仍由人工维护，不自动抓取。

### 选中卡的可追溯性（advisory）

- 选中候选的证据若全是纯文本，或证据 `source` 与调研 `findings`/`benchmarks` 的来源
  **完全无交集** → `IDE-EVIDENCE-TRACE`（WARN，不阻断）。
- 目的：提醒“灵感要有出处”，不是强制所有证据都来自调研；判断权仍在人。
- 建议写成 `{claim, source}` 对象，`source` 与调研报告里的来源保持同名，便于交叉核对。

## 4. 闸门

```bash
/home/jaskon139/tools/miniconda3/bin/python3 \
  .opencode/skill/story-workbench/scripts/validate.py <slug> --stage ideation
```

- 退出码 0：可以请用户确认；
- 有 BLOCKER：补齐候选或评分，不得进入 S1。

## 5. 与 S1 的交接

用户确认后：

1. 把选中卡的 `title / one_liner / twist / stakes` 写进 `bible/premise.md`；
2. 把 `knowledge` 复制到本集 `beats.yaml` 的 scene 级 `knowledge`（规则 29 会校验）；
3. `decisions.jsonl` 追加一条 `{"stage": "S0", "action": "select", "id": "idea-0X"}`。

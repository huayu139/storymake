# 上游剧本交付要求 v2（工业化完善版）

> **适用范围**：上游剧本生成系统（storymake）、大模型编排层、下游分镜与 AI 视频/TTS 制作管线。  
> **核心哲学**：**节拍是戏剧单位，镜头是连续动作单位；不要用标点暗示切镜，更不要让下游猜镜头。**  
> **制定依据**：上游交付要求 v1 草案 + 竖屏短剧工业化拍摄标准 + Runway Gen-3 / Kling / Seedance AI 视频生成 Prompt 规范 + TTS/数字人音画对齐契约。

---

## 0. 四条硬原则 (Hard Rules)

1. **一镜一连续动作 + 一主运镜（4–10 秒）**：
   每个镜头只承载一个主要角色的连续动作簇和一个主运镜方向。禁止在单镜头内让多个主体同时做复杂不相关动作；单镜头时长严格控制在 $4 \sim 10$ 秒区间。
2. **显式切镜，禁止标点偷渡**：
   要切镜头就显式分段或进入镜头表。**严禁在动作句里用逗号、分号隐式串联切换**。逗号只许连接同一个连续动作的状语或补语。
3. **视听与环境彻底分离**：
   场景环境信息（地点/时间/光线/色板/空间陈设）全部归入【场景】行与场景卡，**动作行纯写镜头里看得见、听得到的现在时动作**，不得掺杂环境描述与道具清单。
4. **数字即事实源，消灭字数猜时长**：
   场景总时长、节拍时长、镜头时长全部标为明确整数秒；镜头时长之和必须严格等于节拍时长，全集节拍时长之和必须等于目标时长（允许误差 $\le \pm 2\%$）。

---

## 1. 机器可读时长契约 (Duration Contract)

| 层次 | 字段 / 语法 | 约束要求 | 违规判定 |
|---|---|---|---|
| **场景级** | `scene.estimated_seconds` | 必填，整数秒。等于该场景所有节拍时长之和 | BLOCKER (`C13-scene-sum`) |
| **节拍级** | 标题 `【节拍 N · 名称】约 X 秒`<br>YAML: `beat.duration_sec` | 必填，整数秒。$X \ge 3$。等于该节拍所有镜头时长之和 | BLOCKER (`C12-beat-duration`, `C13-beats-sync`) |
| **镜头级** | `shot.duration_sec` | 必填，整数秒。严格落在 **4–10 秒** 区间 | BLOCKER (`C14-shot-duration`) |
| **全集级** | $\sum \text{beat.duration\_sec}$ | 必须等于项目目标时长（如 90s，允许 $\pm 2\%$，即 88–92s） | BLOCKER (`C13-episode-sum`) |

---

## 2. 剧本 Markdown 标准表现层规范

### 2.1 场景与说明块
```markdown
## 场景 1：幸福里菜市场大门口 · 清晨
（老周、黄会长）

【人物】老周｜个性：… ｜ 外表：… ｜ 穿着：… ｜ 特征：…
【人物】黄会长｜个性：… ｜ 外表：… ｜ 穿着：… ｜ 特征：…

【场景】时间：清晨 ｜ 地点：幸福里菜市场大门口 ｜ 景别：全景 ｜ 机位：摇 ｜ 光线：晨光柔，白炽灯顶光偏硬 ｜ 色调：水泥灰、暖黄、塑料红 ｜ 物件：鱼摊水箱、电子秤、鞭炮纸屑 ｜ 风格：写实纪录质感
凌晨五点半，18 个摊位的灯次第亮起，水泥地上是隔夜的鱼鳞和鞭炮红纸屑……（≥30 字环境描述）
```
- 说明块不占表演时长，禁止心理词与模糊词。
- `【人物】` 行仅在该角色本集首次登场的那一场书写。

### 2.2 节拍（Beat）与动作（Action）标准格式
```markdown
【节拍 1 · 打破平衡】约 4 秒
鞭炮纸屑飘进鱼摊水箱，老周刀一捞——手停了半秒。

【节拍 2 · 冲突升级 ← 转折】约 20 秒
黄会长攥着紫砂壶挤过来，转着壶盖。
黄会长：（压低声音）锣鼓敲到案板上了，这势头……
老周：（甩掉纸屑）敲他的，咱卸咱的。
黄会长：稳字当头啊老周。对面来头不小。
老周：（瞥他一眼）冲谁来的，秤上见。
```
- **节拍命名**：`【节拍 N · 名称】约 X 秒`，转折节拍附带 `← 转折`。
- **动作规范**：
  - 单句单一动作簇，现在时，禁用「然后/接着/随后/最后」等时间串联词。
  - 严禁使用分号 `；` 连接多个动作。
  - 微动作必须贴紧台词，放在角色名或台词首尾的括号内，例如 `老周：（甩掉纸屑）敲他的……`；严禁脱离台词单独悬空多行动作。
  - 台词与动作严禁混在同一行（如 `老周把鱼捞出来：你听我说` 为非法）。

---

## 3. 机器可读三级资产契约 (`episodes/eNN/beats.yaml`)

为保证下游 AI 视频模型、分镜剪辑与 TTS 零歧义消费，每集剧本交付时，必须伴随生成同构机器可读文件 `beats.yaml`：

```yaml
episode: 1
target_seconds: 90
scenes:
  - scene_id: e01-sc01
    estimated_seconds: 40           # = 4 + 20 + 16 (所有节拍时长之和)
    scene_ref: market-gate          # 引用 bible/scenes.yaml 锚点库
    screen_direction: 宣传车从右向左驶过门口
    eyeline: 老周平视黄会长
    start_state: { fish-tank: 水面漂着鞭炮纸屑 }
    end_state: { fish-tank: 氧气阀最大 }
    beats:
      - beat_id: e01-sc01-b1
        marker: 打破平衡
        beat_type: hook             # 枚举: hook / setup / conflict / turn / payoff
        duration_sec: 4
        action: 鞭炮纸屑飘进鱼摊水箱，老周刀一捞——手停了半秒。
        shots:
          - shot_id: e01-sc01-b1-s1
            duration_sec: 4
            shot_size: 全景          # 枚举: 大远景/远景/全景/中景/中近景/近景/特写/大特写
            camera_motion: 摇       # 枚举: 固定/推/拉/摇/移/跟/环绕/手持
            angle: 平视             # 枚举: 平视/俯拍/仰拍/过肩/主观
            focus_char: zhou-liping # 主焦点角色 ID
            action: 鞭炮纸屑飘进鱼摊水箱，老周刀一捞——手停了半秒。
            transition: 硬切        # 枚举: 硬切/叠化/黑场/跳切
            sound:
              sfx: 菜刀拨开水面的水花声
              ambience: 画外宣传车高音喇叭循环促销
            dialogue: []

      - beat_id: e01-sc01-b2
        marker: 冲突升级
        beat_type: conflict
        duration_sec: 20
        action: 黄会长攥着紫砂壶挤过来，转着壶盖。
        shots:
          - shot_id: e01-sc01-b2-s1
            duration_sec: 6
            shot_size: 中景
            camera_motion: 移
            angle: 平视
            focus_char: huang-guoping
            action: 黄会长攥着紫砂壶挤过来，右手无意识转着壶盖。
            transition: 硬切
            dialogue:
              - speaker: huang-guoping
                text: 锣鼓敲到案板上了，这势头……
                delivery: 压低声音，试探
                pause_sec: 0.5
          - shot_id: e01-sc01-b2-s2
            duration_sec: 6
            shot_size: 近景
            camera_motion: 固定
            angle: 过肩
            focus_char: zhou-liping
            action: 老周刀尖一抖甩掉纸屑，抬眼看黄会长。
            transition: 硬切
            dialogue:
              - speaker: zhou-liping
                text: 敲他的，咱卸咱的。
                delivery: 冷静，不容置疑
                pause_sec: 0.3
          - shot_id: e01-sc01-b2-s3
            duration_sec: 8
            shot_size: 特写
            camera_motion: 推
            angle: 仰拍
            focus_char: zhou-liping
            action: 老周食指按在秤盘红字上，目光如刀。
            transition: 硬切
            prop_delta:
              prop_id: scale
              from: 秤盘空着红字0.00
              to: 刀背压在秤盘上
            dialogue:
              - speaker: huang-guoping
                text: 稳字当头啊老周。对面来头不小。
                delivery: 苦笑劝阻
                pause_sec: 0.4
              - speaker: zhou-liping
                text: 冲谁来的，秤上见。
                delivery: 斩钉截铁
                pause_sec: 0.5
```

---

## 4. 镜头延续分段（Continuation）规则

当单个连续动作确实超过 10 秒（如一段长调度或持续长对白），**严禁强行截断改写为不同动作**，必须显式声明延续分段：
```yaml
- shot_id: e01-sc01-b3-s1
  duration_sec: 8
  segment: { index: 1, total: 2, continuation: false }
  action: 老周慢条斯理刮着鱼鳞，银白鳞片四溅。
- shot_id: e01-sc01-b3-s2
  duration_sec: 7
  segment: { index: 2, total: 2, continuation: true }
  action: 老周继续刮至鱼尾，手起刀落切去鱼尾鳍。
```

---

## 5. 校验硬闸门对照表 (QC Gates)

| 规则代码 | 级别 | 检验逻辑 | 触发示例 |
|---|---|---|---|
| `C12-beat-duration` | BLOCKER | 节拍标题缺 `约 X 秒` | `【节拍 1 · 打破平衡】` |
| `C12-action-chain` | BLOCKER | 动作行含时间连词（然后/接着等）或分号 `；` | `他走过去；拿起杯子然后喝水` |
| `C12-action-scene` | BLOCKER | 动作行混入时间/地点/光线标签 | `清晨阳光下，老周站在鱼摊前` |
| `C12-mixed-line` | BLOCKER | 动作与台词混写在一行且无规范冒号切分 | `老周把刀剁在案板上你给我站住` |
| `C12-speaker` | BLOCKER | 说话人未在人物卡或 extras 登记，或多说话人合写 | `老周、黄会长：敲他的` |
| `C13-scene-sum` | BLOCKER | 场景节拍时长和 $\ne$ 场景卡 `estimated_seconds` | $\sum = 35\text{s} \ne 40\text{s}$ |
| `C13-episode-sum` | BLOCKER | 全集节拍时长和偏离目标超 $\pm 2\%$ | 目标 90s，实际 94s |
| `C13-beats-sync` | BLOCKER | `beats.yaml` 缺漏、节拍数/时长/台词与剧本不一致 | beats 台词少于剧本 |
| `C14-shot-duration` | BLOCKER | 单镜时长 $<4$ 秒或 $>10$ 秒（除非标 segment） | 单镜时长 2 秒或 15 秒 |
| `C14-shot-enum` | BLOCKER | 景别、机位、视角不在法定枚举中 | `shot_size: 飞天航拍` |
| `C15-far-shot-ratio` | BLOCKER | 全片远景/全景镜头总时长在全集中占比 $>25\%$ | 90s 短剧全景时长达 28s（31%） |
| `C15-dialogue-shot` | BLOCKER | 重要交锋台词（$\ge 12$ 字）落在远景中 | 远景镜头中角色说 15 字对抗台词 |
| `C16-duration-motion-match` | BLOCKER | 镜头时长 $\le 4$s 声明“环绕”机位（物理时间不足） | 4 秒镜头执行环绕运镜 |
| `W12-shot-variety` | WARN | 连续 3 个镜头景别完全相同（提示防视觉疲劳） | 连续 3 镜均为“中景” |

---

## 6. 短视频（9:16 竖屏）视听语法与最优实践 QC 质检标准

针对竖屏短视频（抖音、快手、ReelShort、DramaBox 等 AI / 实拍短剧）的 9:16 物理画幅与手机端微屏观看习惯，确立以下视听规则：

### (1) 竖屏景别权力法则
1. **中近景 (MCU) 与近景 (CU) 为绝对主力（全片占比建议 $\ge 50\%$）**：
   - 手机屏幕窄长，中近景能同时容纳人物眼神压迫与胸前关键手部动作（掏钱、递卡、握刀），是竖屏叙事效率最高、信息密度最大的景别。
2. **严控远景与全景时长（硬闸门：$\le 25\%$）**：
   - 手机端远景里的人物只有指甲盖大，观众无法辨识面部肌肉与眼神细节，超过 5 秒容易产生疏离感导致划走；仅用于开场交代压迫环境或集末人物孤立定格。
3. **关键对白严禁落入远景（硬闸门：$\ge 12$ 字台词不得为远景）**：
   - 核心交锋对白必须推至中近景、近景或特写，保证发音嘴型与微表情清晰可见。

### (2) 竖屏机位运镜原则
1. **纵向推进 (Push) 胜过横向摇移 (Pan)**：
   - 竖屏横向视野极窄，横摇容易造成画框两边物体飞速划过导致眩晕；而纵深慢推能形成极强的逼视感与心理压迫。
2. **一镜一主运镜与时长匹配（硬闸门：$\le 4$s 严禁环绕）**：
   - 每个镜头只承载一个确定意图的主运镜；4 秒内物理上无法完成平稳环绕，严禁申报。
3. **视听节奏防疲劳（软提示：严禁连续 3 镜同景别）**：
   - 快速剪辑节奏中，景别必须在宏观交锋、中景动作与细节微表情之间交替推进。

### (3) 竖屏画面安全区 (Safe Zone)
- **顶部 15% 禁区**：规避 App 状态栏、作者头像与关注按钮；
- **底部 25% 禁区**：规避字幕区、剧名、评论框与交互控件；
- **中央 60% 视线黄金区**：人物面部交锋点与核心冲突道具（秤盘、银行卡、票据）必须稳定落在中央黄金十字区。

# 项目约束

- 所有交流（提问、解释、总结、计划）必须使用中文
- 代码注释也尽量使用中文
- 代码本身、标识符仍使用英文命名规范

## 计划文件（plan.md）约束（铁律）

- **按需创建、逐级汇总**：在实际开展工作的每个目录维护一个 `plan.md`；父目录的 `plan.md` 汇总/引用子目录的计划与进度，不重复细节。未开展工作的目录不建空文件；`.git/`、`node_modules/`、`vendor/`、`tools/` 等第三方目录一律不建。
- **先计划后动手**：开始任何工作前，必须先把计划写入**当前工作目录**的 `plan.md`，计划落盘后方可执行，禁止先做后补。
- **逐步更新**：每完成一个步骤，立即更新该目录 `plan.md` 中对应条目的状态（勾选 `- [x]`、补完成时间与结果），保持与实际一致。
- **子目录工作**：在子目录中工作时，计划与进度写入该子目录的 `plan.md`，并在上级 `plan.md` 的汇总区同步一行整体状态。
- **不纳入版本库**：`plan.md` 仅作本地工作文件；各 Git 仓库的 `.gitignore` 需包含 `plan.md` 与 `**/plan.md`。
- **子项目例外**：若某个子项目的 `AGENTS.md` 已另行指定唯一计划文件（例如 `docs/plan.md`），以该子项目规定为准，但仍须满足「先计划后执行、逐步更新」。

### plan.md 统一模板

```markdown
# 目标

<一句话说明本目录要达成什么>

## 步骤

- [ ] 步骤一
- [ ] 步骤二
- [x] 步骤三（完成时间 + 结果一句话）

## 进度记录

- <日期 时间> 初始化计划
- <日期 时间> 完成步骤三：<变更摘要>

## 子目录进度（仅含子计划时填写）

- `子目录/plan.md`：进行中 / 已完成

## 风险 / 备注

- <待确认事项、阻塞点、依赖>
```

## 代码与剧情彻底解耦约束（铁律）

- **严禁在工具链与平台代码中硬编码任何具体剧情内容**：
  - 平台工具链（`scripts/*.py`、`web/*` 等业务与通用引擎代码）必须保持绝对通用性与抽象性，**严禁写死任何具体故事的剧本文字、角色名、剧情动作、台词内容、道具名称或特定场景 ID**（如“老周”、“鱼摊”、“黄会长”、“段志远”、“阿贵”等特定故事实体）。
  - 所有故事相关的角色、场景、台词、道具、动作必须 **100% 动态读取**自项目文件（`projects/<slug>/` 下的 `bible/`、`structure/`、`episodes/` 等事实源）。
  - 代码中的默认值、参数说明、模板与回退逻辑只允许使用抽象占位符或中立的通用元数据，严禁夹带特定故事的剧情私货。

## 测试素材约束（铁律）

- 平台定型前，所有测试、回归、演示与示例**统一使用第一个故事** `projects/cha-wu-ci-ren` 的**第一集**（`episodes/e01/`）作为素材。
- **禁止新开故事**：不得为测试新建故事项目、临时故事、示例故事、新角色或新剧情；需要隔离环境时，只复制第一个故事的第一集到临时目录，测试结束立即删除。
- 新增故事/新项目必须等平台定型，并由用户明确批准后再开。

## 项目级凭证与迁移

- Git 部署密钥放在 `.keys/`（私钥 `id_ed25519_storymake`、公钥 `.pub`、包装器 `git-ssh.sh`），随项目目录整体迁移。
- `.keys/` 已在 `.gitignore` 中排除，**永不提交**；GitHub 上只登记公钥。
- 推送用 `scripts/push.sh`，或 `GIT_SSH_COMMAND="$PWD/.keys/git-ssh.sh" git push`。
- 换机器：整目录 `rsync`/`tar` 复制，不要只 `git clone`；详见 `.keys/README.md`。

## 在 Codex 中使用

- 本项目是故事创作工作台，Codex 技能位于 `.agents/skills/story-workbench`（软链到 `.opencode/skill/story-workbench`）。
- 创作、续写、评审、查进度时，优先显式调用 `$story-workbench`；先读 `.agents/skills/story-workbench/SKILL.md`。
- 事实源是 `projects/<slug>/` 下的 bible/structure/episodes；`PROJECT.md`、`STATUS.md`、`CONTINUITY.md` 只是快照。
- Python 统一使用 `/home/jaskon139/tools/miniconda3/bin/python`（3.13.13，需 PyYAML 6.0.3；
  `python3` 同目录可用）。
- 详细用法见 `docs/codex.md`。

## Web 系统常驻约束

- **进入目录自动启动（项目级铁律）**：任何会话进入 `/workspace1/storymake`（含新开会话、切换目录、
  服务重启后）都必须确保 web 系统在 `0.0.0.0:8899` 运行，且**不得关闭**。
  - 自动机制：项目级插件 `.opencode/plugins/auto-web/index.ts` 在加载时执行健康检查，
    未运行则调用 `scripts/ensure-web.sh` 后台拉起。
  - 手动自查/补救：`bash scripts/ensure-web.sh`（幂等：已运行则跳过；端口被非 webview 进程
    占用时报错退出，不误杀其他服务）。
  - 会话开工前若 `curl http://127.0.0.1:8899/api/health` 不通，必须先执行上述脚本再继续。
- web 系统启动命令固定为（监听所有网卡，便于外部访问）：
  `/home/jaskon139/tools/miniconda3/bin/python3 .opencode/skill/story-workbench/scripts/webview.py --host 0.0.0.0 --port 8899`
  以后台方式启动，**不得关闭**。
- 后续凡是 web 内容有变化（`web/*`、`scripts/webview.py`、提示词/校验等 web 依赖的脚本），
  都必须**自动重新启动** web 系统并保持运行不关闭（先 `pkill -f webview.py` 再按上面命令重启，
  或直接 `bash scripts/ensure-web.sh` 自动回收并重启）。
- 验证方式：`curl http://127.0.0.1:8899/api/health` 返回 `{"ok": true, ...}`；
  用非环回 IP（如 `http://<本机IP>:8899/api/health`）访问同样成功，即证明监听在 `0.0.0.0`。

## 软件安装

- 所有新安装的软件（含解压的工具、下载的二进制、自编译产物、包管理器安装的依赖）必须安装在 `/home/jaskon139/tools/<软件名>/` 下，禁止安装到系统目录（如 /usr、/opt 等）
- 每完成一次安装，须把「软件名称、版本、实际路径」记录到本文件的"已安装软件清单"中
- 系统未安装或需要多版本的工具应优先复用 `/home/jaskon139/tools` 下已有的安装（见下方清单），避免重复下载
- 除系统自带的 git 及 `/usr/local/bin/opencode` 外，清单中的软件均不在 PATH 中，使用时需指定完整路径或临时导出 PATH/环境变量

## 已安装软件清单

> 最后核对日期：2026-11-15（全机迁移后按实际文件系统逐项重新验证：原 `/workspace/tools`
> 前缀已统一改为 `/home/jaskon139/tools`，42 处；全部条目逐一确认存在）

### 语言与运行时

| 软件 | 版本 | 路径 |
|------|------|------|
| Node.js | v24.21.0 | `/home/jaskon139/tools/node-v24.21.0-linux-x64` |
| Python (Miniconda3) | 3.13.13 | `/home/jaskon139/tools/miniconda3/bin/python`（PyYAML 6.0.3） |
| Go | 1.27.2 | `/home/jaskon139/tools/go` |
| OpenJDK | 21.0.8 LTS | `/home/jaskon139/tools/openjdk-21` |
| OpenJDK | 23-valhalla | `/home/jaskon139/tools/openjdk-23` |
| OpenJDK | 25 | `/home/jaskon139/tools/openjdk-25` |
| Flutter | 3.44.1 stable | `/home/jaskon139/tools/flutter` |
| Gradle | 8.10.2 | `/home/jaskon139/tools/gradledir/wrapper/dists/gradle-8.10.2-bin/*/gradle-8.10.2` |
| Gradle | 8.13 | `/home/jaskon139/tools/gradledir/wrapper/dists/gradle-8.13-bin/*/gradle-8.13` |
| Gradle | 9.0-milestone-1 | `/home/jaskon139/tools/gradledir/wrapper/dists/gradle-9.0-milestone-1-bin/*/gradle-9.0-milestone-1` |

### Android / 逆向分析

| 软件 | 版本 | 路径 |
|------|------|------|
| Android SDK | platforms 35/36，build-tools 35.0.0、35.0.1、36.0.0、36.1.0 | `/home/jaskon139/tools/androidsdk`（另含 cmake、cmdline-tools、emulator、ndk、platform-tools、system-images 等） |
| scrcpy | 5.0.1 | `/home/jaskon139/tools/scrcpy/scrcpy`（同目录附 adb、scrcpy-server） |
| apktool | — | `/home/jaskon139/tools/apktool/apktool.jar` |
| smali | — | `/home/jaskon139/tools/smali/smali.jar` |
| jadx-headless-mcp | 0.7.1 | `/home/jaskon139/tools/jadx-mcp/jadx-headless-mcp-0.7.1-all.jar` |
| Frida Gadget | — | `/home/jaskon139/tools/frida-gadget/frida-gadget.so` |

> 注意：`/home/jaskon139/tools/frida-venv` 的 Python 解释器（`bin/python3.14`）是指向
> `/home/linuxbrew/.linuxbrew/opt/python@3.14/bin/python3.14` 的软链，目标在本机不存在，
> `frida`、`frida-apk` 等 CLI 目前不可用，需要重建虚拟环境后才能使用。

### 桌面 / GUI 应用

| 软件 | 版本 | 路径 |
|------|------|------|
| Godot | 4.7.2 stable | `/home/jaskon139/tools/godot/Godot_v4.7.2-stable_linux.x86_64` |
| Postman | — | `/home/jaskon139/tools/Postman/app/Postman` |
| Discord | — | `/home/jaskon139/tools/Discord/discord` |
| FileZilla | 3 | `/home/jaskon139/tools/FileZilla3/bin/filezilla` |
| Throne | — | `/home/jaskon139/tools/Throne/Throne`（同目录含 sing-box 1.15.0-alpha.4 与 ThroneCore） |
| Blender MCP | — | `/home/jaskon139/tools/blender_mcp`、`/home/jaskon139/tools/blender-mcp-main` |

### 网络工具

| 软件 | 版本 | 路径 |
|------|------|------|
| Speedtest (Ookla) | 1.2.0.84 | `/home/jaskon139/tools/speedtest/speedtest` |
| CloudflareSpeedTest | — | `/home/jaskon139/tools/cfst_test/cfst` |
| aggtunnel | — | `/home/jaskon139/tools/aggtunnel/`（agg-tunnel、agg-speed） |
| gotty-client | 1.6.1 | `/home/jaskon139/tools/gotty-client_Linux_x86_64/gotty-client_1.6.1_linux_amd64` |
| sing-box | 1.15.0-alpha.4 | `/home/jaskon139/tools/Throne/sing-box-1.15.0-alpha.4-linux-amd64/sing-box` |
| sing-box 配置 | — | `/home/jaskon139/tools/sing-box/`（仅有配置文件 `configcloduflare.json`） |
| OpenVPN / v2ray 配置 | — | `/home/jaskon139/tools/openvpn/`（`one.ovpn` 及节点配置） |

### 嵌入式 / 浏览器 / 其他

| 软件 | 版本 | 路径 |
|------|------|------|
| SDCC ucsim 模拟器 | — | `/home/jaskon139/tools/sdcc-ucsim/usr/bin/`（ucsim_51、ucsim_z80 等） |
| SDCC 工具链 | — | `/home/jaskon139/tools/sdcc/usr/bin/`（sdcc、sdas8051 等） |
| Playwright 浏览器 | chromium-1248 | `/home/jaskon139/tools/ms-playwright/`（含 chromium、chromium_headless_shell、ffmpeg-1013） |
| FFmpeg | N-128212（2026-10-30） | `/home/jaskon139/tools/ffmpeg/bin/ffmpeg`、`/home/jaskon139/tools/ffmpeg/bin/ffprobe` |
| OpenCode | v2.2.5 | `/home/jaskon139/tools/opencode/opencode`（另有 `/usr/local/bin/opencode` 可直接调用） |
| wifibat | — | `/home/jaskon139/tools/wifibat`（v2ray、ovpn 等代理配置集合） |
| 字体资源 | — | `/home/jaskon139/tools/fonts/` |
| 依赖库 | — | `/home/jaskon139/tools/chromium-deps`、`/home/jaskon139/tools/libxcb1`（chromium 相关依赖） |
| 容器启动脚本 | — | `/home/jaskon139/tools/dockerfile/`（antigravity_run.sh、opencode_run.sh 等；仅为脚本，Antigravity 本体未安装） |

## 核对说明

> 2026-11-03 核对（旧机器 `/workspace/tools` 时代）移除的条目，路径已按 2026-11-15
> 核对新前缀转写；勿再按旧记录查找：

- `Node.js v24.10.0`：目录不存在
- `Antigravity`：仅存在 `dockerfile/antigravity_run.sh` 启动脚本，本体未安装
- `搜狗输入法`：`tools/sogou` 不存在
- `OnionHop CLI`：全盘未找到对应目录
- `GUI.for.SingBox-linux-amd64`：路径不存在，sing-box 二进制实际位于 Throne 目录
- `tools/bin`（旧机器）：当时目录不存在（本机现另有 `bin/` 命令目录，见各软件实际路径）
- `gotty-client` 原路径有误，已改为实际目录名

> 2026-11-15 迁移核对：无新增缺失条目；原清单 42 处 `/workspace/tools/` 前缀
> 全部改写为 `/home/jaskon139/tools/`，所有二进制/jar/配置逐一验证存在。
> 唯一不可用项：`frida-venv`（见上方注意）。

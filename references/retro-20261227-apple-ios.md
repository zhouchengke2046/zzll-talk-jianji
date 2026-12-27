# 复盘：《细说AI剪辑》苹果/iOS 风 v5.5（2026-12-27）

> 本文件是 `SKILL.md` v1.3 与 `ui-style-system.md` v5.5 的依据。项目：`~/项目/zzll/细说ai剪辑/`；最终成片：`成片/12月26日口播-细说AI剪辑-苹果风-v5.mp4`。

## 1. 最终结果（验收数字，量成片）

| 项 | 数值 |
| --- | --- |
| 成片 | 204.20s / 170.0MB / 1080×1920@30 / 6124 帧（含 0.1s 封面） |
| 音频 | −16.5 LUFS / TP −2.3 dBFS / 0 削波；音频 md5 `2fc8b74d...`（与 v4 人声/BGM/音效母带一致） |
| 语速 | 全片有效 4.73 字/秒；20s 窗口 5.68 / 3.96 PASS；气口落差 8.7dB；段首残留 0.40s PASS |
| 门禁 | `gate_apple.py` 0 FAIL / 1 WARN（包络跳变 24.7%） |
| 素材 | 3 Chapter、3 Focus（配置+成本合并为 1 个，PiP 连续）、17 Bento 卡、3 数据砖、8 窗口/面板态 |
| 音效 | 5 种 Apple 系统音、31 事件、8 子层（chapter/focus/cfg_row/sheet/stat/card_info/card_chat/card_emph） |
| BGM | Mixkit_口播 `Rest Now - Eugenio Mininni`，300s，offset 10s，不循环，rel −13.5dB，duck −3dB，fade 1.5/3.0s |
| 气口 | 最终剪 11 处静音 −143 帧 / −4.767s（正片 208.80→204.033s） |
| 封面 | `封面/cover_apple_1080x1440.png/.jpg`、`cover_apple_1080x1920.png`，居中、无账号名/免责 |

## 2. 迭代时间线（用户反馈 → 根因 → 解法）

| 版本 | 用户反馈 | 根因 | 解法 |
| --- | --- | --- | --- |
| v1→v2 | 字幕太大/越界；无 B-roll；音效 BGM 不高级；封面被挡 | 76px 字号、无真实界面、合成感 SFX、封面标题太靠上 | 62px/描边 5/行距 38；加真实录屏；换 Mixkit；封面顶部安全区（后被 v5 居中版取代） |
| v3 | 透明底贴图看不清；封面顶部仍被挡 | Pillow RGBA 半透明底；封面 y=200 | 全部底 alpha 255；安全区模板 3:4 顶 ≥280 / 9:16 ≥440 |
| v4 | 气口剪断闪白；「做到这一步」前口误没删；为什么口误剪不干净 | **闪白根因不是切气口**，是 `elements.json` 里旧 8 个闪白/震动特效；「做到这」在段首 0.87s 静音后残留；只信 ASR 词时间戳 | 删除全部 effects（亮度 197→131）；用 20ms RMS + 频谱确认后剪 62 帧/2.067s；门禁加「段首残留」；「有有」按包络/共振峰保留第一声、剪第二声（ASR 时间戳在长停顿漂移） |
| 苹果风 v1 | 要前端设计系统、苹果风、删账号名/emoji/「真实界面」、A-roll/B-roll 大小互换 | 旧元素无分层 | 建 `_work_apple`：L0–L4、tokens、PiP、Focus Sheet、自适应 Bento |
| v2 | 标题太小；竖屏要用 iOS 手机系统风；PiP 脸被切；Chapter 独立页突兀；Bento 固定高留白多；B-roll 音效听不见 | 用了 macOS 窗口/居中 wordmark；PiP 裁切偏；Chapter 独立淡入像闪页；卡片固定 920×360；SFX 峰值 0.045–0.055 | iOS Large Title (56px)+A-roll 下移 190；iOS Sheet 宽 840 顶 300、grabber；PiP 280×360 crop [140,100,940,1167]；Chapter 改模糊背景+overlay+PiP；Bento 自适应 230–360 底 1400；SFX 提峰值并换 Apple 系统音 |
| v3 | 配置面板从上到下切换闪黑、要丝滑；音效像只有一种、要丰富；字幕/素材/PiP 按各平台安全区系统性调整，先出 mockup | 配置 5 状态整图 crossfade 到暗底，中间出现黑场；峰值太低只有最响的 Blow 听得到；位置未按平台 UI 统一 | 常驻 Sheet+蓝色选中行滑动 0.42s smoothstep；配置→成本整页 push 0.42s；5 种 Apple 系统音分层 31 事件；安全区 x60–900/y160–1520 + 5 平台纯色占位 mockup；用户确认后重排全部素材 |
| v4 | 「消耗占比到月额度的」停顿气口剪掉，同类也剪；删免责；御三家 B-roll 用 GPT/Claude/Gemini 图标 | 1.30s 句内停顿 + 全片 10 处长静音；底部免责；御三家 logo 卡 | `apply_pause_cuts.py` 剪 11 处 −4.767s 并 warp subs/plan/SFX；删免责渲染与绘制；LobeHub 图标做 icon tiles |
| v5 | 封面靠下要居中；删「第 0x 部分」小字；删御三家「海外旗舰模型/GPT/Claude/Gemini」小字、图标自适应放大 | 封面整体偏下；章节 overlay eyebrow；图标卡文字占位 | 封面整组居中（3:4 文字块中心 720）；章节 overlay 删小字；`card_models` 只留标题 + 112px 图标 |

## 3. 根因型教训（下期直接避坑）

1. **音效「听不到」先量电平**：人声 RMS −24.6dBFS 时，SFX 峰值 0.045–0.055（≈−26dBFS）必然被淹。分层系统音峰值 0.10–0.22（重要层 0.20–0.22，Bento 0.10–0.12），并实测成片峰值位置与电平（母带动态模式会吃瞬态 2–4dB）。
2. **音效「像只有一种」不是文件少**：是只有最响那个被听见 + 同类元素共用同音。必须按层/子类绑定不同系统音（5 种），同子层一致、异层不同；峰值与动画中点对齐（t+0.10~0.16），用样本峰值偏移反推 `start = 对齐点 − peak_offset`。
3. **状态切换闪黑**：任何「整页 alpha 淡出→淡入」都会经过暗底；改成常驻容器 + 内部元素运动（选中行滑动）或整页 push（两页同时滑，无 alpha 0）。F1 窗口切换也要旧页保持不透明 + 新页重叠盖入。
4. **闪白先查 effects**：切气口只是触发时刻；旧工程 `elements.json` 里的 8 个闪白/震动特效才是根因。新片从零建 plan，不带旧 effects。
5. **剪口误不能只看字幕/ASR**：ASR 词时间戳在长停顿处漂移；用 20ms RMS 包络定音节边界，必要时看频谱/共振峰（「有有」保留第一声）。剪后必须 ASR 复核 + 段首残留门禁 + 语速复跑。
6. **剪长气口是全局时间操作**：切帧后 timeline 拆段、subs/plan 全部时间 warp、SFX `start` 重算；BGM 增益也要重算（v5 剪后原 −12.0 使气口落差跌到 7.6<8，改 −13.5 后回到 8.7）。
7. **speaking_rate 末尾残窗**：204s 成片 200–204s 只有不足 80% 的 20s 窗，会算出假 8.64 字/秒 FAIL；已加 `span >= ws*0.8` 条件。
8. **安全区不是估计**：先做 5 平台 UI 纯色色块 mockup（头像/点赞/收藏/评论/底部文案/导航），在上面叠绿虚线安全区，让用户确认再排素材。统一区 x60–900 / y160–1520。
9. **竖屏=iPhone/iOS，不是 macOS**：iOS Large Title + Sheet（grabber、圆角 44、无交通灯）+ 整页 push；macOS 窗口只作为 B-roll 内容截图，不是 chrome 风格。
10. **PiP 要完整脸**：裁切按源像素写死并逐帧看（[140,100,940,1167]，280×360@(620,1040)）；跨 Focus 连续（配置+成本合并为一个）避免 PiP 跳断。
11. **自适应而不是填满**：Bento 固定高度会留白/溢出；按内容量算高 230–360，底边对齐 1400；去掉小字后图标按空间放大（御三家 112px）。
12. **封面**：顶部安全区与「居中」会拉扯——最终按用户「居中」优先，3:4 文字块中心=720（文字顶 273，贴近 280 线）；平台遮挡更严时整组下移并复查底部；绝不出现账号名/免责/真实界面。
13. **验收必须量成片**：计划表/静帧会骗人；抽帧 QA + 门禁直接读 mp4（时长、响度、TP、削波、气口落差、段首残留、SFX 峰值、禁忌文字、变化间隔）。
14. **改素材后同步 plan/时间**：改卡片高度要重算 `y=1380−h`；改时间要重跑 warp；改文案要重生成 PNG 与 `overlay_text.json`；每轮改动后重跑 gate + 抽帧。

## 4. 下期 Apple/iOS 风开工 checklist

- [ ] 路径已问用户并写入 `project_state.json`；素材来源/授权清楚（BGM Mixkit，Apple 系统音本机，旧 MG SFX 不用）。
- [ ] 转写 → 定稿 → EDL → 时间轴 → subs（输出时间）→ 语速体检（含 20s 残窗修正）。
- [ ] 复制 `_work_apple/` 模板；先做 safe mockup 给用户确认（安全区 x60–900 / y160–1520）。
- [ ] `build_assets_apple.py`：真实界面截图（仅 App 标题、无「真实界面」）、不透明底、无账号名/emoji；御三家仅标题+放大 GPT/Claude/Gemini 图标。
- [ ] `build_plan_apple.py`：iOS Large Title + A-roll 下移 190；Chapter（无「第 0x 部分」）+ Focus（常驻 Sheet、行滑动、push）+ 连续 PiP + 自适应 Bento + 数据砖；5 类系统音按层/子类 + 峰值偏移。
- [ ] `apply_pause_cuts.py` 剪 >0.5s 静音/段首口误；ASR 复核；重跑 plan/mix/render。
- [ ] BGM 按有效时长选曲、offset 10s、rel −13.5/duck −3；剪后重算气口落差 ≥8dB。
- [ ] 渲染 → audio_master（−16 LUFS/TP≤−1）→ 居中封面 `make_cover_apple.py` → `cover_prepend.py` → `gate_apple.py 成片` → `qa_apple.py` 抽帧 → 用户确认 → 发布（zzll-publish）。

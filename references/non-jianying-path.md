# 路径 B / C：非剪映剪辑路径（程序化渲染 / 其他工具）

> 2026-12-26 用户新规：剪辑前先让用户确认路径。
> - 路径 A = 剪映 MCP（消耗剪映积分；见 `jianying-mcp.md`）
> - **路径 B = 程序化渲染（PIL + numpy + float32 混合 + ffmpeg，0 积分、可复现）**
> - 路径 C = 其他工具/技术（用户指定，如 Premiere / DaVinci / FFmpeg 脚本）

## 路径 B 首选模板：`细说ai剪辑/_work_apple/`（苹果/iOS 定稿 v5.5）

> 这是 2026-12-27 最终交付版（成片 `成片/12月26日口播-细说AI剪辑-苹果风-v5.mp4`，204.20s/170.0MB/6124 帧）。新一期整目录复制到 `$W_apple/`，换 `timeline.json/subs.json`、改 `build_assets_apple.py` 文案坐标与 `build_plan_apple.py` 时间，其余复用。旧版 `细说agent/_work`、`细说ai剪辑/_work` 仅作 v1–v4 历史参考。

| 文件（`_work_apple/`） | 作用 |
| --- | --- |
| `timeline.json` | 源→输出片段映射（19 段、6121 帧/204.033s，含 pause_cuts 记录）；由 `_work/build_timeline.py` 生成/更新 |
| `subs.json` | 109 条字幕（输出时间，勿再减偏移）；`build_subs.py` 产出后复制进来，切剪后由 `apply_pause_cuts.py` warp |
| `build_assets_apple.py` | 生成全部素材：iOS Large Title chrome、章节大字 overlay、iOS Sheet（宽 800）、飞书/夸克/剪映窗口、配置面板 5 状态、Token 数据砖、17 张自适应 Bento 卡（宽 800）、御三家图标卡；写 `materials/overlay_text.json`、`card_sizes.json`、`sheet_meta.json` |
| `build_plan_apple.py` | 生成 `plan.json`：分层时间、PiP 280×360、章节/Focus/Bento/Stat、31 个 Apple 系统音事件（含峰值偏移反推 start）、BGM `Rest Now` offset 10s / rel −13.5 / duck −3、动画参数 |
| `apply_pause_cuts.py` | **输出时间轴统一切长气口/口误**：按 20ms 包络静音区间切帧 → 更新 timeline 段、warp subs/plan 全部时间与 SFX start、重算时长。v5 剪 11 处 −143 帧/−4.767s（208.80→204.033s） |
| `build_audio.py` | 按 timeline 从源视频裁出 `voice_cut`（`src_audio.wav`） |
| `build_mix_apple.py` | 人声 + BGM（Rest Now，offset 10s，rel −13.5dB，duck −3dB，fade 1.5/3.0）+ 31 个 Apple 系统音 → `mix.wav`（分段/增益/峰值可复算） |
| `render_apple.py` | float32 逐帧合成：L0 iOS header + A-roll 上移 70（aroll_y=-70，底部 70px 渐变过渡）+ 字幕 (500,1472) 62px≤780；L3 全屏 A-roll + 底部卡（不缩 PiP）；L1 章节（模糊 A-roll + 大字 + PiP，无「第 0x 部分」）；L2 Focus（模糊背景 + 常驻 Sheet + 配置行蓝色高亮滑动 + 配置→成本整页 push + 连续 PiP）；L3 自适应 Bento 卡；L4 数据砖；输出无封面正片 `pre_master_*.mp4` |
| `make_cover_apple.py` | **v1.4 多尺寸封面**：按平台独立排版 3:4 `cover_1080x1440.png`、4:3 `cover_1440x1080.png`、16:9 `cover_1920x1080.png`（另存 jpg；无账号名/免责）；成片不再拼片头封面 |
| `make_safe_mockups.py` + `safe_mockups/` | 五平台平台 UI 纯色占位 mockup（头像/点赞收藏/底部文案区），验证安全区；`安全区布局方案.md` 记录坐标来源 |
| `gate_apple.py` | 程序化门禁 A–E + 段首残留 + 音效 8 子层一致性/峰值对齐 + 贴图禁忌文字 + 画面变化间隔；`qa_apple.py` 抽帧联络表 |
| `设计系统_苹果风.md` | 设计系统完整说明（tokens/分层/动画/坐标/音效） |

## 路径 B 流程（与主 skill 对齐）

1. **转写 / 定稿 / EDL**：同主 skill §1–2；`transcribe.py` → `edl_builder.py` → `build_timeline.py` 生成 `timeline.json`、`build_subs.py` 生成 `subs.json`（输出时间）。
2. **冻结时间轴 / 语速体检**：`speaking_rate.py`；末尾不足 80% 的残窗不计入 20s 窗口（已修正，避免假超速）。
3. **确认设计系统与安全区（先出 mockup 给用户确认）**：苹果/iOS 风按 `ui-style-system.md`；安全区统一 **x 100–900 / y 160–1520**（五平台交集；x=100 留左侧呼吸区）。先 `make_safe_mockups.py` 渲染平台 UI 纯色占位图，用户确认后再生成素材/渲染（2026-12-27 实际流程）。
4. **素材**：
   - 真实软件界面：`zzll-screen-rec` 录/截（飞书文档、夸克网盘、剪映工程、配置面板、Token 统计），脱敏后放 `materials/`；窗口只保留 App 标题，**不写「真实界面/真实图片」**。
   - 图标：御三家用 LobeHub color PNG（`unpkg @lobehub/icons-static-png@latest/light/...` → `lobe_openai/claude/gemini.png`），白底圆角 app 砖 112px；御三家卡只留标题 + 图标，无 eyebrow/副标题/文字标注。
   - 声音：BGM/Apple 系统音见 `sound-library.md`；只用真实现成音频，禁止合成、不用旧 MG SFX。
   - 代码贴图一律不透明底（alpha 255），无 emoji 贴纸、无闪白/震动、无账号名/免责。
5. **构建 plan**：`build_assets_apple.py` → `build_plan_apple.py`；改时间/尺寸后重跑并核对 `plan.json` 坐标（卡片 y=1380−h；PiP (620,1040) 280×360 crop [140,100,940,1167]）；并检查每张 B-roll 是否压脸，压脸则缩 A-roll 上/下移。
6. **长气口/口误补剪**：`apply_pause_cuts.py` 统一切 + warp；剪后对 `voice_cut` 做 ASR 复核（用户点名「消耗占比到月额度的」1.30s 停顿、全片 11 处静音）并复跑 `build_plan_apple`/`build_mix_apple`/`render_apple`。
7. **混音与渲染**：`build_audio.py` → `build_mix_apple.py` → `render_apple.py` → `audio_master.py`（−16 LUFS/TP≤−1）→ `gate_apple.py <成片>` → `qa_apple.py` 抽帧。**不再 `cover_prepend.py`、不再给成片加 0.1s 封面/不再 +0.1s**；另跑 `make_cover_apple.py` 生成 3:4/4:3/16:9 三张平台封面。
8. **验收**：必须量成片，不量计划表；v5.5 基线：0 FAIL / 1 WARN（包络跳变 24.7%）、−16.5 LUFS / TP −2.3 / 0 削波、气口落差 8.7dB、语速 4.73 字/秒、20s 窗口 PASS（5.68/3.96）、段首残留 0.40s PASS、音效 31 事件 8 子层一致。

## 动画/过渡/安全区要点（多次用户反馈沉淀）

- **不闪黑**：状态切换不要整图 alpha 到 0；配置面板用常驻 Sheet + 蓝色选中行滑动（0.42s smoothstep）；配置→成本整页上移 push（0.42s 两页同时滑）；飞书→夸克旧页保持不透明 + 新页重叠淡入。
- **同层一致**：L1 章节和 L2 Focus 同构（模糊背景+PiP）；Bento 全屏 A-roll + 底部卡（不缩 A-roll），尺寸按内容自适应（230–370），底边固定 y=1400，宽 800（x=100–900）；配色用 Apple 系统色板（蓝/青/靛蓝/紫/粉/橙/黄/绿/薄荷/红）做光晕、色条、icon 砖、tiles、开关、进度环、引用气泡、渐变 CTA；入场动画 rise/pop/slide/zoom 按卡型分配。
- **A-roll PiP 完整脸**：裁源 [140,100,940,1167]；不要只看静帧，逐帧/多时间点看。
- **字幕**：中心 (500,1472)、62px、行宽 ≤780、关键词青；`subs.json` 输出时间直接用；无账号名/免责。
- **封面（v1.4）**：不拼片头；3:4 `cover_1080x1440`（抖音竖/视频号/快手/小红书）、4:3 `cover_1440x1080`（抖音横/B站首页）、16:9 `cover_1920x1080`（B站空间）分别独立排版；无账号名/免责；不透明胶囊；上传时按平台选对应尺寸。

## 路径 C（其他工具/技术）

- 若用户指定 Premiere / DaVinci / FFmpeg 脚本 / 其他工具：仍按 §1–3 产出定稿、EDL、冻结时间轴、`edit_spec.json` 与剪辑表；材质要求（真实声音库 + 真实界面 B-roll + 安全区/无账号名/无免责 + 门禁）不变；导出文件名/位置按 `$D/成片/` 约定，并跑同一门禁（`--xml` 可省，改用 `elements.json` 或 `--audio-only`）。
- 不得把「路径 A 剪映积分不足」当成自动切换路径的理由：需先向用户确认后再换路径。

## 旧版参考（仅历史）

- 20261225《细说Agent》`细说agent/_work/`：`build_timeline.py` / `build_subs.py` / `build_elements.py` / `viz*.py` / `build_soundtrack.py` / `render_video.py` / `cover_prepend.py`。v1–v4 的旧口径（顶部两行标题、白底重点块、两档字幕、账号名/免责、0–3 SFX、−12.5dB BGM）**已被 v5.5 取代，不要再用**。
- 2026-12-27 早期验收结论见 `wiki/研究/口播剪辑/08_学习成果.md`、`09_验收质疑与迭代记录.md`、`references/talk-edit-standards.md`；与 `ui-style-system.md` 冲突时以 v5.6 定稿为准（如字幕位置统一 (500,1472)、行宽≤780，不再有重点字幕下移 y=1600）。

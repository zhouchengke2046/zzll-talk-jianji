---
name: zzll-talk-jianji
description: 口播视频剪辑工作流（v1.8）：拿到口播原片和文案后，**先在动手剪辑前问用户确认剪辑工具/技术路径（剪映 MCP / 程序化渲染 / 其他可用工具）**，再按 转写定稿 → EDL 粗剪 → 冻结时间轴 → 剪辑单 → 执行 → 语速/导前门禁 → 响度 mastering → 多尺寸封面 → 验收 的顺序交付成片。**成片开头不再拼接封面**；按平台生成 3:4（1080×1440）/4:3（1440×1080）/16:9（1920×1080）封面图，多平台上传时按平台选择对应尺寸。内容列 x=100–900（留左侧呼吸区）；默认 A-roll 整体上移 70px（底部 70px 渐变过渡），让下巴露在卡片上方；Bento 卡场景不缩 A-roll（仅 Focus/Chapter 用 PiP）；卡片配色/元素/动画要丰富（Apple 系统色板 + rise/pop/slide/zoom）。采用统一 UI 设计系统（苹果/iOS 风 v5.8）：五平台安全区、iOS Large Title + Sheet + A-roll PiP、常驻 Sheet/无闪黑过渡、5 种 Apple 系统音按层绑定、封面居中无账号名/无免责；长停顿气口剪除并 warp 全部时间轴。BGM/音效只用真实现成素材（夸克网盘 项目/zzll/素材库/声音），B-roll 必须含真实软件界面录屏/截屏（zzll-screen-rec）。当用户说「剪这期口播」「剪一下 talk」「口播剪辑」「按流程剪视频」，或在 zzll 项目里给了新口播素材要出成片时使用。
---

# zzll-talk-jianji · 口播剪辑工作流 v1.8

口播成片的固定流水线。**核心口径：不锁时长，锁语速；风格按前端 UI 设计系统分层（苹果/iOS 风已定稿）；门禁量成片不量计划。** 时长是「定稿字数 ÷ 语速」的结果，锁死时长会逼着删内容或硬加速。

## 0. 总原则（第 1 条：先确认剪辑路径）

1. **剪辑前先问用户：用哪条剪辑路径？**（2026-12-26 用户新规，取代 v1.1「必须剪映」红线）
   拿到素材后可以先做转写/定稿/EDL 等前置，但**动手剪辑前必须用 AskUserQuestion 或对话向用户确认**：
   - **路径 A：剪映 MCP** —— 剪映助手 Agent 执行；可视化工程、素材库丰富；**按任务消耗剪映积分**（实测 20261225 期 220–760 积分/轮；积分不足会返回 `entitlement_required`，需用户本人开通/充值，不能代付）。
   - **路径 B：程序化渲染** —— PIL/numpy/ffmpeg 逐帧合成 + 真实素材库；**0 积分、可复现**；步骤见 `references/non-jianying-path.md`（源于 wiki/08 第十节）。
   - **路径 C：其他工具/技术** —— 用户指定或可用的其他剪辑工具/技术（Premiere / DaVinci / FFmpeg 脚本等），按用户意见执行。
   用户选定后写入 `$W/project_state.json` 的 `editing_path`（`jianying` / `programmatic` / `other:<name>`），全程按该路径执行；**不得默认走剪映，也不得擅自换路径**。用户未确认前只做前置，不开始剪辑。
2. **时长不设限**，只锁语速（目标 5 字/秒，看有效语速）。
3. **能提前定死的全部提前定死**：删留、时间点、素材、验收标准都由我们出表；执行工具/助理只按表做，不做创意决策。
4. **时间点来自冻结后的真实时间轴**，不靠估；硬指标由脚本判，不靠眼。
5. **声音只用真实现成素材**（2026-12-26 用户反馈 + 12-27 定稿）：BGM / 音效优先新库 `~/项目/zzll/素材库/声音/BGM与音效/Mixkit_口播/`（Mixkit 免费可商用；31 BGM + 75 SFX，选曲先查 `BGM_有效时长.md`），旧 MG SFX 授权存疑不再使用；**禁止 numpy/合成器现造音效**。音效分两档：**普通简约成片**默认不加或只留 2–3 个极轻转场；**苹果/iOS 分层 UI 成片**按层/子层绑定 5 种 Apple 系统音（Chapter `Blow` / Focus `Tink` / 行滑动与对话卡 `Pop` / 强调卡与 push `Glass` / 信息卡 `Bottle`；v5.5 共 31 事件，峰值 0.10–0.22，样本峰值对齐，同子层一致）。**BGM 必须全程可听**（曲目覆盖全长无尾部静音，比人声低 8–10dB / v5.5 实测 −13.5dB、气口落差 ≥8dB，ducking −3dB）；目录、选材与最终映射见 `references/sound-library.md` 与 `wiki/研究/口播剪辑/05_音效与BGM学习.md`。
6. **B-roll 必须有真实软件界面**（2026-12-26 用户反馈）：涉及工具/平台/操作步骤时，优先放**真实软件界面的录屏/截屏**（用 `zzll-screen-rec` 自动录制/截屏并脱敏），logo 卡/文字卡只做补充；不能整片只有口播 + 字幕 + logo 卡。真实 UI 截图只保留窗口/App 标题，**画面里不写「真实界面/真实图片」**。
7. **统一 UI 风格系统（2026-12-28 定稿：苹果/iOS 风 v5.8）**：画面元素按前端设计系统分层（L0 iOS Large Title + 字幕、L1 Chapter、L2 Focus Sheet + A-roll PiP、L3 自适应 Bento 卡、L4 数据砖），**同层同字体/同动画/同音效，异层不同**；竖屏用 iPhone/iOS 系统风（不是 macOS 窗口）。最终硬规格见 `references/ui-style-system.md`（v5.8），参考实现 `细说ai剪辑/_work_apple/`，成片 `成片/12月26日口播-细说AI剪辑-苹果风-v5.mp4`。必须遵守：**五平台统一安全区 x∈[100,900] / y∈[160,1520]**（左侧留 100px 呼吸区，视频号里不贴左边）；**不要账号名「周周来了2046」、不要「个人观点，仅供参考」、不要 emoji 贴纸、不要闪白/震动、不要「第 0x 部分」小字、不要在画面写「真实界面」**；封面/胶囊底不透明，**Bento 卡底半透明深色玻璃 alpha≈175（2026-12-28 三次反馈）**、文字保持清晰；**顶部 scrim 400px 且更淡、Header 上移（eyebrow y=178/title y=244），不盖头顶**；**状态切换不闪黑**（常驻 Sheet + 选中行滑动 / 整页 push）；B-roll 可与 A-roll 大小互换（B-roll 全屏 + A-roll PiP 280×360@(620,1040)、完整脸裁剪）；**Bento 卡场景保持全屏 A-roll + 底部卡，不要缩 A-roll 小 PiP（2026-12-28 二次反馈）；仅 Focus/Chapter 保留 280×360 PiP**；**卡片底部留白自动裁到内容（自适应高度 210–420）**；**B-roll 出现时间逐句对齐字幕，不能提前/错位；结尾口号卡默认不做（如「加油吧人类」已删）**；**卡片配色/元素/动画要丰富：Apple 系统色板（蓝/青/靛蓝/紫/粉/橙/黄/绿/薄荷/红）+ 彩色光晕/icon 砖/2×2 tiles/iOS 开关/进度环/引用气泡/渐变 CTA，入场 rise/pop/slide/zoom 变化，禁用 emoji/闪白/震动**；Bento 按内容自适应高度；**成片开头不拼封面（0s 就是正片）；封面按平台生成多尺寸（3:4 1080×1440 / 4:3 1440×1080 / 16:9 1920×1080），整体居中、顶部留安全区、无账号名无免责；整张封面优先用中转站 gpt-image-2 以本期源片帧图生图直接生成（3:4/4:3/16:9 独立构图，文字写进提示词并检查零错字），再缩放精确尺寸；上传时按平台选择对应尺寸**；御三家卡仅保留标题 + 放大的 GPT/Claude/Gemini 图标（无小字）。
8. **标准有实测依据，门禁量成片**（2026-12-27 两轮学习迭代 + 苹果风 v5.5 复盘）：剪辑标准见 `wiki/研究/口播剪辑/08_学习成果.md`，验收记录见 `09_验收质疑与迭代记录.md`；要点与踩坑见 `references/talk-edit-standards.md`、`references/retro-20261227-apple-ios.md`。素材包 `~/项目/zzll/素材库/剪辑素材包/`（手法库、模板生成器、字幕预设、检查表、样片门禁 `check_pilot.py`）。硬规则：卡片不重叠且在句子边界交接；苹果/iOS 风下字幕统一 (500,1472)、62px、行宽 ≤780；字幕时机对语音起点实测（≤0.15s）；`_work/subs.json` 是输出时间，不要再减偏移；**剪后必须量成片**。

**路径约定（每期开工先建目录，后续命令统一用这三个变量）**：
```bash
D=~/项目/zzll/<本期目录>; W=$D/_work; S=~/.agents/skills/zzll-talk-jianji/scripts
# 本期目录可用日期（20261225）或项目名（细说ai剪辑 / 细说agent）
mkdir -p $W $D/成片 $D/封面
```
素材 `$D/`；工作文件 `$W/`；成片 `$D/成片/`；封面 `$D/封面/`；脚本在 `$S/`。下文 `scripts/` 即 `$S/`。
**本期专属内容（和谐表、禁用词、必留词、script_keep）每期必须改写**——模板里的示例只是 20261224 那期的。

**项目状态文件 `$W/project_state.json`**（贯穿全流程，避免上下文丢失后接不上）：
```json
{"editing_path":"<用户确认的路径: jianying|programmatic|other:xxx>",
 "hostConversationId":"<首次 create 响应里的>","projectId":"<create 响应>","name":"<工程名>",
 "agentSessionId":"<响应/ get_agent_sessions>","contextVersion":"<每次 get_task 返回的最新值>",
 "xml":"<applied_draft.xml 绝对路径>","round":1}
```
每次 create/submit/get_task 响应后更新它；`submit_task` 的 `projectId/agentSessionId/contextVersion` 全部从这个文件取。路径 A 的 MCP 细节见 `references/jianying-mcp.md` / `references/jianying-capabilities.md`；路径 B/C 见 `references/non-jianying-path.md`。

---

## 1. 转写 + 定稿（人机一起，这一步决定一切）

1. **转写**：
   ```
   HF_HUB_OFFLINE=1 python3 scripts/transcribe.py <源视频> --out _work/transcript_raw.json
   ```
   本地 faster-whisper `small`，带**词级时间戳**（`HF_HUB_OFFLINE=1`，`vad_filter=True`，`word_timestamps=True`）。产物 `_work/transcript_raw.json`：`[{start,end,text,words:[{w,s,e}]}]`。
2. **定稿**：用户/我们定「保留句 / 删除区间（口误、重复、啰嗦）/ 字幕和谐表 / 必留词 / 语音消音点」。
3. **语速口径**（替代时长目标）：
   - 全片**有效语速**（中文字数 ÷ 字幕覆盖时间，扣停顿）**4.4–5.6 字/秒 PASS**，4.0–6.0 WARN，以外 FAIL；含停顿时速约 4.5–4.9。
   - 每 20s 窗口有效语速 3.8–6.0 PASS，<3.2 或 >6.5 FAIL。
   - 连续口播段（字幕间隔<0.25s 合并，≥0.8s）最快 ≤6.5 PASS；中位 3.5–5.5。
   - 气口：字幕间隔 >0.5s WARN，>1.0s FAIL（疑似漏剪）；句间保留 0.15–0.25s 气口，**不做 1.05× 这种全局统一加速**。
   - 每行字幕 ≤14 字 PASS。
   - 报数：`定稿字数 ÷ 5 ≈ 预期时长`（只报，不卡）。
4. **定稿后先跑一遍语速体检**（用 transcript.json 或定稿文本）：
   ```
   python3 scripts/speaking_rate.py <日期>/_work/transcript_raw.json
   ```
   超速句 → 删字，不要硬加速。

## 2. 粗剪 = 出 EDL → 第一轮主轨（路径 A 剪映 MCP / 路径 B 程序化）→ 冻结时间轴

> 路径 A（剪映 MCP）按下面 2～4 步执行；路径 B（程序化渲染）的等价步骤（build_timeline.py → build_subs.py → frozen 表）见 `references/non-jianying-path.md`。两条路径的 EDL 口径、冻结时间轴格式、语速体检完全一致。

1. **EDL 表**（写 `$W/edl.json`，**时间基准是源片时间**）：`{ "deletions": [{"src_start":..,"src_end":..,"why":"口误/重复/气口"}], "keep_segments": [{"src_start":..,"src_end":..,"text":"..","speed":1.0}] }`。
   - 先跑自动对齐（把定稿文本和词级转写逐字对齐，未对齐的=删除）：
     ```
     python3 $S/edl_builder.py $W/transcript_raw.json $W/final_script.txt --out $W/edl.json
     ```
   - 它给的是「初稿」：看 `WARN`（定稿对齐率 <97% 说明有识别错字/漏句，人工改定稿用词）；看 `deletions` 列表人工过一遍。**气口规则**：`keep_segments` 相邻段之间的删除区间若 <0.12s 会被并回保留（不切碎），>0.3s 的静音/嘴部准备动作保留在 deletions 里删掉；句间自然气口 0.15–0.25s 由 keep 边界留出。
   - `speed` 一律 1.0（v2 原则：不全局加速；某段超速改删字，不在这里改 speed）。
   - 复杂重录（同义改写、语序调整）对齐会下降，此时手工按词级时间戳写 `keep_segments`。
2. **剪映 MCP 第一轮：只做「主轨按 EDL 重建 + 字幕 + BGM」——不加任何贴纸音效。**
   - 工具链：`create_and_submit_task`（新工程）/ `submit_task`（已有工程）→ `poll_task.py` 轮询 → `get_task`。
   - 提交 payload 见 `references/jianying-mcp.md`（`kind:"editor"`、`requestId`、`hostConversationId`、`user_request`、`attachments`…）。**user_request 里必须把 EDL、定稿、和谐表逐条写死**。
3. **冻结时间轴**：读 `applied_draft.xml`（路径 `<draft>/.agent/workspace/timelines/<tid>/blueprint/applied_draft.xml`），产出 `_work/frozen_timeline.json` + `.md`：
   ```
   python3 scripts/frozen_timeline.py <applied_draft.xml> --out _work/frozen_timeline.json --md _work/frozen_timeline.md
   ```
   每句 `{idx,start,end,dur,chars,rate,text,gap_after,flag}`；flag = `fast`（所属连续口播段 >6.5）/ `slow`（≥4 字且 <3.0）/ `gap`（后气口 >0.5s）。**后面剪辑表/素材表的时间全从这张表抄。**
4. **回查**：`python3 scripts/speaking_rate.py <applied_draft.xml>`；有 fast/gap、和谐词漏改 → 回 1/2 修，**冻结后才往下走**。（第一轮不带素材，所以不查变化间隔；变化间隔是第二轮+导前门禁的事。）
5. **长停顿气口清理（2026-12-27 用户新规，v1.3）**：内部静音 >0.5s（或明显换气停顿、听众会以为卡住）要剪掉，保留 0.15–0.28s 自然气口；句首/段首残留口误（如「做到这…」「有有」）按 20ms RMS 包络 + 频谱/共振峰确认边界后按帧剪，**不要只信 ASR 词时间戳**（长停顿处会漂移）。程序化路径用 `_work_apple/apply_pause_cuts.py` 模式在输出时间轴统一切：拆 timeline、warp subs/plan 全部时间与 SFX `start`，再对剪后 `voice_cut` 做 ASR 复核 + 门禁「段首残留」+ 语速/气口复跑。`scripts/speaking_rate.py` 已修正：末尾不足 80% 的残窗不计入 20s 窗口（避免 204s 成片 200–204s 假超速）。

## 3. 验收标准（和剪辑表同时定，甚至先定）

先写进 `edit_spec.json` 的 `gate` 段，再写剪辑表。门禁脚本：`scripts/pre_export_gate.py`。

| 家族 | 检查 | 通过线 |
| --- | --- | --- |
| A 语速 | 全片有效/20s窗口/连续口播段/气口/每行字数 | 见 §1 口径 |
| B 字幕 | 禁用词 / 必留词 / 条数 / 段首残留（每段起点→首句字幕 ≤0.6s） | 0 禁用；必留词在；≥60 条；段首无口误/静音残留 |
| C 素材映射 | 贴纸/音效/特效/B-roll 的 start 落在某句字幕 ±0.35s 内 | 0 未匹配 |
| C2 音效 | 同刻不叠两个音效（<0.15s 视为同刻） | WARN |
| D 密度 | 贴纸 6–30（苹果/iOS 风贴纸=0，由分层卡片/Sheet/数据砖构成素材）；**音效两档：默认 0–3 个极轻转场；苹果/iOS 分层 UI 按 5 类系统音/子层一致（v5.5 共 31 事件），由 `gate_apple.py` 校验分层一致与对齐**；B-roll/卡片 0–17；特效 0（苹果/iOS 风禁用闪白/震动）；BGM 存在且全程可听；**最长无任何素材变化 ≤12s，>18s FAIL** | 硬性 |
| E 音频 | −16±1.5 LUFS（v5.5 实测 −16.5）；TP ≤ −1 dBFS；0 个 0dB 削波样本；气口落差 ≥8dB（BGM 全程可听新标准；无 BGM 时 ≥12dB）；包络跳变 ≤20%（超出仅 WARN） | 硬性 |

**人检（打分，对照爆款节拍表）**：前 3 秒钩子、每 15 秒亮点、情绪曲线、CTA、说服力；对着同人设爆款节拍表做 gap 分析（不是自评「挺好」）。

## 4. 剪辑表（路径 A：剪映原生；按冻结时间轴 + 功能分层）

> 路径 B/C 的剪辑表字段见 `references/non-jianying-path.md`（type 写 程序化元素：字幕/信息卡/重点块/B-roll 录屏/logo/音效/BGM/关键帧特写）。

**先读 `references/jianying-capabilities.md`**：那张表写清了剪映能做什么、在 XML 里长什么样、剪辑表里用什么词写。

每行（剪映字段）：`t（成片秒）→ type（剪映类型）→ content（剪映里搜什么/是什么）→ dur → pos → anim → vol → 对应字幕 → func（信息功能）`。

- **type 只用剪映的词**：`花字 / 文字模板 / 贴纸 / 音效 / 特效 / 转场 / 小窗视频（画中画）/ 图片 / 动画 / 关键帧 / BGM`。
- **content 写剪映能搜到的描述**：不要写「画一个白底卡片、两行字」；写「花字：震惊瘫坐 橙色大字」「贴纸：惊讶表情」「音效：金币」「特效：速度线」「小窗视频：新闻滚动 2 秒」。
- **素材优先级（剪映生态）**：① 剪映素材库（贴纸/花字/文字模板/音效/特效/转场/BGM，同系列同风格）→ ② 剪映原生能力（`create_ai_package` 智能包装、`create_ai_image/video` AI 补镜、字幕识别）→ ③ 我们准备的真实素材（录屏/截图 → `zzll-screen-rec` → attachments）→ ④ 生成图/视频 → ⑤ 外链素材（注意版权）。
- **节拍**：每 3–5 秒一个变化，**最长 ≤12 秒**；前 30 秒密度最高；留白区（5–8 秒纯口播）至少 1 处。
- **避让**：不遮脸（y 30–55%）、不遮字幕（y 72–88%）、同刻不叠两个音效、一个时刻只出现一个元素；苹果/iOS 风以安全区 **x 100–900 / y 160–1520** 为准，字幕中心 (500,1472)、Bento 卡底边 1400，右侧 180px 留给互动栏；封面与成片均不出现账号名、身份后缀、免责声明。**B-roll 落位前检查是否挡脸：会挡就把 A-roll 缩成小 PiP（220×280/240×300）移到 B-roll 上方或下方空区。**
- **苹果/iOS 分层版式（2026-12-27 定稿，竖屏按 iOS 手机系统）**：
  - 顶部 → **iOS Large Title**：eyebrow「AI 时代 · 能力拆解」24px @ (100,184) + 大标题「细说 Skill」56px @ (98,250)，A-roll 整体上移 70px（aroll_y=-70，底部 70px 渐变过渡）+ 顶部 scrim 470px；不要旧两行标题/身份条/「个人观点，仅供参考」。
  - 字幕 → 单一档 62px PingFang Semibold、中心 (500,1472)、行宽 ≤780、关键词青色 `#64D2FF`、柔和投影（不再用两档字幕/白底重点块）。
  - 重点 B-roll → **Focus 场景**：模糊 A-roll 背景 + iOS Sheet（宽 800、x=100–900、顶 y=300、圆角 44、grabber）+ A-roll PiP 280×360@(620,1040)（裁剪 [140,100,940,1167] 完整脸）。剪映里用「画中画/小窗视频 + 关键帧缩放/位置」或直接放预制 PNG/录屏素材实现。
  - 章节 → 与 Focus 同构（模糊 A-roll + 大字 overlay + PiP），**不要「第 0x 部分」小字**；状态切换用常驻容器 + 选中行滑动 / 整页 push，**禁止整页淡入淡出闪黑**。
  - 信息卡/清单/对比 → **Bento 浮动卡**：宽 800、x=100–900、底边 y=1400、按内容自适应高 210–420、半透明深色玻璃 alpha≈175 + Apple 彩色 accent 光晕/色条/icon 砖/tiles/开关/进度环等，入场动画 rise/pop/slide/zoom；**不缩 A-roll（保持全屏 A-roll + 底部卡）**；无 emoji 贴纸/无闪白震动；数据 → **L4 数据砖**。
  - 剪映原生对应：标题/字幕用文字模板+花字；卡片/章节/数据砖放预制 PNG（attachments）；A-roll PiP 用画中画+关键帧；动效统一 easeOutQuint/Cubic 上滑淡入；音效按 §0 第 5 条分层绑定。
- 模板：`assets/edit_spec_template.json` 复制成 `<日期>/_work/edit_spec.json` 改（已按剪映字段改版）。

## 5. 素材准备（按表收集/生成）

- **声音（BGM / 音效）——只用真实现成素材**：优先在夸克网盘 `项目/zzll/素材库/声音/`（本地镜像 `~/项目/zzll/素材库/声音/`）的分类目录里选（`references/sound-library.md`）；**禁止用 numpy/合成器现造音效**。路径 A 可在剪映素材库里搜现成音效/音乐作为补充，但不得用合成音效替代。
- **B-roll——必须包含真实软件界面**：凡涉及工具/平台/操作步骤，优先用 `zzll-screen-rec` 录/截真实界面（网页/客户端/工具窗口）并脱敏：
  - `demand.py` 识别需要界面素材的句子 → `recorder_web.py` / `record_screen.py` 录制 → `redact.py` 脱敏 → `$D/录屏/final/` + `screen_assets.json` → 回填剪辑表。
  - **不能整片只有口播 + 字幕 + logo 卡**；logo 卡/文字卡只补充。
- 其余素材按剪辑表逐条落盘：`_work/materials/` 或 `<日期>/素材/类型_描述_时间.png|mp4`，记录来源（自拍/截图/生成）。
- 视频素材 9:16 1080 宽；图片放大到 22% 小窗不糊；生成图留来源（平台要 AI 合成声明）。
- 落盘后回填剪辑表实际文件名；提交时 `attachments` 列绝对路径（单批 ≤10 个）。

## 6. 路径 A 剪映 MCP 第二轮：按表执行（剪映原生包装）

> 路径 B 程序化渲染按 `references/non-jianying-path.md` 直接构建 `build_elements/build_subs/render_video`。

- 一次任务提交完整剪辑表（贴纸/花字/音效/特效/转场/动画/关键帧/B-roll/BGM 时间点全部写死，**用剪映的词写**，见 `references/jianying-capabilities.md`）。`submit_task` 的 payload 从 `$W/project_state.json` 取 `projectId/agentSessionId/contextVersion`，`requestId` 递增（`-002`），`attachments` 里列出 `$W/materials/` 下本期素材的绝对路径；**user_request 里逐行贴剪辑表**（模板见 `assets/edit_spec_template.json` 的 `materials`）。
- **位置映射**：剪辑表写 `左上/右上/左下/右下/顶部/右侧`，剪映 transform 用 `offset_x/offset_y`（如 右上≈`offset_x=25~31%, offset_y=33~34%`；左下≈`offset_x=-28%, offset_y=31%`）——**偏移是「从中心往该方向」的百分比，实际值以第一轮 XML 里可用锚点为准，别猜，读回来看**。
- 完成后读 XML 逐条对表（`python3 $S/pre_export_gate.py <mp4> --xml <xml>`）；不一致列差异再修，**不重做整轮**；更新 `project_state.json` 的 `contextVersion`。

## 7. 导前门禁（不过不导出）

```
python3 $S/pre_export_gate.py <导出文件.mp4> --xml <applied_draft.xml> --spec $W/edit_spec.json --json > $W/gate_report.json
```
- FAIL → 改剪辑表/spec 再跑；**`--spec` 文件不存在时脚本直接报错退出（不会静默用默认值）**；`--xml` 缺失 → 脚本给 FAIL（确实只想查音频就显式加 `--audio-only`）。
- **路径 B 苹果/iOS 风**用 `$W_apple/gate_apple.py`（模板：`细说ai剪辑/_work_apple/gate_apple.py`）：除 A–E 外还查「段首残留」、音效 8 个子层一致性与峰值对齐、贴图禁忌文字（账号名/真实界面/个人观点等）、画面变化间隔 ≤12s；把成片路径传给脚本即可（默认在自身目录找 plan/timeline/subs）。v5.5 基线：0 FAIL / 1 WARN（包络跳变 24.7%）、−16.5 LUFS / TP −2.3 / 0 削波、语速 4.73 字/秒、气口落差 8.7dB。
- 只在导出后跑也可以（导出 → 门禁 → 不合格不发布，回退上版）。
- **实跑顺序建议**：export → gate（全查，FAIL 改）→ audio_master → gate → 抽帧人检 → 制作多尺寸封面 → 复制正片到 `$D/成片/`（**不再执行 cover_prepend**）。

## 8. 导出 + 后处理（视频流不重编码）

1. 路径 A：`export_video` 导出**无封面版**（`confirmed:true`、`directory`、`resolution:"original"`、`format:"MP4"`）。路径 B：`render_video.py` 直接输出无封面正片（见 `references/non-jianying-path.md`）。
2. 响度 mastering：`python3 $S/audio_master.py <导出的无封面mp4> $W/master_v1.mp4 --target -16 --tp -1.0` → 复跑门禁 E 家族。
   - 原理：loudnorm 两遍（测量 → 动态归一化），`-c:v copy`，AAC 会让真峰值回升 0.5–1.5dB，脚本自动逐档收 TP；纯 gain+limiter 到不了 −16，别用。
3. **多尺寸封面（2026-12-28 新规：不拼片头，按平台尺寸分别生成）**：成片直接输出 `master_v1.mp4` 作为最终正片（第 0 秒就是正片，不再 `cover_prepend`、不再编码 0.1s 封面、不再给成片时间 +0.1s）。在 `$D/封面/` 生成一套独立排版的封面：
   - **`cover_1080x1440.png`（3:4）**：抖音竖封面、视频号、快手、小红书
   - **`cover_1440x1080.png`（4:3）**：抖音横封面、B站首页推荐封面
   - **`cover_1920x1080.png`（16:9）**：B站个人空间封面
   - 各尺寸必须按各自画布重新排版（标题/人物/胶囊位置适配，不能把 3:4 直接裁切）；统一风格、无账号名、无「个人观点，仅供参考」、无「真实界面」、不透明底；安全区与居中规范见 `references/cover-safe-area.md`。
   - 参考实现：`细说ai剪辑/_work_apple/make_cover_apple.py`（v1.4 已扩成一次输出 `cover_1080x1440` / `cover_1440x1080` / `cover_1920x1080`，横版为独立排版）。`cover_prepend.py` 仅作旧流程兼容，默认不再使用；除非用户明确要求片头封面。
   - **代码生成贴图必须不透明（2026-12-27 用户反馈「透明背景导致看不清字」）**：iOS Sheet/卡片底 `#1C1C1E/#2C2C2E`、dark gradient `#1E1E21→#121214`、chips/pill/focus ring 均 alpha 255（封面玻璃胶囊也 alpha 255）；禁止用 205/234/240 等半透明底承载文字。
4. 抽帧联络表看画面（不遮脸/不遮字幕/贴纸不崩）；人检打分；不合格回 §4/§6。
5. 版本日志：`_work/versions.md` 记一行（版本/文件/指标/时间）；旧版备份 `_work/vN_final_<日期>.mp4`。

## 9. 发布

用 `zzll-publish` skill：先 `precheck.py` 预检并把发布计划表给用户确认一次（计划表会列出每个平台对应的封面文件），再上传、填表、回查（各平台的坑见该 skill 的 `references/platforms.md`）。**上传时按平台选择对应封面尺寸**：抖音 3:4+4:3、B站 4:3+16:9、视频号/快手/小红书 3:4，不再用首帧或片头封面。抖音 / B站 / 视频号 / 快手直接发布；**小红书只存草稿**；标题话题按 `$W/publish/publish_meta.json`（模板在 `~/.agents/skills/zzll-publish/assets/`）；发完把记录追加到 `wiki/07-多平台发布手册.md` 第九节。

## 10. 复盘回流

每期把「掉完播的句子、无效素材、语速超标的段」记回 `wiki/08-剪辑工作流.md`，更新下期模板、素材库标签和门槛值。

---

## 一页速查

```
§0 向用户确认剪辑路径（A 剪映 MCP / B 程序化渲染 / C 其他工具）
→ §1 转写定稿(语速口径) → §2 EDL + 第一轮主轨 → 冻结时间轴 → §3 验收标准
→ §4 剪辑表(剪映原生 或 路径B程序化；≤12s必变化) → §5 素材(真实声音库·真实界面录屏 B-roll) → §6 按表执行
→ §7 pre_export_gate (FAIL不导) → §8 导出·audio_master·门禁复跑·多尺寸封面(3:4/4:3/16:9)·抽帧人检
→ §9 按07手册发5平台(小红书存草稿) → §10 复盘回流
```

**里程碑验收点**：用户确认的剪辑路径（editing_path）/ 冻结时间轴表 / 门禁 PASS / 成片指标 JSON（语速三项 + LUFS/TP/0削波 + 变化间隔 + 素材映射）/ 5 平台发布记录。任何一条没有，不算这一期做完。

**交付前自检**：`python3 $S/selftest.py` 应 22 PASS / 0 FAIL（语速判别、冻结表、EDL、gate 触发、二进制可用性）。

## 本 skill 的边界（做到哪、做不到哪）

- **剪辑路径由用户确认**：不做「必须剪映」的唯一路径。路径 A（剪映 MCP）需要剪映积分（不足需用户充值）；路径 B（程序化渲染）0 积分；路径 C 按用户指定工具。切换路径前须再次确认。
- **声音/ B-roll 硬要求**（v1.3）：BGM 只用现成真实素材库（`项目/zzll/素材库/声音/`），音效普通成片默认 0–3 个、苹果/iOS 分层 UI 按 5 类 Apple 系统音分层绑定，禁止合成/旧 MG SFX；B-roll 必须含 `zzll-screen-rec` 产出的真实软件界面录屏/截屏，logo 卡只补充。
- **苹果/iOS 风格规格已定稿在 `references/ui-style-system.md`（v5.7）**，参考实现 `细说ai剪辑/_work_apple/`；换主题（小米/华为/豆包等）时保留分层/安全区/不闪黑/音效分层原则，换 tokens 与系统音色。
- 脚本只在 20261224 这一期成片上实测校准过（见 `references/calibration.md`）；新片首跑可能需要微调阈值。
- 声音脚本假定源素材是单人普通话口播、一次录音；多机位/多段素材需改 EDL 结构。
- 字幕文本依赖剪映识别 + 我们手动和谐表；没有自动"错别字发现"，需要人（或 LLM）读一遍字幕。

## 文件

| 路径 | 用途 |
| --- | --- |
| `scripts/transcribe.py` | 本地 faster-whisper 转写（词级时间戳）→ transcript_raw.json |
| `scripts/speaking_rate.py` | 语速体检（xml/srt/json 三输入；三口径 + 判定） |
| `scripts/frozen_timeline.py` | 冻结时间轴表（逐句 start/end/字数/语速/flag，json + md） |
| `scripts/edl_builder.py` | 从 transcript_raw.json + 定稿文本自动对齐算 EDL 删除区间初稿（20261224 实测：385.9s → 保 179s、删 206.9s，55 keep） |
| `scripts/selftest.py` | 无外部素材自检（语速判别/冻结表/EDL/gate 触发/ffmpeg 可用性） |
| `scripts/pre_export_gate.py` | 导前自动门禁（A–E 五家族，任一 FAIL 退出码 1） |
| `scripts/audio_master.py` | 音频 loudnorm 两遍 mastering，视频流 copy |
| `scripts/cover_prepend.py` | **旧流程兼容**：0.1s 封面 `-c copy` 拼接；2026-12-28 起默认不再使用（成片开头不拼封面） |
| `scripts/mcp_client.py` | 剪映 MCP stdio 客户端（NODE_BIN/JIANYING_MCP_BIN 自动发现） |
| `scripts/poll_task.py` | 轮询 get_task 到终态（`--workdir` 存 poll_state/poll_log） |
| `scripts/ffmpeg_util.py` | ffmpeg/ffprobe 路径发现（FFMPEG/FFPROBE 环境变量 → PATH → WorkBuddy 自带） |
| `assets/edit_spec_template.json` | 剪辑单 + 素材表 + gate 阈值模板 |
| `references/jianying-mcp.md` | 剪映 MCP 调用细节、payload 形状、踩坑 |
| `references/jianying-capabilities.md` | **剪映能力地图**：剪映能做什么/XML 证据/剪辑表剪映字段/素材生态优先级（写表前必读） |
| `references/non-jianying-path.md` | **路径 B 程序化渲染 / 路径 C 其他工具**：非剪映剪辑的可复用流程、脚本入口与约束 |
| `references/cover-safe-area.md` | **多尺寸封面规范（v1.4）**：平台尺寸矩阵 3:4/4:3/16:9、各比例版式与安全区、文件名与上传映射；无账号名/无免责；不再片头拼封面 |
| `references/ui-style-system.md` | **统一 UI 风格系统 v5.8（苹果/iOS 定稿）**：tokens、扩展 Apple 色板与元素/动画库（rise/pop/slide/zoom）、五层布局坐标（x=100–900）、Bento 不缩 A-roll、Focus PiP、常驻 Sheet 无闪黑、5 类 Apple 系统音 31 事件映射、BGM 参数、封面、门禁、复盘要点 |
| `references/sound-library.md` | **真实声音库目录 + 苹果/iOS 音效分层定稿**：Mixkit 库分类/授权、5 个 Apple 系统音峰值/偏移、BGM −13.5dB/duck −3、长气口校准 |
| `references/talk-edit-standards.md` | **口播剪辑标准要点 + 两轮实测结论 + 踩坑**：变化三级、字幕时机、音效对齐、闪避参数、成片实测门禁 |
| `references/retro-20261227-apple-ios.md` | **《细说AI剪辑》苹果/iOS v5.5 复盘**：v1→v5.5 迭代时间线、根因与解法、验收数字、下期 checklist |
| `references/calibration.md` | 阈值如何从本期数据校准（含 v4/v5/v6/master 对照） |

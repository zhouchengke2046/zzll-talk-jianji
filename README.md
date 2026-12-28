# zzll-talk-jianji

口播视频剪辑工作流 skill（v1.8）· **talk video editing agent skill**

一个可被 AI agent 直接加载的口播剪辑 skill：从口播原片和文案出发，完成转写定稿 → EDL 粗剪 → 冻结时间轴 → 分层视觉/声音 → 渲染 → 门禁验收 → 多尺寸封面 → 发布。成片开头不再拼封面；按平台生成 3:4/4:3/16:9 封面，发布时选对应尺寸。内置苹果/iOS 风 UI 设计系统（v5.8 定稿）、五平台安全区、真实声音素材库规则、长停顿气口剪除、成片门禁与复盘踩坑。

## 安装

```bash
git clone https://github.com/zhouchengke2046/zzll-talk-jianji.git ~/.agents/skills/zzll-talk-jianji
```

或直接把本仓库复制/软链到 agent 的 skills 目录，保证目录名为 `zzll-talk-jianji`、根目录有 `SKILL.md`。ZCode / Claude Code / 其他支持 `SKILL.md` 的 agent 会按目录名 `zzll-talk-jianji` 识别。

## 触发方式

当用户说：

- 「剪这期口播」「剪一下 talk」「口播剪辑」「按流程剪视频」
- 在 zzll 项目里给了新口播素材（视频 + 文案）要出成片

或在支持 slash skill 的 agent 里调用 `zzll-talk-jianji`。

## 核心内容

- `SKILL.md`：完整工作流（先确认剪辑路径 → 转写定稿 → EDL → 时间轴 → 剪辑单 → 执行 → 门禁 → 导出/响度 → 多尺寸封面 → 发布 → 复盘）
- `references/ui-style-system.md`：苹果/iOS 风统一设计系统 v5.8（tokens、扩展 Apple 色板/元素/动画库、x=100–900 内容列、Bento 不缩 A-roll、Focus PiP、常驻 Sheet/无闪黑过渡、5 类 Apple 系统音 31 事件、BGM 参数、封面、门禁）
- `references/cover-safe-area.md`：多尺寸封面规范 v1.5（3:4/4:3/16:9 整张封面由中转站 gpt-image-2 以本期源片帧图生图直接生成，按平台选择；不拼片头）
- `references/sound-library.md`：真实声音素材库与 Apple 系统音分层定稿
- `references/non-jianying-path.md`：路径 B 程序化渲染模板（`_work_apple`）与路径 C
- `references/retro-20261227-apple-ios.md`：《细说AI剪辑》v1→v5.5 复盘与下期 checklist
- `references/talk-edit-standards.md`、`calibration.md`、`jianying-*.md`：标准、标定与剪映 MCP 能力
- `scripts/`：转写、语速体检、EDL、冻结时间轴、门禁、响度、剪映 MCP 客户端等（`cover_prepend.py` 仅旧流程兼容）
- `assets/edit_spec_template.json`：剪辑单 / 素材表 / gate 阈值模板

## 关键标准（v1.8）

- **先问剪辑路径**：剪映 MCP / 程序化渲染 / 其他工具，用户确认后才开始剪。
- **不锁时长，锁语速**；门禁量成片，不量计划表。
- **五平台安全区**：`x 100–900 / y 160–1520`（左侧 100px 呼吸区）。
- **最新视觉反馈（2026-12-28）**：A-roll 上移 70px+底部渐变；顶部 scrim 400px 更淡、Header 上移不盖头顶；Bento 卡半透明（alpha≈175）+ 自适应高度 210–420（自动裁底部留白）；B-roll 逐句对齐字幕；结尾口号卡默认不做；**多尺寸封面整张由 gpt-image-2 图生图直接生成**（参考本期源片帧，不复用旧底图）。
- **苹果/iOS 风**：iOS Large Title + A-roll 下移 190px；Focus Sheet（宽 800、x=100–900、顶 300）+ PiP 280×360@(620,1040)；Bento 宽 800、自适应高 230–370、底 1400（全屏 A-roll + 底部卡，不缩 A-roll）；字幕 62px @ (500,1472)、行宽≤780；Apple 系统色板 + 彩色元素 + rise/pop/slide/zoom 动画；状态切换不闪黑（常驻 Sheet + 行滑动 / 整页 push）。
- **声音**：真实现成素材；普通成片音效默认 0–3 个，苹果/iOS 分层 UI 用 5 类 Apple 系统音按层绑定（31 事件）；BGM `Rest Now` offset 10s、rel −13.5dB、duck −3dB、气口落差 ≥8dB。
- **清理**：长停顿气口 >0.5s 剪掉并 warp 全时间轴；段首口误用包络/ASR 复核。
- **禁止**：账号名「周周来了2046」、「个人观点，仅供参考」、emoji 贴纸、闪白/震动、「真实界面」字样、「第 0x 部分」小字；透明底承载文字；合成音效；旧 MG SFX。

## 验证

```bash
python3 scripts/selftest.py
# ===== SELFTEST: 22 PASS / 0 FAIL =====
```

## 关键词

口播剪辑, talk video editing, AI video editing, agent skill, SKILL.md, 剪映 MCP, 程序化渲染, ffmpeg, Pillow, Apple iOS UI style, 安全区, 封面, BGM, 音效, 气口, 门禁, zzll。

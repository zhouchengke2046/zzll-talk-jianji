# 剪映 MCP 调用细节（jianying-mcp）

## 1. 启动

`scripts/mcp_client.py`（stdio JSON-RPC）：
- `python3 scripts/mcp_client.py list` 列出工具（2026-12 时 30 个）
- `python3 scripts/mcp_client.py describe submit_task` 看某个工具的完整 schema
- `python3 scripts/mcp_client.py callfile <tool> payload.json`

二进制发现顺序（`scripts/mcp_client.py`）：`NODE_BIN` 环境变量 → PATH 里的 `node` → `~/.workbuddy/binaries/node/platforms/*/versions/*/bin/node`；`JIANYING_MCP_BIN` → `~/.npm/_npx/*/node_modules/@capcut/jianying-mcp/bin/jianying-mcp.cjs`。
`MCP_CWD` 环境变量可给 MCP 进程设工作目录（默认当前目录）。
已验证：`python3 scripts/mcp_client.py list` 返回 `TOOLS: 30`。

## 2. 核心工具

| 工具 | 用途 |
| --- | --- |
| `create_and_submit_task` | 新工程 + 提交制作任务（kind=editor）。返回 taskId 如 `req-YYYYMMDD-talk-001` |
| `submit_task` | 已有工程再交一轮（同一 projectId/agentSessionId，新的 requestId） |
| `get_task` | 查状态；**按返回的 heartbeat 参数继续查**（`scripts/poll_task.py` 已封装） |
| `export_video` | 导出 MP4（`confirmed:true`、`directory`、`resolution:"original"`、`format:"MP4"`）；同一 requestId 轮询到 `videoPath/artifacts` |
| `preview_video` | 只预览不导出 |
| `get_jianying_state` | 查剪映客户端/工程就绪状态 |
| `get_agent_sessions` | 列出绑定的会话（agentSessionId、contextVersion） |
| `cancel_task` | 仅用户明确要求时停止任务 |

## 3. 提交 payload 形状

新建（`create_and_submit_task`）：
```json
{
  "kind": "editor",
  "requestId": "req-<日期>-talk-001",
  "hostConversationId": "<上次返回的 hostConversationId>",
  "name": "<工程名>",
  "user_request": "……（任务说明，逐条写死）",
  "context": "附件说明",
  "attachments": [{"path": "<绝对路径>/talk_xxx.mp4"}]
}
```
已有工程（`submit_task`）：带 `projectId`、`agentSessionId`、`contextVersion`（每轮更新，取上一次 get_task/`get_agent_sessions` 返回的最新值）、`requestId` 递增（`-002`、`-003`…）。

导出（`export_video`）：
```json
{"projectId":"<id>","requestId":"exp-<日期>-talk-001","confirmed":true,"title":"<工程名>",
 "directory":"<绝对路径>/_work/export_final","resolution":"original","format":"MP4"}
```

轮询：
```
python3 scripts/poll_task.py <taskId> editor 1800 --workdir <日期>/_work
```
输出里的 `TERMINAL` 表示终态；`NEEDS_ACTION` 表示有确认卡片（登录/问卷/积分/确认）——需要人工处理，同一 taskId 重跑。
积分：每轮任务消耗剪映积分（20261224 那期 8 轮≈1300+）。**轮次越少越省**：定稿+EDL 第一轮，素材表第二轮，小修最多第三轮。

## 4. 读时间线状态（XML）

草稿目录：`~/Movies/JianyingPro/User Data/Projects/com.lveditor.draft/<工程名>/`
时间线 XML：`.agent/workspace/timelines/<timelineId>/blueprint/applied_draft.xml`

元素结构（实测）：
- 主轨：`<video id=... ref="video2" track="track1" volume="200"><time duration="1466.666" material_start="1575" speed="1.05"/></video>`，**`start` 常常缺省**——按顺序累加 duration 得时间轴。
- 字幕：`<text ...><time duration=... start=.../><content join="inline"><sub color="#FFA41B" text="震惊瘫坐"/><sub color="#FFFFFF" text="啊朋友们"/></content></text>`；`start/duration` 单位毫秒。
- 贴纸：`<sticker ... track="auto_track7"><time duration="1366.666" start="100"/>` + `<transform offset_x="31%" offset_y="34%" scale="0.35"/>`。
- 音效：`<sound ref="sound1" track="auto_track1" volume="14"><time duration="1400" start="33.333"/>`。
- 特效：`<effect apply_type="global" ref="pkg_resource_..." track="auto_track3"><time duration="1200" start="105400"/>`。
- B-roll：`<video track="auto_track6"><time duration="2000" material_start="1000" speed="1" start="5800"/><transform ... width="22%" height="6.96%"/>`。
- BGM：`<audio id="bgm..." ref="music7" track="auto_track5" volume="13"><time duration="171733.333" start="0"/><fade in="1500" out="3000"/>`。

## 5. 踩过的坑

1. **逐段「智能响度」是坑**：给主轨 126 段每段加 `<smart_loudness target_loudness="-16">` 会把气口抬高 14–19dB，相邻段跳变>6dB 的 20 处。**响度一律导出后用 `audio_master.py` 外置处理**，draft 里只允许整片统一音量。
2. **`start` 字段缺省**：主轨段没有 start，必须累加。
3. **`studio_turn_failed`**：任务中途失败后，用 `submit_task` 在原会话续做（新 requestId + 最新 contextVersion），不要重新 create。
4. **素材是随机投的根源**：自然语言说「加点贴纸音效」= agent 随机挑；必须给逐条时间+类型+位置表。
5. **封面 overlay 整片重编码**：`overlay=enable='lt(t,0.1)'` 会把 507MB 压到 179MB；旧流程改用 `cover_prepend.py`（只编码 6 帧 + copy）。**2026-12-28 起不再在片头拼封面**，成片直接导出正片，封面按平台尺寸单独生成上传。
6. **要读回 XML 核对**：`export_video` 完成后 XML 才是事实；`pre_export_gate.py --xml` 直接吃它。

## 6. 20261224 实测时间线参数（参考）

- 成片 171.78s / 1080×1920 / 60fps / H.264 + AAC 44.1k stereo
- 主轨 126 段，平均 speed 1.05（这一期用了全局 1.05×；v2 起**不推荐**，改用删字/分段变速）
- 字幕 132 条、773 中文、覆盖 163.4s
- 贴纸 13 / 音效 12 / B-roll 4 / 特效 1 / BGM 1

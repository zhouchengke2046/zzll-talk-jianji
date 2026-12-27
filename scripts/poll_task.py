#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""poll_task.py — 轮询剪映 MCP 任务（get_task）直到终态。

用法：
  python3 poll_task.py <taskId> [kind=editor] [max_seconds=1800] [--workdir DIR]

状态文件（taskId 变化自动重置）写 --workdir（默认 $MCP_WORKDIR 或 cwd）：
  poll_state.json   记住 taskId 的 heartbeat.arguments
  poll_log.jsonl    每次 get_task 的原始响应，事后可回查
输出事件 [ev] 与 lastMessage/failure/cardPresentation；遇到 NEEDS_ACTION（需用户确认卡片）打印并退出 0，
等人工处理后再用同一 taskId 重跑。
"""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcp_client import MCP


def main():
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    workdir = os.environ.get("MCP_WORKDIR") or os.getcwd()
    if "--workdir" in argv:
        i = argv.index("--workdir")
        workdir = argv[i + 1]
        del argv[i:i + 2]
    task_id = argv[0] if len(argv) > 0 else "req-example-001"
    kind = argv[1] if len(argv) > 1 else "editor"
    max_seconds = int(argv[2]) if len(argv) > 2 else 1800
    os.makedirs(workdir, exist_ok=True)
    state_file = os.path.join(workdir, "poll_state.json")
    log_file = os.path.join(workdir, "poll_log.jsonl")

    start = time.time()
    m = MCP(cwd=workdir)
    try:
        m.init(timeout=180)
        args = {"kind": kind, "taskId": task_id}
        if os.path.exists(state_file):
            st = json.load(open(state_file))
            if st.get("taskId") == task_id:
                args.update(st.get("heartbeat_arguments", {}))
        print("START", json.dumps(args, ensure_ascii=False), flush=True)
        while time.time() - start < max_seconds:
            r = m.request("tools/call", {"name": "get_task", "arguments": args}, timeout=120)
            sc = r.get("result", {}).get("structuredContent", {})
            if not sc:
                print("NO_STRUCT", json.dumps(r, ensure_ascii=False)[:2000], flush=True)
                break
            print("---", time.strftime("%H:%M:%S"), "status=", sc.get("status"), "terminal=", sc.get("terminal"), "cursor=", sc.get("cursor"), flush=True)
            for ev in sc.get("events", []) or []:
                print("  [ev]", ev.get("cursor"), ev.get("status"), "|", (ev.get("message") or "")[:500], flush=True)
            for k in ("lastMessage", "answer", "summary", "result", "previewAction", "nextAction", "resumeAction",
                      "cardPresentation", "cardPresentations", "interaction", "failure", "userGuidance",
                      "blockedRequest", "preview", "mcpUpdate"):
                if k in sc and sc[k]:
                    v = json.dumps(sc[k], ensure_ascii=False)
                    print("  [%s] %s" % (k, v[:1500]), flush=True)
            with open(log_file, "a") as f:
                f.write(json.dumps({"t": time.time(), "args": args, "resp": sc}, ensure_ascii=False) + "\n")
            hb = sc.get("heartbeat") or {}
            if hb.get("arguments"):
                args = dict(hb["arguments"])
                args["kind"] = kind
                args["taskId"] = task_id
                json.dump({"taskId": task_id, "heartbeat_arguments": args}, open(state_file, "w"))
            terminal = bool(sc.get("terminal")) or sc.get("status") in ("completed", "failed", "cancelled", "canceled", "error")
            if terminal:
                print("TERMINAL", sc.get("status"), flush=True)
                break
            if sc.get("cardPresentation") or sc.get("cardPresentations") or sc.get("resumeAction") or sc.get("nextAction"):
                print("NEEDS_ACTION", flush=True)
                break
            time.sleep((hb.get("pollAfterMs") or 5000) / 1000.0)
    finally:
        m.close()


if __name__ == "__main__":
    main()

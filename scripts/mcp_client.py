#!/usr/bin/env python3
"""Minimal MCP stdio client for jianying-mcp (剪映 MCP). Usage:
   mcp_client.py list
   mcp_client.py describe <tool>
   mcp_client.py call <tool> '<json args>'
   mcp_client.py callfile <tool> <json file>
   mcp_client.py raw <json payload>

Binary discovery (no hard-coded user paths):
   NODE_BIN env  →  `node` on PATH  →  ~/.workbuddy/binaries/node/**/node (glob)
   JIANYING_MCP_BIN env  →  ~/.npm/_npx/**/node_modules/@capcut/jianying-mcp/bin/jianying-mcp.cjs
   MCP_CWD env (optional) — working directory for the MCP server process
"""
import glob, json, os, select, subprocess, sys, time


def _find_node():
    env = os.environ.get("NODE_BIN")
    if env and os.path.exists(env):
        return env
    for name in ("node", "nodejs"):
        for d in os.environ.get("PATH", "").split(os.pathsep):
            p = os.path.join(d, name)
            if os.path.exists(p) and os.access(p, os.X_OK):
                return p
    pats = [
        os.path.expanduser("~/.workbuddy/binaries/node/platforms/*/versions/*/bin/node"),
        os.path.expanduser("~/.nvm/versions/node/*/bin/node"),
        "/opt/homebrew/bin/node", "/usr/local/bin/node",
    ]
    hits = []
    for pat in pats:
        hits += glob.glob(pat)
    if hits:
        return sorted(hits)[-1]
    raise SystemExit("mcp_client: 找不到 node。设置 NODE_BIN 环境变量，或把 node 加进 PATH。")


def _find_bin():
    env = os.environ.get("JIANYING_MCP_BIN")
    if env and os.path.exists(env):
        return env
    pats = [
        os.path.expanduser("~/.npm/_npx/*/node_modules/@capcut/jianying-mcp/bin/jianying-mcp.cjs"),
        os.path.expanduser("~/.npm/_npx/*/node_modules/@capcut/jianying-mcp/dist/index.js"),
        os.path.expanduser("~/.workbuddy/skills/*/node_modules/@capcut/jianying-mcp/bin/jianying-mcp.cjs"),
    ]
    for pat in pats:
        hits = glob.glob(pat)
        if hits:
            return hits[0]
    raise SystemExit("mcp_client: 找不到 @capcut/jianying-mcp。先 `npx @capcut/jianying-mcp` 安装一次，或设置 JIANYING_MCP_BIN。")


NODE = _find_node()
BIN = _find_bin()


class MCP:
    def __init__(self, cwd=None):
        env = dict(os.environ)
        self.p = subprocess.Popen([NODE, BIN], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=env,
                                  cwd=cwd or os.environ.get("MCP_CWD") or os.getcwd())
        self.id = 0
        self.buf = b""

    def send(self, obj):
        line = json.dumps(obj, ensure_ascii=False) + "\n"
        self.p.stdin.write(line.encode())
        self.p.stdin.flush()

    def recv(self, timeout=120):
        end = time.time() + timeout
        while time.time() < end:
            while b"\n" in self.buf:
                line, self.buf = self.buf.split(b"\n", 1)
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    sys.stderr.write("nonjson: %r\n" % line[:200]); continue
                if "id" in obj:
                    return obj
                sys.stderr.write("[notif] %s\n" % json.dumps(obj, ensure_ascii=False)[:300])
            r, _, _ = select.select([self.p.stdout], [], [], 1)
            if r:
                chunk = os.read(self.p.stdout.fileno(), 65536)
                if not chunk:
                    err = self.p.stderr.read().decode(errors="replace")
                    raise SystemExit("EOF from server. stderr>>> " + err[-4000:])
                self.buf += chunk
        raise TimeoutError("timeout waiting for response")

    def request(self, method, params=None, timeout=120):
        self.id += 1
        self.send({"jsonrpc": "2.0", "id": self.id, "method": method, "params": params or {}})
        return self.recv(timeout)

    def init(self, timeout=180):
        r = self.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                        "clientInfo": {"name": "zcode-local-client", "version": "1.0.0"}}, timeout=timeout)
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return r

    def close(self):
        try:
            self.p.stdin.close()
        except Exception:
            pass
        try:
            self.p.wait(timeout=5)
        except Exception:
            self.p.kill()


def main():
    m = MCP()
    try:
        if len(sys.argv) < 2:
            print("usage: mcp_client.py list|describe|call|callfile|raw ...")
            return
        cmd = sys.argv[1]
        if cmd == "raw":
            payload = json.loads(sys.argv[2])
            r = m.request(payload["method"], payload.get("params", {}), timeout=float(payload.get("timeout", 180)))
            print(json.dumps(r, ensure_ascii=False, indent=1)); return
        if cmd == "init":
            print(json.dumps(m.init(), ensure_ascii=False, indent=1)); return
        init = m.init(timeout=180)
        if "error" in init:
            print(json.dumps(init, ensure_ascii=False)); return
        if cmd == "list":
            r = m.request("tools/list", {}, 60)
            tools = r.get("result", {}).get("tools", [])
            print("TOOLS:", len(tools))
            for t in tools:
                print("-", t["name"], "|", (t.get("title") or ""), "|", (t.get("description") or "")[:160].replace("\n", " "))
            return
        if cmd == "describe":
            name = sys.argv[2]
            r = m.request("tools/list", {}, 60)
            for t in r.get("result", {}).get("tools", []):
                if name in t["name"]:
                    print(json.dumps(t, ensure_ascii=False, indent=1))
            return
        if cmd == "call":
            name = sys.argv[2]
            args = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
            r = m.request("tools/call", {"name": name, "arguments": args}, timeout=float(os.environ.get("MCP_TIMEOUT", "300")))
            print(json.dumps(r, ensure_ascii=False, indent=1)); return
        if cmd == "callfile":
            name = sys.argv[2]
            args = json.load(open(sys.argv[3]))
            r = m.request("tools/call", {"name": name, "arguments": args}, timeout=float(os.environ.get("MCP_TIMEOUT", "300")))
            print(json.dumps(r, ensure_ascii=False, indent=1)); return
        if cmd == "callsave":
            name = sys.argv[2]
            args = json.load(open(sys.argv[3]))
            outpath = sys.argv[4]
            r = m.request("tools/call", {"name": name, "arguments": args}, timeout=float(os.environ.get("MCP_TIMEOUT", "300")))
            json.dump(r, open(outpath, "w"), ensure_ascii=False, indent=1)
            print("saved", outpath); return
        if cmd == "resources":
            r = m.request("resources/list", {}, 60)
            print(json.dumps(r, ensure_ascii=False)[:3000]); return
    finally:
        m.close()


if __name__ == "__main__":
    main()

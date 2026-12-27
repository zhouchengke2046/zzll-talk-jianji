#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""语速体检 speaking_rate — 口播视频「语速」唯一硬指标的度量器。

为什么只锁语速不锁时长：
  时长 = 字数 ÷ 语速 的结果。锁死时长会逼着人删内容或硬加速，锁语速才是内容完整体验的根。
  目标 5 字/秒（300 字/分），但要看「有效语速」= 中文字数 ÷ 字幕覆盖时间（扣掉停顿）。

三种输入：
  applied_draft.xml  剪映草稿 XML 里的 <text>/<sub> 字幕（成片/导前用）
  subtitles.srt      SRT 字幕
  transcript.json    [{"start":0.0,"end":1.4,"text":"..."}] 或 whisper segments（转写后/定稿前用）

用法：
  python3 speaking_rate.py <xml|srt|json> [--json] [--no-judge] [--title 标题]

输出（人读）：全片有效语速 / 含停顿时速 / 20s 窗口表 / 连续口播段表 / 最快段 top5 / 气口 / 每行字数
判定：
  FAIL → 语速超标或过慢，回改（删字 / 分段变速 / 补气口）
  WARN → 可接受但该看
  PASS → 通过
退出码：有 FAIL = 1。

阈值（可在 spec 的 gate.speaking_rate 里覆盖）：
  target 5.0 字/秒
  global_eff        PASS 4.4–5.6 | WARN 4.0–6.0 | FAIL 以外
  20s窗口 有效语速   PASS 3.8–6.0 | FAIL <3.2 或 >6.5
  连续口播段(≥0.8s)  PASS max ≤6.5 | WARN ≤7.0 | FAIL >7.0；中位 PASS 3.5–5.5
  气口(字幕间隔)      PASS 无 >0.5s | WARN 有 0.5–1.0s | FAIL 有 >1.0s
  每行字数（中文）    PASS ≤14 | WARN ≤16 | FAIL >16
"""
import argparse, json, os, re, statistics, sys

CJK_RE = re.compile(r"[\u4e00-\u9fff]")

DEFAULT_THRESHOLDS = {
    "target": 5.0,
    "global_pass": [4.4, 5.6], "global_warn": [4.0, 6.0],
    "window_sec": 20.0, "win_pass": [3.8, 6.0], "win_fail": [3.2, 6.5],
    "run_min_dur": 0.8, "run_gap_merge": 0.25, "run_max_pass": 6.5, "run_max_warn": 7.0,
    "run_med_pass": [3.5, 5.5],
    "gap_warn": 0.5, "gap_fail": 1.0,
    "line_pass": 14, "line_warn": 16,
}


def cjk_count(text):
    return len(CJK_RE.findall(text or ""))


# ---------------- 解析三种输入 ----------------
def parse_xml_subs(path):
    s = open(path, encoding="utf-8", errors="replace").read()
    subs = []
    # 新版剪映 XML：字幕在 <subtitle> 里（<text> 是花字/文字模板，不能当字幕用）
    blocks = re.findall(r"<subtitle\b[^>]*>(.*?)</subtitle>", s, re.S)
    if not blocks:
        blocks = re.findall(r"<text\b[^>]*>(.*?)</text>", s, re.S)
    for b in blocks:
        t = re.search(r"<time ([^>]*)>", b)
        if not t:
            continue
        a = dict(re.findall(r'(\w+)="([^"]*)"', t.group(1)))
        txt = "".join(re.findall(r'<sub [^>]*text="([^"]*)"', b))
        st = float(a.get("start", 0)) / 1000.0
        du = float(a.get("duration", 0)) / 1000.0
        subs.append((st, st + du, txt))
    subs.sort()
    return subs


def parse_srt(path_or_text):
    if os.path.exists(path_or_text):
        text = open(path_or_text, encoding="utf-8", errors="replace").read()
    else:
        text = path_or_text
    blocks = re.split(r"\n\s*\n", text.replace("\r\n", "\n"))
    subs = []
    for b in blocks:
        m = re.search(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", b)
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        st = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000.0
        en = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000.0
        lines = [ln.strip() for ln in b[m.end():].strip().splitlines() if ln.strip()]
        subs.append((st, en, " ".join(lines)))
    subs.sort()
    return subs


def parse_transcript_json(path):
    d = json.load(open(path, encoding="utf-8"))
    if isinstance(d, dict):
        d = d.get("segments") or d.get("subs") or d.get("result") or []
    subs = []
    for x in d:
        if isinstance(x, dict) and "start" in x and "end" in x:
            subs.append((float(x["start"]), float(x["end"]), x.get("text", "")))
    subs.sort()
    return subs


def load_subs(path):
    if path.lower().endswith(".xml"):
        return parse_xml_subs(path)
    if path.lower().endswith(".srt"):
        return parse_srt(path)
    return parse_transcript_json(path)


# ---------------- 度量 ----------------
def _rate(chars, secs):
    return (chars / secs) if secs > 0 else 0.0


def merge_runs(subs, gap_merge=0.25):
    """把字幕按「间隔 < gap_merge 就并起来」合成连续口播段。字幕切得碎，段才是真实口播单元。"""
    if not subs:
        return []
    runs = []
    cur = [subs[0][0], subs[0][1], cjk_count(subs[0][2]), subs[0][2]]
    for st, en, txt in subs[1:]:
        if st - cur[1] < gap_merge:
            cur[1] = max(cur[1], en)
            cur[2] += cjk_count(txt)
            if len(cur[3]) < 40:
                cur[3] += txt
        else:
            runs.append(cur)
            cur = [st, en, cjk_count(txt), txt]
    runs.append(cur)
    return runs


def metrics(subs, th=None):
    """返回 metrics dict + verdicts [(level, name, detail)]。"""
    th = dict(DEFAULT_THRESHOLDS, **(th or {}))
    subs = [(float(a), float(b), c or "") for a, b, c in subs if b > a]
    if not subs:
        return {"error": "no subtitles"}, [("FAIL", "语速", "没有字幕数据")]

    total = max(e for _, e, _ in subs)
    speech = sum(e - s for s, e, _ in subs)
    chars = sum(cjk_count(t) for _, _, t in subs)
    eff = _rate(chars, speech)
    overall = _rate(chars, total)

    verdicts = []
    # 1) 全片有效语速
    lo, hi = th["global_pass"]; wlo, whi = th["global_warn"]
    if lo <= eff <= hi:
        verdicts.append(("PASS", "全片有效语速", f"{eff:.2f} 字/秒 (目标 {th['target']}±, 区间 {lo}–{hi}); 含停顿时速 {overall:.2f}"))
    elif wlo <= eff <= whi:
        verdicts.append(("WARN", "全片有效语速", f"{eff:.2f} 字/秒 偏离目标 {th['target']} (PASS 区间 {lo}–{hi}); 含停顿 {overall:.2f}"))
    else:
        verdicts.append(("FAIL", "全片有效语速", f"{eff:.2f} 字/秒 超出 {wlo}–{whi}（目标 {th['target']}）→ {'偏快，删字或分段变速' if eff > whi else '偏慢，删气口或提速'}"))

    # 2) 20s 窗口
    ws = th["window_sec"]
    windows = []
    t0 = 0.0
    while t0 < total - 0.01:
        seg = [x for x in subs if t0 <= x[0] < t0 + ws]
        c = sum(cjk_count(x[2]) for x in seg)
        d = sum(x[1] - x[0] for x in seg)
        # 末尾不足 80% 的残窗（如 204s 成片的 200–204s 窗口）不参与 20s 窗口统计，避免假超速
        span = min(t0 + ws, total) - t0
        if d > 0.5 and span >= ws * 0.8:
            windows.append({"t0": round(t0, 1), "rate": round(_rate(c, d), 2), "chars": c, "speech": round(d, 1)})
        t0 += ws
    wr = [w["rate"] for w in windows]
    if wr:
        wlo2, whi2 = th["win_pass"]; fl, fh = th["win_fail"]
        fastest = max(windows, key=lambda w: w["rate"]); slowest = min(windows, key=lambda w: w["rate"])
        bad_fast = [w for w in windows if w["rate"] > fh]
        bad_slow = [w for w in windows if w["rate"] < fl]
        out_of_pass = [w for w in windows if not (wlo2 <= w["rate"] <= whi2)]
        if bad_fast or bad_slow:
            verdicts.append(("FAIL", "20s窗口气泡", f"超速窗口 {[(w['t0'], w['rate']) for w in bad_fast]} 过慢 {[(w['t0'], w['rate']) for w in bad_slow]}"))
        elif out_of_pass:
            verdicts.append(("WARN", "20s窗口", f"最快 {fastest['t0']}s {fastest['rate']} / 最慢 {slowest['t0']}s {slowest['rate']}；不在 {wlo2}–{whi2} 的窗口 {[(w['t0'], w['rate']) for w in out_of_pass]}"))
        else:
            verdicts.append(("PASS", "20s窗口", f"最快 {fastest['t0']}s {fastest['rate']} / 最慢 {slowest['t0']}s {slowest['rate']} (区间 {wlo2}–{whi2})"))

    # 3) 连续口播段
    runs = merge_runs(subs, th["run_gap_merge"])
    run_rows = []
    for s, e, c, txt in runs:
        d = e - s
        if d >= th["run_min_dur"]:
            run_rows.append({"t0": round(s, 1), "dur": round(d, 1), "chars": c, "rate": round(_rate(c, d), 2), "text": txt[:24]})
    if run_rows:
        rm = max(r["rate"] for r in run_rows)
        rmed = statistics.median([r["rate"] for r in run_rows])
        fast = sorted(run_rows, key=lambda r: -r["rate"])[:5]
        if rm > th["run_max_warn"]:
            verdicts.append(("FAIL", "连续口播段", f"最快 {rm} 字/秒 (t={fast[0]['t0']} 「{fast[0]['text']}」) > {th['run_max_warn']}；中位 {rmed:.2f}"))
        elif rm > th["run_max_pass"]:
            verdicts.append(("WARN", "连续口播段", f"最快 {rm} 字/秒 (t={fast[0]['t0']} 「{fast[0]['text']}」) 在 {th['run_max_pass']}–{th['run_max_warn']}；中位 {rmed:.2f}"))
        elif not (th["run_med_pass"][0] <= rmed <= th["run_med_pass"][1]):
            verdicts.append(("WARN", "连续口播段", f"中位 {rmed:.2f} 不在 {th['run_med_pass']}；最快 {rm}"))
        else:
            verdicts.append(("PASS", "连续口播段", f"n={len(run_rows)} 中位 {rmed:.2f} 最快 {rm} (≤{th['run_max_pass']})"))

    # 4) 气口
    gaps = []
    for i in range(1, len(subs)):
        g = subs[i][0] - subs[i - 1][1]
        if g > 0:
            gaps.append(round(g, 2))
    big_warn = [g for g in gaps if g > th["gap_warn"]]
    big_fail = [g for g in gaps if g > th["gap_fail"]]
    if big_fail:
        verdicts.append(("FAIL", "气口", f"{len(big_fail)} 处 >{th['gap_fail']}s: {sorted(big_fail, reverse=True)[:5]} → 疑似漏剪"))
    elif big_warn:
        verdicts.append(("WARN", "气口", f"{len(big_warn)} 处 >{th['gap_warn']}s: {sorted(big_warn, reverse=True)[:5]}"))
    else:
        verdicts.append(("PASS", "气口", f"最长 {max(gaps) if gaps else 0}s (≤{th['gap_warn']})"))

    # 5) 每行字数
    lens = [cjk_count(t) for _, _, t in subs]
    mx = max(lens) if lens else 0
    over = [n for n in lens if n > th["line_warn"]]
    if over:
        verdicts.append(("FAIL", "每行字数", f"{len(over)} 行 >{th['line_warn']} 字，最长 {mx}"))
    elif any(n > th["line_pass"] for n in lens):
        verdicts.append(("WARN", "每行字数", f"最长 {mx} 字 (> {th['line_pass']})"))
    else:
        verdicts.append(("PASS", "每行字数", f"最长 {mx} 字 (≤{th['line_pass']})"))

    m = {
        "n_subs": len(subs), "total_sec": round(total, 2), "speech_sec": round(speech, 2),
        "cjk_chars": chars, "effective_rate": round(eff, 2), "overall_rate": round(overall, 2),
        "cover_ratio": round(speech / total, 3) if total else 0,
        "windows": windows,
        "runs": run_rows,
        "gaps_over": big_warn,
        "line_max": mx,
        "verdicts": [{"level": l, "name": n, "detail": d} for l, n, d in verdicts],
    }
    return m, verdicts


def report(path, th=None, title=None):
    subs = load_subs(path)
    m, verdicts = metrics(subs, th)
    if "error" in m:
        print("ERROR:", m["error"]); return 1
    print(f"== 语速体检: {title or os.path.basename(path)} ==")
    print(f"   字幕 {m['n_subs']} 条 | 中文 {m['cjk_chars']} 字 | 成片 {m['total_sec']}s | 说话 {m['speech_sec']}s (覆盖 {m['cover_ratio']*100:.0f}%)")
    print(f"   有效语速 {m['effective_rate']} 字/秒 | 含停顿时速 {m['overall_rate']} 字/秒 | 目标 {DEFAULT_THRESHOLDS['target']}")
    print("   20s 窗口:")
    for w in m["windows"]:
        print(f"     {w['t0']:5.0f}-{w['t0']+DEFAULT_THRESHOLDS['window_sec']:3.0f}s  {w['rate']:5.2f} 字/秒  ({w['chars']} 字 / {w['speech']}s)")
    print("   连续口播段 (gap<{:.2f}s 合并, ≥{}s):".format(DEFAULT_THRESHOLDS["run_gap_merge"], DEFAULT_THRESHOLDS["run_min_dur"]))
    for r in sorted(m["runs"], key=lambda r: -r["rate"])[:8]:
        print(f"     t={r['t0']:6.1f} {r['dur']:5.1f}s {r['chars']:3d}字 {r['rate']:5.2f} 字/秒 「{r['text']}」")
    print("   判定:")
    for v in m["verdicts"]:
        print(f"     [{v['level']:4}] {v['name']}: {v['detail']}")
    fails = [v for v in m["verdicts"] if v["level"] == "FAIL"]
    print(f"   RESULT: {'FAIL' if fails else 'PASS'}")
    return 1 if fails else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="applied_draft.xml | subtitles.srt | transcript.json")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--title", default=None)
    ap.add_argument("--thresholds", default=None, help="JSON 文件或 JSON 串，覆盖 DEFAULT_THRESHOLDS")
    a = ap.parse_args()
    th = None
    if a.thresholds:
        th = json.loads(a.thresholds) if a.thresholds.strip().startswith("{") else json.load(open(a.thresholds))
    if a.json:
        subs = load_subs(a.input)
        m, verdicts = metrics(subs, th)
        fails = [v for v in verdicts if v[0] == "FAIL"]
        print(json.dumps(m, ensure_ascii=False, indent=1))
        sys.exit(1 if fails else 0)
    sys.exit(report(a.input, th, a.title))


if __name__ == "__main__":
    main()

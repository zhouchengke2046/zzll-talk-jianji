#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""frozen_timeline.py — 从 applied_draft.xml 生成「冻结时间轴」表（剪辑表/素材表的唯一时间依据）。

用法：
  python3 frozen_timeline.py <applied_draft.xml> [--out frozen_timeline.json] [--md frozen_timeline.md]
输出 JSON：[{idx,start,end,dur,chars,rate,text,gap_after,flag}]
  flag: "" | "fast"（>6.5 字/秒）| "slow"（<3.0）| "gap"（后面气口 >0.5s）
--md 同时输出人读的 Markdown 表（剪映 agent / 人 按表排素材用）。
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import speaking_rate as SR  # noqa: E402


def freeze(xml_path, fast=6.5, slow=3.0, gap_warn=0.5):
    """逐句冻结。flag 的语义：
      fast —— 该句所属的「连续口播段」(gap<0.25s 合并, ≥0.8s) 有效语速 >fast；
              单句字幕语速不单独判快（字幕切得碎，单句 rate 没意义）
      slow —— 单句 ≥4 字 且该句语速 <slow（疑似拖腔/卡顿）
      gap  —— 后面气口 >gap_warn 秒
    """
    subs = SR.parse_xml_subs(xml_path)
    runs = SR.merge_runs(subs, 0.25)
    run_rate = lambda s, e: (sum(SR.cjk_count(t) for a, b, t in subs if a >= s - 1e-6 and b <= e + 1e-6) / (e - s)) if e > s else 0
    rows = []
    for i, (st, en, txt) in enumerate(subs, 1):
        d = en - st
        c = SR.cjk_count(txt)
        rate = round(c / d, 2) if d > 0 else 0
        gap_after = round(subs[i][0] - en, 2) if i < len(subs) else 0.0
        flag = ""
        host = next((r for r in runs if r[0] - 1e-6 <= st and en <= r[1] + 1e-6), None)
        if host and (host[1] - host[0]) >= 0.8 and run_rate(host[0], host[1]) > fast:
            flag = "fast"
        elif c >= 4 and rate < slow:
            flag = "slow"
        elif gap_after > gap_warn:
            flag = "gap"
        rows.append({"idx": i, "start": round(st, 2), "end": round(en, 2), "dur": round(d, 2),
                     "chars": c, "rate": rate, "text": txt, "gap_after": gap_after, "flag": flag})
    return rows


def to_md(rows, xml_path):
    lines = ["# 冻结时间轴（%s）" % os.path.basename(xml_path), "",
             "| # | start | end | dur | 字 | 字/秒 | 字幕 | 后气口 | flag |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['idx']} | {r['start']:.2f} | {r['end']:.2f} | {r['dur']:.2f} | {r['chars']} | {r['rate']:.2f} | {r['text']} | {r['gap_after'] if r['gap_after'] else ''} | {r['flag']} |")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xml")
    ap.add_argument("--out", default=None)
    ap.add_argument("--md", default=None)
    a = ap.parse_args()
    rows = freeze(a.xml)
    if a.out:
        json.dump(rows, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("wrote", a.out, len(rows), "rows")
    if a.md:
        open(a.md, "w", encoding="utf-8").write(to_md(rows, a.xml))
        print("wrote", a.md)
    if not a.out and not a.md:
        print(to_md(rows, a.xml))
    fast = [r for r in rows if r["flag"] == "fast"]
    gap = [r for r in rows if r["flag"] == "gap"]
    print(f"rows={len(rows)} fast(>6.5)={len(fast)} gap(>0.5s)={len(gap)}")
    if fast:
        print("  fast:", [(r["idx"], r["start"], r["rate"], r["text"][:14]) for r in fast[:8]])
    if gap:
        print("  gap :", [(r["idx"], r["end"], r["gap_after"]) for r in gap[:8]])
    return 0


if __name__ == "__main__":
    sys.exit(main())

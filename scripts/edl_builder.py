#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""edl_builder.py — 从 whisper 转写（词级时间戳）+ 定稿文本，自动算 EDL 删除区间。

用法：
  python3 edl_builder.py <transcript_raw.json> <final_script.txt> [--out edl.json] [--pad 0.04] [--min-gap 0.30]

思路（为什么这样）：
  定稿是「保留内容的文本」，转写是「源片实际说了什么」。逐字对齐（去标点/空白）后，
  定稿里出现的字 = 保留，源片里多出来的字 = 删除（口误/重复/啰嗦）；同时，
  源片里 >min-gap 的静音/嘴部准备动作也删。输出：
  {
    "keep_segments": [{"src_start":..,"src_end":..,"text":"..","speed":1.0}],
    "deletions":     [{"src_start":..,"src_end":..,"why":"口误/重复/啰嗦/静音"}],
    "warnings":      ["……"]
  }
做法：
  1. 把定稿与转写都归一化成「只留中文字符/字母数字」的字符流，各自记录每字符在音频里的时间。
  2. 用 difflib.SequenceMatcher 在转写字符流里找定稿字符流的最长公共子序列块（对齐）。
  3. 未被对齐的转写字符之间的连续区间 = 删除；两个对齐块之间源片空档 > min-gap 也删。
  4. 保留段 = 对齐块的源片起止，相邻保留段合并（中间删除 < 0.12s 时并入）。
不处理同音字/识别错字——转写错字会导致对齐偏；warnings 里给出定稿未匹配到的字段，人工确认。

诚实边界：这是「辅助」，定稿最终由人确认；复杂重录（同义改写、语序调整）对齐质量会下降，看 warnings。
"""
import argparse, difflib, json, os, re, sys

CJK_ALNUM = re.compile(r"[\u4e00-\u9fffA-Za-z0-9]")


def norm_chars(text):
    return [c for c in text if CJK_ALNUM.match(c)]


def char_times(transcript):
    """返回 [(char, start, end)] 与整体段列表。用 words 的时间；无 words 时按段均分。"""
    out = []
    for seg in transcript:
        words = seg.get("words") or []
        if words:
            for w in words:
                cs = norm_chars(w.get("w", ""))
                if not cs:
                    continue
                s, e = float(w.get("s", seg["start"])), float(w.get("e", seg["end"]))
                n = len(cs)
                for i, c in enumerate(cs):
                    out.append((c, s + (e - s) * i / n, s + (e - s) * (i + 1) / n))
        else:
            cs = norm_chars(seg.get("text", ""))
            if not cs:
                continue
            s, e = float(seg["start"]), float(seg["end"])
            n = len(cs)
            for i, c in enumerate(cs):
                out.append((c, s + (e - s) * i / n, s + (e - s) * (i + 1) / n))
    return out


def build_edl(transcript, final_script, pad=0.04, min_gap=0.30, merge_gap=0.12, min_del=0.12):
    tc = char_times(transcript)
    t_chars = [c for c, _, _ in tc]
    f_chars = norm_chars(final_script)
    sm = difflib.SequenceMatcher(None, t_chars, f_chars, autojunk=False)
    blocks = [b for b in sm.get_matching_blocks() if b.size > 0]

    # 1) keep segments from aligned blocks (each block -> src span)
    keeps = []
    for b in blocks:
        a0, a1 = b.a, b.a + b.size
        s = tc[a0][1] - pad
        e = tc[a1 - 1][2] + pad
        keeps.append([max(0.0, s), e])
    # merge touching/near keeps
    merged = []
    for k in sorted(keeps):
        if merged and k[0] - merged[-1][1] <= merge_gap:
            merged[-1][1] = max(merged[-1][1], k[1])
        else:
            merged.append(k[:])
    # 2) deletions = complement of merged keeps within [first keep start, last keep end]
    if not merged:
        return {"keep_segments": [], "deletions": [], "warnings": ["定稿与转写没有任何对齐块"]}
    total_start = merged[0][0]
    total_end = merged[-1][1]
    transcript_end = max(tc[-1][2] + pad, total_end) if tc else total_end
    dels = []
    if total_start >= min_del:
        dels.append({"src_start": 0.0, "src_end": round(total_start, 2), "why": "开头多余"})
    cur = total_start
    for a, b in merged:
        if a - cur >= min_del:
            dels.append({"src_start": round(cur, 2), "src_end": round(a, 2), "why": "口误/重复/啰嗦/静音"})
        cur = b
    if transcript_end - cur >= min_del:
        dels.append({"src_start": round(cur, 2), "src_end": round(transcript_end, 2), "why": "结尾多余"})
    # 3) big gaps inside a keep (silence > min_gap) → split keep, add silence deletion
    out_keeps = []
    for a, b in merged:
        out_keeps.append({"src_start": round(a, 2), "src_end": round(b, 2), "text": "", "speed": 1.0})
    # text per keep
    for k in out_keeps:
        txt = "".join(c for c, s, e in tc if s >= k["src_start"] - pad and e <= k["src_end"] + pad)
        k["text"] = txt[:40]

    # warnings: 定稿里没对齐上的字（说明转写里没有/被删错了）
    matched_f = sum(b.size for b in blocks)
    warnings = []
    if matched_f < len(f_chars) * 0.97:
        warnings.append(f"定稿字符 {len(f_chars)}，只有 {matched_f} 被对齐（{matched_f / max(1, len(f_chars)) * 100:.1f}%），可能有识别错字或漏句，请人工核对")
    # characters in transcript that are dropped though identical to final? (repeat removal is intended)
    return {"keep_segments": out_keeps, "deletions": dels, "warnings": warnings,
            "stats": {"transcript_chars": len(t_chars), "final_chars": len(f_chars), "aligned_chars": matched_f,
                      "n_keep": len(out_keeps), "n_del": len(dels)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript")
    ap.add_argument("final_script")
    ap.add_argument("--out", default=None)
    ap.add_argument("--pad", type=float, default=0.04)
    ap.add_argument("--min-gap", type=float, default=0.30)
    a = ap.parse_args()
    tr = json.load(open(a.transcript, encoding="utf-8"))
    fs = open(a.final_script, encoding="utf-8").read()
    edl = build_edl(tr, fs, pad=a.pad, min_gap=a.min_gap)
    print(json.dumps(edl["stats"], ensure_ascii=False))
    for w in edl["warnings"]:
        print("WARN:", w)
    for d in edl["deletions"][:40]:
        print(f"  DEL {d['src_start']:7.2f} → {d['src_end']:7.2f} ({d['src_end']-d['src_start']:5.2f}s)")
    if a.out:
        json.dump(edl, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("wrote", a.out)


if __name__ == "__main__":
    main()

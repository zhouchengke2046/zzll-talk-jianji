#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audio_master.py — 成片音频响度后期（视频流不重编码，-c:v copy）。

Usage:
  python3 audio_master.py <in.mp4> <out.mp4> [--target -16] [--tp -1.0] [--tp-floor -4.5]

Approach: ffmpeg loudnorm 两遍（测量 → 动态归一化），再逐档收紧 TP 目标直到 AAC 编码后
真峰值 ≤ --tp 且无 0dB 削波样本。视频流一律 copy，只重编码 AAC 192k/44.1k/stereo。

Why loudnorm instead of plain gain+limiter:
  - 纯 gain +6.5dB 时音频 -18.4 LUFS 仍偏小（limiter 压掉峰值后 LUFS 上不去）
  - loudnorm 动态模式可达 -17.1~-17.4 LUFS、TP -2.7 dBFS、零削波，且主轨分段落差仍 ≥6dB（气口不会被抬平）
  - 注意 AAC 编码会让真峰值回升 0.5~1.5dB，所以 TP 目标要比 -1 再低 1.5~2dB
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ffmpeg_util import FFMPEG as FF, FFPROBE as FP


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def ebur(path):
    r = run([FF, "-hide_banner", "-nostats", "-i", path, "-vn", "-filter_complex", "ebur128=peak=true", "-f", "null", "-"])
    t = r.stderr
    k = t.rfind("Integrated loudness:")
    seg = t[k:] if k >= 0 else t
    i = re.search(r"I\s*:\s+(-?[0-9.]+)\s+LUFS", seg)
    tp = re.search(r"Peak\s*:\s+(-?[0-9.]+)\s+dBFS", seg)
    lra = re.search(r"LRA\s*:\s+(-?[0-9.]+)\s+LU", seg)
    return (float(i.group(1)) if i else None, float(tp.group(1)) if tp else None, float(lra.group(1)) if lra else None)


def vol(path):
    r = run([FF, "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"])
    t = r.stderr
    m = re.search(r"mean_volume\s*:\s+(-?[0-9.]+) dB", t)
    mx = re.search(r"max_volume\s*:\s+(-?[0-9.]+) dB", t)
    h = re.search(r"histogram_0db\s*:\s+(\d+)", t)
    return (float(m.group(1)) if m else None, float(mx.group(1)) if mx else None, int(h.group(1)) if h else 0)


def loudnorm_measure(path, target, tp, lra):
    r = run([FF, "-hide_banner", "-nostats", "-i", path, "-vn", "-af",
             f"loudnorm=I={target}:TP={tp}:LRA={lra}:print_format=json", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def build(inp, out, target, tp, lra, M):
    af = (f"loudnorm=I={target}:TP={tp}:LRA={lra}:"
          f"measured_I={M['input_i']}:measured_TP={M['input_tp']}:measured_LRA={M['input_lra']}:"
          f"measured_thresh={M['input_thresh']}:offset={M['target_offset']}:linear=false")
    cmd = [FF, "-hide_banner", "-nostats", "-y", "-i", inp,
           "-map", "0:v:0", "-map", "0:a:0", "-c:v", "copy",
           "-af", af, "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
           "-movflags", "+faststart", out]
    return run(cmd)


def probe(path):
    r = run([FP, "-v", "error", "-show_entries",
             "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels,bit_rate",
             "-of", "json", path])
    return json.loads(r.stdout or "{}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp"); ap.add_argument("out")
    ap.add_argument("--target", type=float, default=-16.0)
    ap.add_argument("--tp", type=float, default=-1.0)
    ap.add_argument("--lra", type=float, default=11.0)
    ap.add_argument("--tp-floor", type=float, default=-4.5)
    a = ap.parse_args()

    if not os.path.exists(a.inp):
        print("input missing:", a.inp); sys.exit(2)
    i0, tp0, lra0 = ebur(a.inp)
    mv0, mx0, clip0 = vol(a.inp)
    print(f"[in ] {os.path.basename(a.inp)}  I={i0:.2f} LUFS  TP={tp0} dBFS  LRA={lra0}  mean={mv0} max={mx0} 0dB_samples={clip0}")

    # measure once at a conservative TP to get measured_* fields (they don't depend much on TP)
    M = None
    for t in [a.tp, a.tp - 1.5, a.tp - 2.5]:
        M = loudnorm_measure(a.inp, a.target, t, a.lra)
        if M:
            break
    if not M:
        print("loudnorm measurement failed"); sys.exit(2)
    print(f"[meas] input_i={M['input_i']} input_tp={M['input_tp']} input_lra={M['input_lra']} thresh={M['input_thresh']} offset={M['target_offset']}")

    tmp = tempfile.mkdtemp(prefix="am_")
    tp_cur = a.tp - 2.0  # 首档：留下 AAC 回升余量
    best = None
    for step in range(4):
        cand = os.path.join(tmp, f"cand_{step}.mp4")
        r = build(a.inp, cand, a.target, tp_cur, a.lra, M)
        if r.returncode != 0:
            print("ffmpeg failed:", r.stderr[-300:]); break
        i1, tp1, lra1 = ebur(cand)
        mv1, mx1, clip1 = vol(cand)
        ok = tp1 is not None and tp1 <= a.tp + 0.05 and clip1 == 0
        print(f"[try] TP_target={tp_cur:.1f} -> I={i1:.2f} LUFS TP={tp1} dBFS LRA={lra1} mean={mv1} max={mx1} 0dB={clip1} {'OK' if ok else ''}")
        if best is None or (ok and not best["ok"]) or (ok == best["ok"] and abs(i1 - a.target) < abs(best["i"] - a.target)):
            best = {"path": cand, "ok": ok, "i": i1, "tp": tp1, "lra": lra1, "mv": mv1, "mx": mx1, "clip": clip1, "tp_t": tp_cur}
        if ok:
            break
        tp_cur -= 0.5
        if tp_cur < a.tp_floor:
            break

    if best is None:
        print("no candidate produced"); sys.exit(1)
    outdir = os.path.dirname(os.path.abspath(a.out)) or "."
    if os.path.abspath(a.out).startswith(tmp):
        os.replace(best["path"], a.out)
    else:
        shutil.copyfile(best["path"], a.out)
    pr = probe(a.out)
    v = next((s for s in pr.get("streams", []) if s.get("codec_type") == "video"), {})
    au = next((s for s in pr.get("streams", []) if s.get("codec_type") == "audio"), {})
    print(f"[out] {a.out}")
    print(f"      duration={pr.get('format',{}).get('duration')} size={int(pr.get('format',{}).get('size',0))/1e6:.1f}MB "
          f"video={v.get('codec_name')} {v.get('width')}x{v.get('height')}@{v.get('r_frame_rate')} "
          f"audio={au.get('codec_name')} {au.get('sample_rate')}Hz {au.get('channels')}ch {au.get('bit_rate')}")
    print(f"      I={best['i']:.2f} LUFS  TP={best['tp']} dBFS  LRA={best['lra']}  mean={best['mv']} max={best['mx']} 0dB_samples={best['clip']}  (loudnorm TP target {best['tp_t']})")
    ok = abs(best["i"] - a.target) <= 1.5 and best["tp"] is not None and best["tp"] <= a.tp + 0.05 and best["clip"] == 0
    print("RESULT:", "PASS" if ok else "CHECK")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

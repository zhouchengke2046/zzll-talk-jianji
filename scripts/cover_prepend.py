#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cover_prepend.py — 在成片开头拼接 0.1s 封面，不重编码正片。

Usage:
  python3 cover_prepend.py --base <base_no_cover.mp4> --cover <cover_1080x1920.png> --out <out.mp4> [--secs 0.1] [--crf 16]

Why: 原先做法是 `overlay=enable='lt(t,0.1)'` 整片重编码（507MB→179MB，画质和体积都吃亏）。
本脚本只编码 6 帧封面片段（0.1s@60fps），正片视频流 -c copy 原样保留，音频流 -c copy 与原片 bit 级一致，
用 -itsoffset 把原音频延后 0.1s 保证口型与字幕对齐（已用互相关核实 lag=0）。
"""
import argparse, json, os, subprocess, sys, tempfile

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ffmpeg_util import FFMPEG as FF, FFPROBE as FP


def run(cmd, check=True):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.stderr.write(r.stderr[-800:])
        raise SystemExit(f"command failed: {' '.join(cmd[:5])}...")
    return r


def probe(path):
    r = run([FP, "-v", "error", "-show_entries",
             "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,time_base,nb_frames",
             "-of", "json", path])
    return json.loads(r.stdout or "{}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--cover", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--secs", type=float, default=0.1)
    ap.add_argument("--crf", type=int, default=16)
    a = ap.parse_args()

    base = probe(a.base)
    v = next(s for s in base["streams"] if s["codec_type"] == "video")
    w, h, fps = v["width"], v["height"], v["r_frame_rate"]
    # match source video track timescale so concat -c copy stays clean
    tb = v.get("time_base", "1/19200").split("/")[-1]

    tmp = tempfile.mkdtemp(prefix="cov_")
    cover_v = os.path.join(tmp, "cover_v.mp4")
    base_v = os.path.join(tmp, "base_v.mp4")
    cat_v = os.path.join(tmp, "cat_v.mp4")

    # 1. encode only the cover clip (video only), same codec/profile/level/timescale as base
    run([FF, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-framerate", fps.split("/")[0], "-t", str(a.secs),
         "-i", a.cover, "-an",
         "-vf", f"scale={w}:{h}:flags=lanczos,format=yuv420p",
         "-c:v", "libx264", "-profile:v", "high", "-level", "4.2", "-preset", "medium", "-crf", str(a.crf),
         "-r", fps, "-video_track_timescale", tb, "-pix_fmt", "yuv420p", cover_v])
    # 2. strip audio from base (stream copy video only)
    run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", a.base, "-an", "-c:v", "copy", base_v])
    # 3. concat video streams
    lst = os.path.join(tmp, "list.txt")
    open(lst, "w").write(f"file '{cover_v}'\nfile '{base_v}'\n")
    run([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", cat_v])
    # 4. mux original audio with 0.1s offset (bit-exact audio copy) + faststart
    run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", cat_v, "-itsoffset", str(a.secs), "-i", a.base,
         "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-movflags", "+faststart", a.out])
    pr = probe(a.out)
    dur = float(pr["format"]["duration"])
    print(f"[out] {a.out}")
    print(f"      duration={dur:.3f}s size={int(pr['format']['size'])/1e6:.1f}MB")
    for s in pr["streams"]:
        print("     ", s["codec_type"], s.get("codec_name"), s.get("width", ""), s.get("height", ""), s.get("r_frame_rate", ""),
              "frames=" + str(s.get("nb_frames", "?")))
    # verify audio md5 identical to base
    m1 = run([FF, "-hide_banner", "-loglevel", "error", "-i", a.base, "-map", "0:a", "-c", "copy", "-f", "md5", "-"]).stdout.strip()
    m2 = run([FF, "-hide_banner", "-loglevel", "error", "-i", a.out, "-map", "0:a", "-c", "copy", "-f", "md5", "-"]).stdout.strip()
    print("      audio md5 base:", m1, "| out:", m2, "| IDENTICAL" if m1 == m2 else "| DIFF")
    sys.exit(0 if m1 == m2 else 1)


if __name__ == "__main__":
    main()

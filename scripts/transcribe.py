#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""transcribe.py — 本地 faster-whisper 转写（带词级时间戳），输出 transcript_raw.json。

用法：
  python3 transcribe.py <video> [--out transcript_raw.json] [--model small] [--lang zh]

依赖：faster-whisper（WorkBuddy 的 python 环境已装）；模型需预缓存，设置 HF_HUB_OFFLINE=1 避免联网卡住。
输出：[{start,end,text,words:[{w,s,e}]}]，可直接喂给 speaking_rate.py。
"""
import argparse, json, os, sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", default=None)
    ap.add_argument("--model", default="small")
    ap.add_argument("--lang", default="zh")
    ap.add_argument("--prompt", default="以下是普通话口播视频的转写，使用简体中文和正确标点。")
    a = ap.parse_args()
    try:
        from faster_whisper import WhisperModel
    except Exception as e:  # noqa
        sys.stderr.write("需要 faster-whisper：用 WorkBuddy 的 python 环境，或 pip install faster-whisper\n")
        raise
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    model = WhisperModel(a.model, device="cpu", compute_type="int8", local_files_only=True, cpu_threads=10)
    segments, info = model.transcribe(a.video, language=a.lang, vad_filter=True, word_timestamps=True,
                                      initial_prompt=a.prompt)
    out = []
    for s in segments:
        out.append({"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text,
                    "words": [{"w": w.word, "s": round(w.start, 2), "e": round(w.end, 2)} for w in (s.words or [])]})
        print(f"[{s.start:6.1f} -> {s.end:6.1f}] {s.text}", flush=True)
    out_path = a.out or os.path.join(os.path.dirname(os.path.abspath(a.video)), "transcript_raw.json")
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("DONE", len(out), "->", out_path)


if __name__ == "__main__":
    main()

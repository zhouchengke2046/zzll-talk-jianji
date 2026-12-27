#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""定位 ffmpeg / ffprobe（不硬编码绝对路径，按环境变量 → PATH → WorkBuddy 自带二进制 顺序找）。"""
import os, shutil, sys

_CANDIDATES = {
    "ffmpeg": [
        os.environ.get("FFMPEG"),
        shutil.which("ffmpeg"),
        os.path.expanduser("~/.workbuddy/binaries/ffmpeg-bin/node_modules/ffmpeg-static/ffmpeg"),
        "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg",
    ],
    "ffprobe": [
        os.environ.get("FFPROBE"),
        shutil.which("ffprobe"),
        os.path.expanduser("~/.workbuddy/binaries/ffmpeg-bin/node_modules/@ffprobe-installer/darwin-x64/ffprobe"),
        "/opt/homebrew/bin/ffprobe", "/usr/local/bin/ffprobe",
    ],
}


def find(tool):
    for c in _CANDIDATES[tool]:
        if c and os.path.exists(c) and os.access(c, os.X_OK):
            return c
    sys.stderr.write(
        f"[ffmpeg_util] 找不到 {tool}：请设置环境变量 {tool.upper()}，或把 {tool} 加进 PATH，"
        f"或安装 WorkBuddy 自带 ffmpeg 二进制。\n")
    raise SystemExit(3)


FFMPEG = find("ffmpeg")
FFPROBE = find("ffprobe")

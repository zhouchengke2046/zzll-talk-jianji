#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""导前自动验收门禁 (pre-export gate) — 口播成片导出前 / 导出后都能跑。

用法：
  python3 pre_export_gate.py <video.mp4> [--xml <applied_draft.xml>] [--spec gate_spec.json] [--json]

不锁时长！时长只是「字数 ÷ 语速」的结果；硬门槛看 语速 / 字幕 / 素材映射 / 画面变化间隔 / 响度。
检查家族（任一 FAIL → 退出码 1 → 禁止导出/发布）：
  A. 语速（调用 speaking_rate.py：全片有效语速、20s窗口、连续口播段、气口、每行字数）
  B. 字幕文本（禁用词 / 必留词 / 条数）
  C. 素材-字幕映射（贴纸/音效/特效/B-roll 的 start 必须落在某句字幕里）
  D. 素材数量与画面变化间隔（最长无任何素材变化 ≤ max_change_gap_sec，默认 12s，FAIL）
  E. 音频（LUFS / 真峰值 / 0dB 削波样本 / 主轨分段 RMS spread 防逐段归一化 / 包络跳变）

spec（gate_spec.json）可覆盖 DEFAULT_SPEC 的任意键；也支持把 speaking_rate 阈值放 gate.speaking_rate。
"""
import argparse, json, os, re, subprocess, sys, tempfile, wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ffmpeg_util import FFMPEG, FFPROBE  # noqa: E402
import speaking_rate as SR  # noqa: E402

DEFAULT_SPEC = {
    # A 语速
    "speaking_rate": {},                     # 覆盖 speaking_rate.DEFAULT_THRESHOLDS
    # B 字幕
    "banned_words": ["白宫", "失业", "赚钱", "与神对话", "震惊硅谷"],
    "required_words": ["震惊瘫坐"],
    "min_subtitles": 60,
    # C 素材映射容差
    "subtitle_pad_sec": 0.35,
    # D 素材数量 & 变化间隔
    "sticker_range": [6, 30], "sound_range": [6, 30], "broll_range": [0, 12], "effect_range": [0, 12],
    "max_change_gap_sec": 12.0,             # 最长无任何素材变化（> 该值 FAIL）
    # E 音频
    "lufs_target": -16.0, "lufs_tol": 1.5, "true_peak_max": -1.0, "max_clipped_samples": 0,
    "seg_spread_min_db": 4.0,               # 主轨分段 RMS p90−p10 ≥ 4dB（逐段归一化会压到 ~1.6）
    "jump_db": 6.0, "jump_ratio_max": 0.20,
}


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def load_spec(path):
    spec = json.loads(json.dumps(DEFAULT_SPEC))
    if path and not os.path.exists(path):
        print("FAIL --spec 文件不存在:", path, "（不会静默用默认阈值；不传 --spec 才用默认）")
        sys.exit(2)
    if path and os.path.exists(path):
        d = json.load(open(path, encoding="utf-8"))
        # 允许 spec 顶层写 gate 或直接写阈值
        d = d.get("gate", d) if isinstance(d, dict) else {}
        for k, v in d.items():
            if k == "speaking_rate" and isinstance(v, dict):
                spec["speaking_rate"].update(v)
            else:
                spec[k] = v
    return spec


# ---------- XML 解析 ----------
def parse_xml(p):
    s = open(p, encoding="utf-8", errors="replace").read()
    out = {"subs": [], "stickers": [], "sounds": [], "effects": [], "broll": [], "main": [], "bgm": []}
    blocks = re.findall(r"<subtitle\b[^>]*>(.*?)</subtitle>", s, re.S) or re.findall(r"<text\b[^>]*>(.*?)</text>", s, re.S)
    for b in blocks:
        t = re.search(r"<time ([^>]*)>", b)
        if not t:
            continue
        a = dict(re.findall(r'(\w+)="([^"]*)"', t.group(1)))
        txt = "".join(re.findall(r'<sub [^>]*text="([^"]*)"', b))
        st = float(a.get("start", 0)) / 1000.0
        du = float(a.get("duration", 0)) / 1000.0
        out["subs"].append((st, st + du, txt))
    out["subs"].sort()

    def startdur(seg):
        a = dict(re.findall(r'(\w+)="([^"]*)"', re.search(r"<time ([^>]*)>", seg).group(1)))
        return float(a.get("start", 0)) / 1000.0, float(a.get("duration", 0)) / 1000.0

    for seg in re.findall(r"<sticker\b[^>]*>.*?</sticker>", s, re.S):
        out["stickers"].append(startdur(seg))
    for seg in re.findall(r"<sound\b[^>]*>.*?</sound>", s, re.S):
        out["sounds"].append(startdur(seg))
    for seg in re.findall(r"<effect\b[^>]*>.*?</effect>", s, re.S):
        out["effects"].append(startdur(seg))
    for m in re.finditer(r"<video\b([^>]*)>(.*?)</video>", s, re.S):
        if 'track="track1"' in m.group(1):
            t = re.search(r"<time ([^>]*)>", m.group(2)).group(1)
            a = dict(re.findall(r'(\w+)="([^"]*)"', t))
            out["main"].append((float(a.get("duration", 0)) / 1000.0, float(a.get("speed", 1) or 1)))
        else:
            out["broll"].append(startdur(m.group(2)))
    # 新版 XML 用 <image> 轨道放图片/画中画素材
    for seg in re.findall(r"<image\b[^>]*>(.*?)</image>", s, re.S):
        if "<time " in seg:
            out["broll"].append(startdur(seg))
    for m in re.finditer(r"<audio\b[^>]*>(.*?)</audio>", s, re.S):
        a = dict(re.findall(r'(\w+)="([^"]*)"', re.search(r"<time ([^>]*)>", m.group(1)).group(1)))
        out["bgm"].append((float(a.get("duration", 0)) / 1000.0,))
    return out


# ---------- 媒体探测 ----------
def probe(path):
    r = run([FFPROBE, "-v", "error", "-show_entries",
             "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,bit_rate",
             "-of", "json", path])
    return json.loads(r.stdout or "{}")


def loudness(path):
    r = run([FFMPEG, "-hide_banner", "-nostats", "-i", path, "-filter_complex", "ebur128=peak=true", "-f", "null", "-"])
    txt = r.stderr
    k = txt.rfind("Integrated loudness:")  # 只认 Summary 块（逐帧日志里也有 I:）
    seg = txt[k:] if k >= 0 else txt
    i = re.search(r"I\s*:\s+(-?[0-9.]+)\s+LUFS", seg)
    tp = re.search(r"Peak\s*:\s+(-?[0-9.]+)\s+dBFS", seg)
    return (float(i.group(1)) if i else None, float(tp.group(1)) if tp else None)


def volumedetect(path):
    r = run([FFMPEG, "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"])
    t = r.stderr
    m = re.search(r"mean_volume\s*:\s+(-?[0-9.]+) dB", t)
    mx = re.search(r"max_volume\s*:\s+(-?[0-9.]+) dB", t)
    h = re.search(r"histogram_0db\s*:\s+(\d+)", t)
    return (float(m.group(1)) if m else None, float(mx.group(1)) if mx else None, int(h.group(1)) if h else 0)


def wav_mono16(path, sr=16000):
    fd, tmp = tempfile.mkstemp(suffix=".wav")
    os.close(fd)
    run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", str(sr), "-acodec", "pcm_s16le", tmp])
    return tmp


def envelope_stats(wav, win_ms=50, seg_durs=None):
    import numpy as np
    w = wave.open(wav, "rb")
    sr = w.getframerate()
    data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
    w.close()
    n = int(sr * win_ms / 1000)
    frames = len(data) // n
    if frames < 4:
        return None
    x = data[: frames * n].reshape(frames, n)
    db = 20 * np.log10(np.sqrt((x ** 2).mean(axis=1) + 1e-12) + 1e-9)
    d = np.abs(np.diff(db))
    jumps = int((d > 6.0).sum())
    out = {"frames": frames, "median_db": float(np.median(db)), "jump_count": jumps,
           "jump_ratio": jumps / max(1, frames - 1)}
    if seg_durs:
        segdb, t = [], 0.0
        for dur in seg_durs:
            i0, i1 = int(t * sr), int((t + dur) * sr)
            if i1 - i0 > 100:
                segdb.append(20 * np.log10(np.sqrt((data[i0:i1] ** 2).mean() + 1e-12) + 1e-9))
            t += dur
        if len(segdb) > 5:
            sg = np.array(segdb)
            out["seg_spread_db"] = float(np.percentile(sg, 90) - np.percentile(sg, 10))
            out["seg_stdev"] = float(sg.std())
    return out


# ---------- 主流程 ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--xml", default=None, help="applied_draft.xml（不给则尝试同目录/环境变量 TALK_XML）")
    ap.add_argument("--spec", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--audio-only", action="store_true", help="只查音频（跳过 XML 家族；不给 XML 时用）")
    a = ap.parse_args()
    spec = load_spec(a.spec)
    res = []

    def add(level, name, detail):
        res.append((level, name, detail))

    if not os.path.exists(a.video):
        print("FAIL video missing:", a.video)
        sys.exit(2)

    xml = a.xml or os.environ.get("TALK_XML")
    if not xml and os.path.exists(os.path.join(os.path.dirname(os.path.abspath(a.video)), "applied_draft.xml")):
        xml = os.path.join(os.path.dirname(os.path.abspath(a.video)), "applied_draft.xml")

    pr = probe(a.video)
    dur = float(pr.get("format", {}).get("duration", 0))
    size = int(pr.get("format", {}).get("size", 0))
    streams = pr.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    au = next((s for s in streams if s.get("codec_type") == "audio"), {})
    add("INFO", "成片", f"{dur:.2f}s {size / 1e6:.1f}MB {v.get('codec_name')} {v.get('width')}x{v.get('height')}@{v.get('r_frame_rate')} {au.get('codec_name')} {au.get('sample_rate','?')}Hz")

    if xml and os.path.exists(xml):
        x = parse_xml(xml)
        subs = x["subs"]

        # A. 语速（三口径）
        th = spec.get("speaking_rate") or {}
        m, verdicts = SR.metrics(subs, th)
        if "error" in m:
            add("FAIL", "语速", m["error"])
        else:
            for lv, nm, dt in verdicts:
                add(lv, "语速·" + nm, dt)

        # B. 字幕文本
        alltxt = "|".join(t for _, _, t in subs)
        bad = [w for w in spec["banned_words"] if w in alltxt]
        miss = [w for w in spec["required_words"] if w not in alltxt]
        add("FAIL" if bad else "PASS", "字幕敏感词", ("仍出现: " + ", ".join(bad)) if bad else "无禁用词")
        add("FAIL" if miss else "PASS", "字幕必留词", ("缺少: " + ", ".join(miss)) if miss else "必留词在")
        add("PASS" if len(subs) >= spec["min_subtitles"] else "WARN", "字幕条数", str(len(subs)))

        # C. 素材-字幕映射
        pad = spec["subtitle_pad_sec"]

        def spoken(t):
            return any(s0 - pad <= t <= s1 + pad for s0, s1, _ in subs)

        unmatched = []
        for name, items in (("sticker", x["stickers"]), ("sound", x["sounds"]), ("effect", x["effects"]), ("broll", x["broll"])):
            for st, du in items:
                if not spoken(st):
                    unmatched.append((name, round(st, 2)))
        if unmatched:
            add("FAIL", "素材-字幕映射", f"{len(unmatched)} 个素材落在无字幕处: {unmatched[:8]}")
        else:
            add("PASS", "素材-字幕映射", "贴纸/音效/特效/B-roll 全部落在有字幕的句子上")

        ts = sorted(round(s[0], 1) for s in x["sounds"])
        dup = [t for i, t in enumerate(ts[1:], 1) if abs(t - ts[i - 1]) < 0.15]
        add("WARN" if dup else "PASS", "音效重复", (f"同一时刻多音效: {dup[:5]}") if dup else "无同刻叠音")

        # D. 素材数量与变化间隔
        for name, n, rng in (("贴纸", len(x["stickers"]), spec["sticker_range"]), ("音效", len(x["sounds"]), spec["sound_range"]),
                             ("B-roll", len(x["broll"]), spec["broll_range"]), ("特效", len(x["effects"]), spec["effect_range"])):
            lo, hi = rng
            add("PASS" if lo <= n <= hi else ("WARN" if n > 0 else "FAIL"), f"{name}数量", f"{n} (期望 {lo}–{hi})")
        add("PASS" if x["bgm"] else "WARN", "BGM", (f"{len(x['bgm'])} 条，时长 {x['bgm'][0][0]:.1f}s") if x["bgm"] else "未检测到 <audio>")

        marks = sorted([s[0] for s in x["stickers"]] + [s[0] for s in x["sounds"]] + [s[0] for s in x["broll"]] + [s[0] for s in x["effects"]])
        if marks:
            mx, prev, at = 0.0, 0.0, 0.0
            for mk in marks:
                if mk - prev > mx:
                    mx, at = mk - prev, prev
                prev = mk
            if dur - prev > mx:
                mx, at = dur - prev, prev
            lim = spec["max_change_gap_sec"]
            lv = "PASS" if mx <= lim else ("WARN" if mx <= lim * 1.5 else "FAIL")
            add(lv, "画面变化间隔", f"最长 {mx:.1f}s 无任何素材变化（{at:.1f}s→{at + mx:.1f}s，上限 {lim}s）")
    elif a.audio_only:
        add("INFO", "XML", "--audio-only：跳过语速/字幕/素材映射/变化间隔检查")
    else:
        add("FAIL", "XML", "未提供 applied_draft.xml（--xml / TALK_XML）：语速/字幕/素材映射/变化间隔都没查 → 不算过门禁（只查音频请显式 --audio-only）")

    # E. 音频
    lufs, tp = loudness(a.video)
    mean_v, max_v, clipped = volumedetect(a.video)
    if lufs is None:
        add("WARN", "响度", "ebur128 未解析到 I")
    else:
        ok = abs(lufs - spec["lufs_target"]) <= spec["lufs_tol"]
        add("PASS" if ok else "FAIL", "响度", f"{lufs:.1f} LUFS (目标 {spec['lufs_target']}±{spec['lufs_tol']}, mean {mean_v} dB)")
    if tp is not None:
        add("PASS" if tp <= spec["true_peak_max"] else "FAIL", "真峰值", f"{tp:.1f} dBFS (≤ {spec['true_peak_max']})")
    add("PASS" if clipped <= spec["max_clipped_samples"] else "FAIL", "削波样本", f"{clipped}" + ("" if clipped <= spec["max_clipped_samples"] else f" 个样本顶到 0dB (max {max_v} dB)"))

    seg_durs = [d for d, _ in parse_xml(xml)["main"]] if (xml and os.path.exists(xml)) else None
    tmp = wav_mono16(a.video)
    try:
        env = envelope_stats(tmp, seg_durs=seg_durs)
        if env:
            # 1) 气口保留：字幕间隙(气口) vs 语音 的 RMS 落差（新样本主轨分段为纯语音，旧 seg_spread 失真）
            gap_ok = False
            try:
                import wave as _wave
                import numpy as np
                _subs = locals().get("subs")
                if xml and os.path.exists(xml) and _subs:
                    w = _wave.open(tmp, "rb"); sr0 = w.getframerate()
                    d0 = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
                    w.close()
                    wn0 = int(sr0 * 0.05); nf0 = len(d0) // wn0
                    fr0 = np.sqrt((d0[:nf0 * wn0].reshape(nf0, wn0) ** 2).mean(axis=1) + 1e-12)
                    tt0 = (np.arange(nf0) + 0.5) * 0.05
                    g0 = [(_subs[i][1], _subs[i + 1][0]) for i in range(len(_subs) - 1) if _subs[i + 1][0] - _subs[i][1] >= 0.10]
                    sp0 = [fr0[i0] for i0 in range(nf0) if any(a0 + 0.02 < tt0[i0] < b0 - 0.02 for a0, b0, _ in _subs)]
                    gp0 = [fr0[i0] for i0 in range(nf0) if any(a0 + 0.03 < tt0[i0] < b0 - 0.03 for a0, b0 in g0)]
                    if len(sp0) >= 20 and len(gp0) >= 10:
                        sdb = 20 * np.log10(np.median(sp0) + 1e-9); gdb = 20 * np.log10(np.median(gp0) + 1e-9)
                        drop = sdb - gdb
                        thr = float(spec.get("gap_drop_min_db", 12.0))
                        ok = drop >= thr
                        add("PASS" if ok else "FAIL", "气口保留", f"气口中位 {gdb:.1f} dBFS，语音中位 {sdb:.1f} dBFS，落差 {drop:.1f}dB (≥{thr:.0f}dB，未逐段归一化)")
                        gap_ok = True
                        if "seg_spread_db" in env:
                            add("INFO", "语音段起伏", f"主轨分段 RMS p90−p10 = {env['seg_spread_db']:.1f}dB, stdev {env['seg_stdev']:.2f}（参考）")
            except Exception as _e:
                pass
            if not gap_ok and "seg_spread_db" in env:
                ok = env["seg_spread_db"] >= spec["seg_spread_min_db"]
                add("PASS" if ok else "FAIL", "气口包络", f"主轨分段 RMS p90−p10 = {env['seg_spread_db']:.1f}dB (≥{spec['seg_spread_min_db']}), stdev {env['seg_stdev']:.2f}"
                    + ("" if ok else " → 疑似逐段归一化把气口抬平"))
            jr = env["jump_ratio"]
            lv = "PASS" if jr <= spec["jump_ratio_max"] else ("WARN" if jr <= spec["jump_ratio_max"] * 2 else "FAIL")
            add(lv, "包络跳变", f"{env['jump_count']} 次 >{spec['jump_db']}dB ({jr * 100:.1f}% 相邻帧)")
    finally:
        os.unlink(tmp)

    fails = [r for r in res if r[0] == "FAIL"]
    if a.json:
        print(json.dumps({"video": a.video, "duration": dur, "size": size, "xml": xml,
                          "checks": [{"level": l, "name": n, "detail": d} for l, n, d in res], "fail": len(fails)}, ensure_ascii=False, indent=1))
    else:
        print(f"== PRE-EXPORT GATE: {os.path.basename(a.video)}  {dur:.2f}s  {size / 1e6:.1f}MB ==")
        for l, n, d in res:
            print(f"[{l:4}] {n:<14} {d}")
        print(f"== RESULT: {'FAIL (' + str(len(fails)) + ' 项不合格) → 禁止导出' if fails else 'PASS → 可以导出'} ==")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()

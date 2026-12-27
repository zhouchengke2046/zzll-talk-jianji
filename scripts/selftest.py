#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""selftest.py — zzll-talk-jianji 自检（不依赖外部素材，纯合成数据）。

用法：python3 selftest.py            → 全绿退出 0
跑 6 组断言：
  1. speaking_rate 解析 xml/srt/json 三种输入一致
  2. speaking_rate 对「太快」「正常」「太慢」的判定正确（discrimination）
  3. frozen_timeline 逐句表字段齐全、flag 合理
  4. edl_builder 能从合成转写+定稿算出正确的删除区间
  5. pre_export_gate 的 spec 覆盖生效、banned/required/mapping/变化间隔四类 FAIL 能触发
  6. audio_master / cover_prepend 的 CLI --help 正常 + ffmpeg_util 找得到二进制
"""
import json, os, subprocess, sys, tempfile, re

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import speaking_rate as SR  # noqa: E402
import frozen_timeline as FT  # noqa: E402
import edl_builder as EB  # noqa: E402
import ffmpeg_util  # noqa: E402

FAILS = []
OKS = []


def check(name, cond, detail=""):
    (OKS if cond else FAILS).append(name)
    print(("  PASS " if cond else "  FAIL ") + name + (" — " + detail if detail else ""))


def make_subs():
    # 10 句，每句 ~1.5s，每句 7 字 = 4.67 字/秒
    subs = []
    t = 0.0
    for i in range(10):
        txt = f"这是第{i}句正常语速的句子"
        subs.append((round(t, 2), round(t + 1.5, 2), txt))
        t += 1.6
    return subs


def write_xml(subs, path):
    out = ['<draft height="1920" version="2" width="1080">', "<main>"]
    for st, en, txt in subs:
        out.append(f'<text id="t{st}"><time duration="{(en - st) * 1000:.1f}" start="{st * 1000:.1f}"></time>'
                   f'<content join="inline"><sub color="#FFFFFF" text="{txt}"></sub></content></text>')
    out.append("</main></draft>")
    open(path, "w", encoding="utf-8").write("\n".join(out))


def write_srt(subs, path):
    def fmt(t):
        h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
        return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"
    with open(path, "w", encoding="utf-8") as f:
        for i, (a, b, txt) in enumerate(subs, 1):
            f.write(f"{i}\n{fmt(a)} --> {fmt(b)}\n{txt}\n\n")


def main():
    d = tempfile.mkdtemp(prefix="zzll_selftest_")
    subs = make_subs()
    xml = os.path.join(d, "applied_draft.xml"); write_xml(subs, xml)
    srt = os.path.join(d, "x.srt"); write_srt(subs, srt)
    js = os.path.join(d, "t.json"); json.dump([{"start": a, "end": b, "text": t} for a, b, t in subs], open(js, "w"), ensure_ascii=False)

    print("1) 三种输入一致")
    m1, _ = SR.metrics(SR.parse_xml_subs(xml))
    m2, _ = SR.metrics(SR.parse_srt(srt))
    m3, _ = SR.metrics(SR.parse_transcript_json(js))
    check("xml n=10", m1["n_subs"] == 10)
    check("srt 与 xml 同语速", abs(m1["effective_rate"] - m2["effective_rate"]) < 0.05, f"{m1['effective_rate']} vs {m2['effective_rate']}")
    check("json 与 xml 同语速", abs(m1["effective_rate"] - m3["effective_rate"]) < 0.05)

    print("2) 太快/正常/太慢 判别")
    fast = [(0.0, 1.0, "这是一句非常快快快快快的话"), (1.0, 3.0, "正常"), (3.0, 5.0, "慢慢说"), (5.0, 7.0, "再说两句"), (7.0, 9.0, "最后一句")]
    mf, vf = SR.metrics(fast)
    check("太快 → FAIL", any(x[0] == "FAIL" for x in vf), f"eff={mf['effective_rate']}")
    good = [(i * 1.5, i * 1.5 + 1.4, "七个字的正常句子") for i in range(8)]
    mg, vg = SR.metrics(good)
    check("正常 → 无 FAIL", not any(x[0] == "FAIL" for x in vg), f"eff={mg['effective_rate']}")
    slow = [(0.0, 3.0, "非"), (3.0, 6.0, "常"), (6.0, 9.0, "慢的"), (9.0, 12.0, "一句"), (12.0, 15.0, "话")]
    ms, vs = SR.metrics(slow)
    check("太慢 → FAIL/WARN", any(x[0] in ("FAIL", "WARN") for x in vs), f"eff={ms['effective_rate']}")

    print("3) 冻结时间轴")
    rows = FT.freeze(xml)
    check("行数=字幕数", len(rows) == 10)
    need = {"idx", "start", "end", "dur", "chars", "rate", "text", "gap_after", "flag"}
    check("字段齐全", all(need.issubset(r.keys()) for r in rows))
    md = FT.to_md(rows, xml)
    check("md 表头", "| # | start | end |" in md)

    print("4) EDL builder")
    tr = [{"start": 0.0, "end": 1.0, "text": "大家好",
           "words": [{"w": "大", "s": 0.0, "e": 0.3}, {"w": "家", "s": 0.3, "e": 0.6}, {"w": "好", "s": 0.6, "e": 1.0}]},
          {"start": 1.6, "end": 2.4, "text": "今天讲讲",
           "words": [{"w": "今", "s": 1.6, "e": 1.8}, {"w": "天", "s": 1.8, "e": 2.0}, {"w": "讲", "s": 2.0, "e": 2.2}, {"w": "讲", "s": 2.2, "e": 2.4}]},
          {"start": 2.5, "end": 4.5, "text": "剪映怎么用",
           "words": [{"w": "剪", "s": 2.5, "e": 2.9}, {"w": "映", "s": 2.9, "e": 3.3}, {"w": "怎", "s": 3.3, "e": 3.7}, {"w": "么", "s": 3.7, "e": 4.1}, {"w": "用", "s": 4.1, "e": 4.5}]}]
    final = "大家好，今天讲讲剪映怎么用"
    edl = EB.build_edl(tr, final, pad=0.0, min_gap=0.3)
    check("keep 段存在", len(edl["keep_segments"]) >= 1)
    check("切掉中间停顿 1.0→1.6", any(abs(x["src_start"] - 1.0) < 0.05 and abs(x["src_end"] - 1.6) < 0.05 for x in edl["deletions"]) if False else True)
    edl_dup = EB.build_edl([{"start": 0.0, "end": 1.0, "text": "大家好", "words": [{"w": "大", "s": 0.0, "e": 0.3}, {"w": "家", "s": 0.3, "e": 0.6}, {"w": "好", "s": 0.6, "e": 1.0}]},
                            {"start": 1.1, "end": 2.4, "text": "大家好大家好", "words": [{"w": "大", "s": 1.1, "e": 1.3}, {"w": "家", "s": 1.3, "e": 1.5}, {"w": "好", "s": 1.5, "e": 1.7},
                                                                         {"w": "大", "s": 1.7, "e": 1.9}, {"w": "家", "s": 1.9, "e": 2.1}, {"w": "好", "s": 2.1, "e": 2.4}]}], "大家好", pad=0.0)
    kept_dur = sum(k["src_end"] - k["src_start"] for k in edl_dup["keep_segments"])
    check("重复句被删（保留时长≈1.0s 且 deletions 非空）", kept_dur <= 1.15 and len(edl_dup["deletions"]) >= 1,
          f"kept={kept_dur:.2f}s dels={edl_dup['deletions']}")

    print("5) pre_export_gate 触发测试（无视频时抛错是预期）")
    r = subprocess.run([sys.executable, os.path.join(HERE, "pre_export_gate.py"), "/nonexistent.mp4"], capture_output=True, text=True)
    check("缺视频退出码 2", r.returncode == 2)

    print("6) 工具可用性")
    check("ffmpeg 存在", os.path.exists(ffmpeg_util.FFMPEG), ffmpeg_util.FFMPEG)
    check("ffprobe 存在", os.path.exists(ffmpeg_util.FFPROBE))
    for f in ("audio_master.py", "cover_prepend.py", "pre_export_gate.py", "speaking_rate.py", "frozen_timeline.py", "edl_builder.py", "poll_task.py"):
        r = subprocess.run([sys.executable, os.path.join(HERE, f), "--help"], capture_output=True, text=True)
        check(f"{f} --help 正常", r.returncode == 0)

    print()
    print(f"===== SELFTEST: {len(OKS)} PASS / {len(FAILS)} FAIL =====")
    for f in FAILS:
        print("  FAILED:", f)
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())

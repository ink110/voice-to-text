#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""同一批音频跑多个 ASR 模型，输出速度和字错率对比。

用法：
  python ab_test.py --dir samples --models qwen,whisper
  python ab_test.py a.wav b.wav --models qwen,whisper,firered --ref-dir samples/ref
  python ab_test.py --dir samples --models qwen --hotwords "张三,产品名"
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime

from asr import load_model, transcribe

PUNCT = re.compile(r"[\s，。！？、；：“”‘’（）()《》〈〉【】\[\]{}<>,.!?;:'\"`~·…—\-_/\\|@#$%^&*+=]+")


def norm(text):
    return PUNCT.sub("", (text or "").lower())


def edit_distance(a, b):
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(ref, hyp):
    r, h = norm(ref), norm(hyp)
    if not r:
        return None
    return round(edit_distance(r, h) / len(r), 4)


def find_ref(audio, ref_dir):
    if not ref_dir:
        return None
    base = os.path.splitext(os.path.basename(audio))[0]
    for ext in (".txt", ".md"):
        p = os.path.join(ref_dir, base + ext)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                return f.read().strip()
    return None


def main():
    ap = argparse.ArgumentParser(description="ASR 多模型 A/B")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--dir", default="")
    ap.add_argument("--models", default="qwen,whisper")
    ap.add_argument("--ref-dir", default="")
    ap.add_argument("--hotwords", default="")
    ap.add_argument("--hotwords-file", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "hotwords.txt"))
    ap.add_argument("--context", default="")
    ap.add_argument("--language", default="zh")
    ap.add_argument("--out-dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
    ap.add_argument("--include-builtin", action="store_true")
    args = ap.parse_args()

    files = list(args.files)
    if args.dir:
        for name in sorted(os.listdir(args.dir)):
            if name.lower().endswith((".wav", ".mp3", ".m4a", ".flac", ".ogg")):
                files.append(os.path.join(args.dir, name))
    if not files:
        raise SystemExit("没有音频。用 --dir 或直接传文件。")

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if not models or not all(m in ("qwen", "whisper", "firered") for m in models):
        ap.error("请选择 qwen、whisper 或 firered")
    hotwords = []
    for path in (args.hotwords_file, os.path.join(os.path.dirname(os.path.abspath(__file__)), "hotwords.auto.txt")):
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                hotwords += [ln.strip() for ln in f if ln.strip() and not ln.startswith("#")]
    hotwords += [w.strip() for w in args.hotwords.split(",") if w.strip()]

    loaded = {}
    for m in models:
        print("加载模型 %s ..." % m, file=sys.stderr)
        try:
            loaded[m] = load_model(m)
        except Exception as e:
            print("  失败：%s" % e, file=sys.stderr)
            loaded[m] = None

    rows = []
    for audio in files:
        ref = find_ref(audio, args.ref_dir)
        if args.include_builtin:
            meta_path = os.path.splitext(audio)[0] + ".json"
            if os.path.exists(meta_path):
                try:
                    meta = json.load(open(meta_path, encoding="utf-8"))
                    builtin = (meta.get("builtin") or "").strip()
                    if builtin:
                        rows.append({"audio": audio, "model": "wechat",
                                     "seconds": 0.0, "chars": len(norm(builtin)),
                                     "cer": cer(ref, builtin) if ref else None,
                                     "text": builtin, "error": None})
                except Exception:
                    pass
        for m in models:
            model = loaded.get(m)
            print("转写 %s · %s" % (os.path.basename(audio), m), file=sys.stderr)
            t0 = time.time()
            try:
                if model is None:
                    raise RuntimeError("模型加载失败，请检查本地模型")
                out = transcribe(model, m, audio, args.language, hotwords, args.context)
                if isinstance(out, list):
                    out = out[0]
                text = (getattr(out, "text", "") or "").strip()
                err = None if text else "没有识别到可用文字"
            except Exception as e:
                text, err = "", str(e) or type(e).__name__
            sec = time.time() - t0
            rows.append({
                "audio": audio,
                "model": m,
                "seconds": round(sec, 2),
                "chars": len(norm(text)),
                "cer": cer(ref, text) if ref and not err else None,
                "text": text,
                "error": err,
            })

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    os.makedirs(args.out_dir, exist_ok=True)
    json_path = os.path.join(args.out_dir, "ab-%s.json" % stamp)
    md_path = os.path.join(args.out_dir, "ab-%s.md" % stamp)
    with open(json_path, "x", encoding="utf-8") as f:
        json.dump({"files": files, "models": models, "rows": rows},
                  f, ensure_ascii=False, indent=2)

    failed = sum(bool(r["error"]) for r in rows)
    summary = f"共 {len(rows)} 项，完成 {len(rows) - failed} 项，失败 {failed} 项。"
    lines = ["# ASR A/B · %s" % stamp, "", summary, "",
             "| 音频 | 模型 | 耗时(s) | 字数 | CER |",
             "| --- | --- | ---: | ---: | ---: |"]
    for r in rows:
        lines.append("| %s | %s | %.2f | %d | %s |" % (
            os.path.basename(r["audio"]), r["model"], r["seconds"], r["chars"],
            "-" if r["cer"] is None else "%.2f%%" % (r["cer"] * 100)))
    lines.append("")
    for r in rows:
        lines += ["## %s · %s" % (os.path.basename(r["audio"]), r["model"]), ""]
        lines.append(r["text"] if r["text"] else "（失败：%s）" % r["error"])
        lines.append("")
    with open(md_path, "x", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(summary)
    print("\n结果：%s\n      %s" % (md_path, json_path))
    for r in rows:
        if r["error"]:
            print(f"{os.path.basename(r['audio'])} · {r['model']} 失败，{r['error']}")
            continue
        c = "-" if r["cer"] is None else "%.2f%%" % (r["cer"] * 100)
        print("%-24s %-8s %6.2fs  CER %s" % (
            os.path.basename(r["audio"]), r["model"], r["seconds"], c))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

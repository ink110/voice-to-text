#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""统一入口：音频 -> 文字（可选润色 / 多模型 A/B）。

底层引擎在 ~/.claude/tools/asr/；本脚本只做格式转换、调用和输出组织。
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

APP_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, APP_DIR)
from refine import refine_text  # noqa: E402

ASR_DIR = os.environ.get("VOICE_TO_TEXT_HOME") or os.path.expanduser("~/.claude/tools/asr")
ASR_PY = os.path.join(ASR_DIR, ".venv/bin/python")
ASR_CLI = os.path.join(ASR_DIR, "asr.py")
AB_CLI = os.path.join(ASR_DIR, "ab_test.py")
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
AUDIO_EXT = (".wav", ".m4a", ".mp3", ".aac", ".flac", ".ogg", ".mp4", ".mov")


def collect(args):
    files = list(args.files)
    if args.dir:
        for name in sorted(os.listdir(args.dir)):
            if name.lower().endswith(AUDIO_EXT):
                files.append(os.path.join(args.dir, name))
    return files


def to_wav(path, tmpdir):
    if path.lower().endswith(".silk"):
        raise SystemExit("silk 需要先解码：用微信入口的 media.mjs silk2wav，或先转成 wav。")
    out = os.path.join(tmpdir, os.path.splitext(os.path.basename(path))[0] + ".wav")
    proc = subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
                           "-i", path, "-ar", "16000", "-ac", "1", out],
                          capture_output=True, text=True, timeout=600)
    if proc.returncode != 0 or not os.path.exists(out):
        raise SystemExit("音频转换失败：%s\n%s" % (path, proc.stderr[-500:]))
    return out


def transcribe(wav, args):
    cmd = [ASR_PY, ASR_CLI, wav, "--model", args.model,
           "--language", args.language, "--json"]
    if args.hotwords_file:
        cmd += ["--hotwords-file", args.hotwords_file]
    if args.hotwords:
        cmd += ["--hotwords", args.hotwords]
    if args.context:
        cmd += ["--context", args.context]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    out = (proc.stdout or "").strip()
    if proc.returncode != 0 or not out:
        raise SystemExit("转写失败：%s\n%s" % (os.path.basename(wav),
                                              (proc.stderr or out)[-500:]))
    return json.loads(out)


def find_alt(path, alt_arg):
    if not alt_arg:
        return ""
    if os.path.isdir(alt_arg):
        base = os.path.splitext(os.path.basename(path))[0]
        for ext in (".txt", ".md"):
            p = os.path.join(alt_arg, base + ext)
            if os.path.exists(p):
                return open(p, encoding="utf-8").read().strip()
        return ""
    return open(alt_arg, encoding="utf-8").read().strip()


def main():
    ap = argparse.ArgumentParser(description="音频转文字（可选润色 / A/B）")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--dir", default="")
    ap.add_argument("--model", default="qwen", choices=["qwen", "whisper", "firered"])
    ap.add_argument("--language", default="zh")
    ap.add_argument("--hotwords", default="")
    ap.add_argument("--hotwords-file", help="本次使用的 UTF-8 词表，替代默认手写词表，每行一词")
    ap.add_argument("--context", default="")
    ap.add_argument("--refine", action="store_true", help="按口述成文规则润色")
    ap.add_argument("--alt", default="", help="第二份转写文本")
    ap.add_argument("--alt-file", default="", help="第二份转写文件或目录")
    ap.add_argument("--ab", action="store_true", help="多模型 A/B")
    ap.add_argument("--out", default="", help="输出目录，写 .txt / .refined.md")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if args.hotwords_file:
        args.hotwords_file = os.path.expanduser(args.hotwords_file)
        if not os.path.isfile(args.hotwords_file):
            ap.error("找不到词表：" + args.hotwords_file)
        try:
            with open(args.hotwords_file, encoding="utf-8") as src:
                src.read()
        except (UnicodeError, OSError):
            ap.error("无法读取词表，请确认文件权限和 UTF-8 编码")
    files = collect(args)
    if not files:
        raise SystemExit("没有音频：用 --dir 或直接传文件。")

    if args.ab:
        cmd = [ASR_PY, AB_CLI] + files + ["--models", "qwen,whisper", "--language", args.language]
        for flag, value in [("--hotwords", args.hotwords), ("--hotwords-file", args.hotwords_file),
                            ("--context", args.context), ("--out-dir", args.out)]:
            if value:
                cmd += [flag, value]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
        if proc.returncode:
            raise SystemExit(proc.stderr[-1000:] or "模型对比失败")
        print(proc.stdout.strip() or proc.stderr[-1000:])
        return

    results = []
    with tempfile.TemporaryDirectory(prefix="voice-to-text-") as tmp:
        for path in files:
            wav = to_wav(path, tmp)
            data = transcribe(wav, args)
            text = data.get("text", "").strip()
            alt = find_alt(path, args.alt_file) or args.alt
            refined = ""
            if args.refine and text:
                sources = [("本地 ASR 转写", text)]
                if alt:
                    sources.insert(0, ("参考转写", alt))
                refined, ok = refine_text(sources, context=args.context)
            results.append({
                "file": path,
                "model": args.model,
                "text": text,
                "refined": refined,
                "seconds": data.get("infer_seconds"),
            })
            if args.out:
                os.makedirs(args.out, exist_ok=True)
                base = os.path.splitext(os.path.basename(path))[0]
                with open(os.path.join(args.out, base + ".txt"), "w", encoding="utf-8") as f:
                    f.write(text + "\n")
                if refined:
                    with open(os.path.join(args.out, base + ".refined.md"), "w", encoding="utf-8") as f:
                        f.write(refined + "\n")

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for r in results:
            print("===== %s =====" % os.path.basename(r["file"]))
            print((r["refined"] or r["text"]).strip())
            print()


if __name__ == "__main__":
    main()

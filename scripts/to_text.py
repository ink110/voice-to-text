#!/usr/bin/env python3
"""本地语音转写、可选的文字润色和双模型对比。"""

import argparse
from itertools import count
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from refine import RefineError, refine_text

ASR_DIR = Path(os.environ.get("VOICE_TO_TEXT_HOME") or "~/.claude/tools/asr").expanduser()
ASR_PY = str(ASR_DIR / ".venv/bin/python")
ASR_CLI = str(ASR_DIR / "asr.py")
AB_CLI = str(ASR_DIR / "ab_test.py")
FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
AUDIO_EXT = (".wav", ".m4a", ".mp3", ".aac", ".flac", ".ogg", ".mp4", ".mov")


class TranscriptionError(Exception):
    pass


def collect(args):
    files = list(args.files)
    if args.dir:
        for name in sorted(os.listdir(args.dir)):
            if name.lower().endswith(AUDIO_EXT + (".silk",)):
                files.append(os.path.join(args.dir, name))
    return files


def run_local(cmd, timeout, label, *, allow_partial=False):
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                              env=dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1"))
    except FileNotFoundError as exc:
        tool = "ffmpeg" if cmd[0] == FFMPEG else "本地转写环境，请先运行 install.sh"
        raise TranscriptionError("找不到" + tool) from exc
    except subprocess.TimeoutExpired as exc:
        raise TranscriptionError(label + "超时") from exc
    if proc.returncode and not allow_partial:
        reason = "请检查文件是否可播放" if cmd[0] == FFMPEG else "请检查本地模型和运行环境"
        raise TranscriptionError(f"{label}失败（退出码 {proc.returncode}），{reason}")
    return proc


def to_wav(path, tmpdir):
    if not os.path.isfile(path):
        raise TranscriptionError("找不到本地音频文件")
    if path.lower().endswith(".silk"):
        raise TranscriptionError("请先将 silk 解码为 wav")
    out = os.path.join(tmpdir, "input.wav")
    run_local([FFMPEG, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
               "-protocol_whitelist", "file,pipe", "-i", os.path.abspath(path),
               "-ar", "16000", "-ac", "1", out], 600, "音频转换")
    if not os.path.isfile(out):
        raise TranscriptionError("音频转换未生成文件")
    return out


def vocabulary_args(args):
    cmd = []
    for flag, value in [("--hotwords-file", args.hotwords_file),
                        ("--hotwords", args.hotwords), ("--context", args.context)]:
        if value:
            cmd += [flag, value]
    return cmd


def transcribe(wav, args):
    cmd = [ASR_PY, ASR_CLI, wav, "--model", args.model,
           "--language", args.language, "--json"] + vocabulary_args(args)
    proc = run_local(cmd, 1800, "语音识别")
    try:
        data = json.loads(proc.stdout)
    except ValueError as exc:
        raise TranscriptionError("本地引擎未返回有效的转写结果") from exc
    if not isinstance(data, dict) or not isinstance(data.get("text"), str):
        raise TranscriptionError("本地引擎返回的文字格式无效")
    return data


def find_alt(path, alt_arg):
    location = Path(alt_arg).expanduser()
    if location.is_dir():
        matches = [location / (Path(path).stem + ext) for ext in (".txt", ".md")]
        location = next((p for p in matches if p.is_file()), None)
        if location is None:
            raise RefineError("参考稿目录中没有同名的 .txt 或 .md 文件。")
    try:
        text = location.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError) as exc:
        raise RefineError("参考稿不可读，请检查文件路径和 UTF-8 编码。") from exc
    if not text:
        raise RefineError("参考稿为空。")
    return text


def save_raw(directory, stem, text):
    """以独占创建的原稿确定这一对文件的编号。保留孤立的成稿和已有链接。"""
    directory.mkdir(parents=True, exist_ok=True)
    for number in count(1):
        base = stem if number == 1 else f"{stem}-{number}"
        raw = directory / (base + ".txt")
        draft = directory / (base + ".refined.md")
        if os.path.lexists(draft):
            continue
        try:
            with raw.open("x", encoding="utf-8") as stream:
                stream.write(text + "\n")
        except FileExistsError:
            continue
        return raw, draft


def process_file(path, args):
    result = {"file": path, "model": args.model, "text": "", "refined": "",
              "seconds": None, "raw_path": None, "refined_path": None,
              "status": "ok", "error": None}
    try:
        with tempfile.TemporaryDirectory(prefix="voice-to-text-") as tmp:
            data = transcribe(to_wav(path, tmp), args)
        result["text"] = data["text"].strip()
        result["seconds"] = data.get("infer_seconds")
        if not result["text"]:
            raise TranscriptionError("未识别到可用文字，请检查音频内容")
    except (TranscriptionError, OSError, UnicodeError) as exc:
        result.update(status="transcription_failed", error=str(exc))
        return result

    try:
        # 先确定参考稿，避免输出目录与参考稿目录重合时把刚写入的原稿拿来比对。
        alt, reference_error = args.alt, None
        if args.alt_file:
            try:
                alt = find_alt(path, args.alt_file)
            except RefineError as exc:
                reference_error = exc
        # 润色失败、参考稿不可读或服务中断，都应保留转写原稿。
        if args.out:
            raw, draft = save_raw(Path(args.out).expanduser(), Path(path).stem, result["text"])
            result["raw_path"] = str(raw)
        if args.refine:
            sources = [("本地 ASR 转写", result["text"])]
            if reference_error:
                raise reference_error
            if alt:
                sources.append(("参考转写", alt))
            result["refined"] = refine_text(sources, context=args.context, hotwords=args.hotwords)
            if args.out:
                with draft.open("x", encoding="utf-8") as stream:
                    stream.write(result["refined"] + "\n")
                result["refined_path"] = str(draft)
    except RefineError as exc:
        result.update(status="refine_failed", error=str(exc))
    except OSError as exc:
        result.update(status="save_failed", error=str(exc))
    return result


def parse_args():
    ap = argparse.ArgumentParser(description="本地录音转写。默认只识别原文，不调用润色服务。")
    ap.add_argument("files", nargs="*")
    ap.add_argument("--dir", default="")
    ap.add_argument("--model", default="qwen", choices=["qwen", "whisper", "firered"])
    ap.add_argument("--language", default="zh")
    ap.add_argument("--hotwords", default="", help="额外词语，润色时也会提供给 Claude")
    ap.add_argument("--hotwords-file", help="本地识别专用的 UTF-8 词表，每行一词")
    ap.add_argument("--context", default="", help="上下文，润色时也会提供给 Claude")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--refine", action="store_true",
                      help="允许 Claude CLI 整理转写文字、参考稿和指定的规则，可能联网")
    mode.add_argument("--ab", action="store_true", help="对比本地 Qwen 与 Whisper")
    refs = ap.add_mutually_exclusive_group()
    refs.add_argument("--alt", default="", help="第二份转写，配合 --refine")
    refs.add_argument("--alt-file", default="", help="参考稿文件或目录，配合 --refine")
    ap.add_argument("--out", default="", help="另存原稿和可选成稿，重名时自动编号")
    ap.add_argument("--json", action="store_true", help="逐文件返回状态、文字和实际路径")
    args = ap.parse_args()
    if (args.alt or args.alt_file) and not args.refine:
        ap.error("合并参考稿需显式指定 --refine，会使用 Claude CLI，可能联网")
    if args.ab and args.json:
        ap.error("--ab 已单独生成 JSON 和 Markdown 报告，请移除 --json")
    if args.hotwords_file:
        args.hotwords_file = os.path.expanduser(args.hotwords_file)
        try:
            Path(args.hotwords_file).read_text(encoding="utf-8")
        except (UnicodeError, OSError):
            ap.error("无法读取词表，请检查路径、权限和 UTF-8 编码")
    try:
        files = collect(args)
    except OSError as exc:
        ap.error(f"无法读取音频目录，{exc}")
    if not files:
        ap.error("没有音频，请用 --dir 或直接传文件")
    if len(files) > 1 and (args.alt or args.alt_file):
        if not args.alt_file or not Path(args.alt_file).expanduser().is_dir():
            ap.error("多份录音请用 --alt-file 指定参考稿目录，或分别处理")
        if len({Path(p).stem.casefold() for p in files}) < len(files):
            ap.error("同名录音无法区分参考稿，请分开处理")
    return args, files


def main():
    args, files = parse_args()
    if args.ab:
        cmd = [ASR_PY, AB_CLI] + files + ["--models", "qwen,whisper", "--language", args.language]
        cmd += vocabulary_args(args)
        if args.out:
            cmd += ["--out-dir", args.out]
        try:
            proc = run_local(cmd, 3600, "模型对比", allow_partial=True)
        except (TranscriptionError, OSError) as exc:
            print(exc, file=sys.stderr)
            return 1
        if proc.stdout.strip():
            print(proc.stdout.strip())
        elif proc.returncode:
            print("模型对比失败，请检查本地环境、文件和输出目录。", file=sys.stderr)
        return proc.returncode

    results = []
    labels = {"transcription_failed": "转写失败", "refine_failed": "转写完成，润色失败",
              "save_failed": "文件保存失败"}
    for path in files:
        result = process_file(path, args)
        results.append(result)
        if result["error"]:
            print(f"{path} · {labels[result['status']]}，{result['error']}", file=sys.stderr)
        if not args.json and result["text"]:
            print(f"===== {path} =====")
            print(result["refined"] or result["text"], flush=True)
            for field, label in [("raw_path", "原稿"), ("refined_path", "成稿")]:
                if result[field]:
                    print(f"{label}已保存到 {result[field]}", file=sys.stderr)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    failed = sum(r["status"] != "ok" for r in results)
    if len(results) > 1:
        print(f"共 {len(results)} 份，完成 {len(results) - failed} 份，需处理 {failed} 份。", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

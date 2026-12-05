#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地语音识别 CLI：音频 -> 文本。

用法：
  python asr.py audio.wav --model qwen --language zh
  python asr.py audio.wav --model qwen --hotwords "张三,产品名" --context "..."
  python asr.py audio.wav --model whisper
  python asr.py audio.wav --model firered
"""

import argparse
import json
import os
import sys
import time

APP_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(APP_DIR, "models")

MODEL_PATHS = {
    "qwen": os.path.join(MODELS_DIR, "qwen3-asr-1.7b-8bit"),
    "firered": os.path.join(MODELS_DIR, "fireredasr2-aed-mlx"),
    "whisper": os.path.join(MODELS_DIR, "whisper-large-v3-turbo"),
}
REPO_IDS = {
    "qwen": "mlx-community/Qwen3-ASR-1.7B-8bit",
    "firered": "mlx-community/FireRedASR2-AED-mlx",
    "whisper": "mlx-community/whisper-large-v3-turbo",
}


def resolve_model(name):
    if name not in MODEL_PATHS:
        raise SystemExit("未知模型：%s（可选 qwen / firered / whisper）" % name)
    path = MODEL_PATHS[name]
    if os.path.isdir(path) and os.listdir(path):
        return path
    return REPO_IDS[name]


def lang_for(name, lang):
    if not lang:
        return None
    low = lang.lower()
    if name == "qwen":
        return "Chinese" if low in ("zh", "zh-cn", "zh_cn", "chinese", "cn") else lang
    return "zh" if low in ("zh", "zh-cn", "zh_cn", "chinese", "cn") else lang


def load_model(name):
    from mlx_audio.stt import load
    return load(resolve_model(name))


def transcribe(model, name, audio, lang=None, hotwords=None, context=None):
    language = lang_for(name, lang)
    if name == "qwen":
        return model.generate(audio, language=language,
                              hotwords=hotwords or None,
                              system_prompt=context or None)
    if name == "whisper":
        return model.generate(audio, language=language,
                              hotwords=hotwords or None,
                              initial_prompt=context or None)
    if name == "firered":
        return model.generate(audio)
    raise SystemExit("未知模型：%s" % name)


def main():
    ap = argparse.ArgumentParser(description="本地语音识别")
    ap.add_argument("audio")
    ap.add_argument("--model", default="qwen", choices=["qwen", "firered", "whisper"])
    ap.add_argument("--language", default="zh")
    ap.add_argument("--hotwords", default="", help="逗号分隔的额外词表")
    ap.add_argument("--hotwords-file", default=os.path.join(APP_DIR, "hotwords.txt"),
                    help="每行一个词的词表文件")
    ap.add_argument("--context", default="", help="给模型的上下文提示")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(args.audio):
        raise SystemExit("找不到音频：%s" % args.audio)

    words = []
    for path in (args.hotwords_file, os.path.join(APP_DIR, "hotwords.auto.txt")):
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                words += [ln.strip() for ln in f if ln.strip() and not ln.startswith("#")]
    words += [w.strip() for w in args.hotwords.split(",") if w.strip()]
    seen = set()
    words = [w for w in words if not (w in seen or seen.add(w))]
    start = time.time()
    model = load_model(args.model)
    load_sec = time.time() - start
    t0 = time.time()
    out = transcribe(model, args.model, args.audio, args.language,
                     words, args.context)
    elapsed = time.time() - t0

    if isinstance(out, list):
        out = out[0]
    text = (getattr(out, "text", "") or "").strip()

    if args.json:
        print(json.dumps({
            "model": args.model,
            "text": text,
            "language": getattr(out, "language", None),
            "load_seconds": round(load_sec, 2),
            "infer_seconds": round(elapsed, 2),
            "audio_seconds": round(getattr(out, "total_time", 0), 2),
        }, ensure_ascii=False, indent=2))
    else:
        print(text)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把口述转写整理成成文。

规则默认读取知识库里的「口述成文工作流」；路径可通过
~/.config/voice-to-text/config.json 或环境变量配置。
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys

CONFIG_PATH = os.path.expanduser("~/.config/voice-to-text/config.json")
ASR_DIR = os.environ.get("VOICE_TO_TEXT_HOME") or os.path.expanduser("~/.claude/tools/asr")

FALLBACK_RULES = """你是口述整理器。只做整理，不创作；不添加原文没有的事实、数字、观点。
去掉填充词和口头禅；合并重复；改口只留最后一次；执行「另起一段/列表/标题」等口述命令但不写进正文；
相对时间（下周一/明天）和金额、数量保持口述原样，不擅自换算成具体日期或阿拉伯数字；
专有名词按词表校正，无法判断就保持原样；只输出整理后的正文。"""


def load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


CFG = load_config()
CLAUDE = CFG.get("claude") or shutil.which("claude") or "/usr/local/bin/claude"
VAULT = os.environ.get("VOICE_TO_TEXT_VAULT") or CFG.get("vault") or ""
RULES_DOC = (os.environ.get("VOICE_TO_TEXT_RULES") or CFG.get("rules")
             or (os.path.join(VAULT, "01-notes/口述成文工作流.md") if VAULT else ""))


def load_rules():
    if RULES_DOC:
        try:
            raw = open(RULES_DOC, encoding="utf-8").read()
            m = re.search(r"```text\n(.*?)```", raw, re.S)
            if m and m.group(1).strip():
                return m.group(1).strip()
        except Exception:
            pass
    return FALLBACK_RULES


def load_hotwords(limit=60):
    words = []
    for name in ("hotwords.txt", "hotwords.auto.txt", "hotwords.example.txt"):
        p = os.path.join(ASR_DIR, name)
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                words += [ln.strip() for ln in f if ln.strip() and not ln.startswith("#")]
            if words:
                break
    seen, out = set(), []
    for w in words:
        if w not in seen:
            seen.add(w)
            out.append(w)
    return out[:limit]


def clean_env():
    env = os.environ.copy()
    for key in list(env):
        if key.startswith("CLAUDE") or key == "AI_AGENT":
            env.pop(key, None)
    env["PATH"] = ":".join([
        os.path.dirname(CLAUDE), "/usr/local/bin", "/opt/homebrew/bin",
        "/usr/bin", "/bin", "/usr/sbin", "/sbin"])
    return env


def refine_text(transcripts, context=""):
    if isinstance(transcripts, str):
        transcripts = [("口述转写", transcripts)]
    sources = [(lbl, txt) for lbl, txt in transcripts if (txt or "").strip()]
    if not sources:
        return "", False
    raw = "\n\n".join("=== %s ===\n%s" % (lbl, txt) for lbl, txt in sources)
    hint = "、".join(load_hotwords())
    prompt = (
        "严格按下面的「口述整理器」规则，把下面的口述转写整理成成文。\n"
        "如果有多份转写，先用它们交叉核对出最准确的原文，再整理；只输出一份成文。\n"
        "专有名词冲突时，优先选与词表一致的那个；无法判断就选更可能的一个，"
        "绝对不要用「/」并列两个版本。\n"
        "只输出整理后的正文，不要解释、不要加开场，不要编造原文没有的信息。\n\n"
        "%s%s=== 规则 ===\n%s\n\n=== 口述转写 ===\n%s\n"
        % (("=== 上下文 ===\n%s\n\n" % context) if context else "",
           ("=== 词表 ===\n%s\n\n" % hint) if hint else "",
           load_rules(), raw)
    )
    cwd = VAULT if VAULT and os.path.isdir(VAULT) else os.path.expanduser("~")
    try:
        proc = subprocess.run(
            [CLAUDE, "-p", prompt, "--permission-mode", "bypassPermissions"],
            cwd=cwd, env=clean_env(), capture_output=True, text=True, timeout=300)
        out = (proc.stdout or "").strip()
        out = re.sub(r"^```[a-zA-Z]*\n", "", out)
        out = re.sub(r"\n```$", "", out).strip()
        if proc.returncode == 0 and out:
            return out, True
        return sources[0][1], False
    except Exception:
        return sources[0][1], False


def main():
    ap = argparse.ArgumentParser(description="口述整理")
    ap.add_argument("--text", default="")
    ap.add_argument("--alt", default="", help="第二份转写")
    ap.add_argument("--alt-file", default="")
    ap.add_argument("--context", default="")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    text = args.text or sys.stdin.read()
    if not text.strip():
        raise SystemExit("没有输入文本。")
    sources = [("本地 ASR 转写", text)]
    alt = args.alt
    if args.alt_file:
        alt = open(args.alt_file, encoding="utf-8").read()
    if alt.strip():
        sources.insert(0, ("参考转写", alt.strip()))
    out, ok = refine_text(sources, context=args.context)
    if args.json:
        print(json.dumps({"ok": ok, "text": out}, ensure_ascii=False, indent=2))
    else:
        print(out)


if __name__ == "__main__":
    main()

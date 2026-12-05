#!/usr/bin/env bash
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
ENGINE="${VOICE_TO_TEXT_HOME:-$HOME/.claude/tools/asr}"

echo "== voice-to-text install"
echo "repo:   $REPO"
echo "engine: $ENGINE"

mkdir -p "$ENGINE/models" "$ENGINE/out"
cp "$REPO/engine/asr.py" "$REPO/engine/ab_test.py" "$REPO/engine/build_hotwords.py" "$ENGINE/"
if [ ! -f "$ENGINE/hotwords.txt" ]; then
  cp "$REPO/engine/hotwords.example.txt" "$ENGINE/hotwords.txt"
  echo "created $ENGINE/hotwords.txt"
fi

if [ ! -x "$ENGINE/.venv/bin/python" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv "$ENGINE/.venv" --python 3.12
    uv pip install --python "$ENGINE/.venv/bin/python" -r "$REPO/requirements.txt"
  elif command -v python3.12 >/dev/null 2>&1; then
    python3.12 -m venv "$ENGINE/.venv"
    "$ENGINE/.venv/bin/pip" install -r "$REPO/requirements.txt"
  else
    echo "需要 Python 3.12 或 uv；请先安装其一。" >&2
    exit 1
  fi
fi

mkdir -p "$HOME/.claude/skills" "$HOME/.claude/skills-visible"
ln -sfn "$REPO" "$HOME/.claude/skills/voice-to-text"
ln -sfn "$REPO" "$HOME/.claude/skills-visible/voice-to-text"

echo
echo "安装完成。下一步："
echo "  1. ./scripts/download_models.sh"
echo "  2. 可选：cp config.example.json ~/.config/voice-to-text/config.json 并填写 vault"
echo "  3. 试跑：python3 scripts/to_text.py 音频.wav --refine"

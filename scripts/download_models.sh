#!/usr/bin/env bash
set -euo pipefail

ENGINE="${VOICE_TO_TEXT_HOME:-$HOME/.claude/tools/asr}"
MIRROR="${HF_ENDPOINT:-https://hf-mirror.com}"
WITH_FIRERED=0
[ "${1:-}" = "--firered" ] && WITH_FIRERED=1

get() { # url dest
  local url="$1" dest="$2"
  if [ -s "$dest" ]; then
    echo "skip $dest"
    return
  fi
  mkdir -p "$(dirname "$dest")"
  echo "get  $dest"
  curl -L --fail --retry 5 --retry-delay 3 -o "$dest" "$url"
}

get_big() { # url dest
  local url="$1" dest="$2"
  mkdir -p "$(dirname "$dest")"
  echo "get  $dest"
  curl -L --fail --retry 5 --retry-delay 3 -C - -o "$dest" "$url"
}

echo "== Qwen3-ASR-1.7B (MLX 8bit)"
Q="$ENGINE/models/qwen3-asr-1.7b-8bit"
QB="$MIRROR/mlx-community/Qwen3-ASR-1.7B-8bit/resolve/main"
for f in .gitattributes README.md chat_template.json config.json generation_config.json merges.txt model.safetensors.index.json preprocessor_config.json tokenizer_config.json vocab.json; do
  get "$QB/$f" "$Q/$f"
done
get_big "$QB/model.safetensors" "$Q/model.safetensors"

echo "== Whisper large-v3-turbo + processor"
W="$ENGINE/models/whisper-large-v3-turbo"
WB="$MIRROR/mlx-community/whisper-large-v3-turbo/resolve/main"
OB="$MIRROR/openai/whisper-large-v3-turbo/resolve/main"
get "$WB/config.json" "$W/config.json"
get_big "$WB/weights.safetensors" "$W/weights.safetensors"
for f in added_tokens.json generation_config.json merges.txt normalizer.json preprocessor_config.json special_tokens_map.json tokenizer.json tokenizer_config.json vocab.json; do
  get "$OB/$f" "$W/$f"
done

if [ "$WITH_FIRERED" = "1" ]; then
  echo "== FireRedASR2-AED (MLX)"
  F="$ENGINE/models/fireredasr2-aed-mlx"
  FB="$MIRROR/mlx-community/FireRedASR2-AED-mlx/resolve/main"
  for f in .gitattributes cmvn.json config.json dict.txt train_bpe1000.model; do
    get "$FB/$f" "$F/$f"
  done
  get_big "$FB/model.safetensors" "$F/model.safetensors"
fi

echo "完成。模型目录：$ENGINE/models"

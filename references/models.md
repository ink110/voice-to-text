# 模型与环境

## 已安装（2026-12-05）

| 模型 | 本地路径 | 大小 | 许可 | 中文标点 | 备注 |
| --- | --- | ---: | --- | --- | --- |
| Qwen3-ASR-1.7B（MLX 8bit） | `~/.claude/tools/asr/models/qwen3-asr-1.7b-8bit` | 2.3GB | Apache-2.0 | 有 | 默认；支持 `language`、`hotwords`、`system_prompt` |
| Whisper large-v3-turbo | `~/.claude/tools/asr/models/whisper-large-v3-turbo` | 1.5GB | MIT | 无 | 兜底；需补 OpenAI 的 processor 文件 |
| FireRedASR2-AED（MLX） | `~/.claude/tools/asr/models/fireredasr2-aed-mlx` | 4.3GB | Apache-2.0 | 无 | 对照用；标点需另配 FireRedPunc |

运行环境：`~/.claude/tools/asr/.venv`（Python 3.12 + mlx-audio + jieba + qrcode）。

## 调用方式

```bash
ASR=~/.claude/tools/asr
$ASR/.venv/bin/python $ASR/asr.py 音频.wav --model qwen --language zh
$ASR/.venv/bin/python $ASR/asr.py 音频.wav --model qwen --hotwords "张三,产品名"
$ASR/.venv/bin/python $ASR/ab_test.py --dir samples/user --models qwen,whisper
```

## 为什么默认 Qwen

- 中文公开基准 CER 约 3–5%，Whisper large-v3 约 10%；真实录音里 Whisper 更容易把专业术语和同音词写错。
- Qwen 原生输出全角标点和中文数字，适合直接成文；Whisper 输出半角逗号、整段无断句。
- Qwen 支持词表和上下文，能把「张山」纠正成「张三」。

## 加新模型

1. 下载 MLX/GGUF 权重到 `tools/asr/models/<name>/`。
2. 在 `asr.py` 的 `MODEL_PATHS` / `REPO_IDS` 加映射。
3. 在 `to_text.py` 的 `--model` choices 里加名字。
4. 用 `ab_test.py` 跑同一批样本，把结果写 `benchmarks.md`。

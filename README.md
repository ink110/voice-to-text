# voice-to-text

本地语音转文字 skill：音频 → 带标点的文字 →（可选）按口述规则整理成可直接使用的成文。

- **默认引擎**：Qwen3-ASR-1.7B（MLX，Apache-2.0），中文准确、自带标点、支持词表和上下文
- **兜底**：Whisper large-v3-turbo；**可选对照**：FireRedASR2-AED
- **输入**：wav / m4a / mp3 / aac / flac / ogg（自动转 16k 单声道）
- **输出**：纯文本、成文、JSON；支持批量与多模型 A/B
- **隐私**：音频只在本机处理，不上传

## 安装

要求：macOS Apple Silicon、Python 3.12、ffmpeg、Claude Code（润色功能需要 `claude` CLI）。

```bash
git clone https://github.com/ink110/voice-to-text.git
cd voice-to-text
./install.sh
```

`install.sh` 会：

1. 把引擎安装到 `~/.claude/tools/asr/`（可用 `VOICE_TO_TEXT_HOME` 覆盖）
2. 创建 Python venv 并安装 `requirements.txt`
3. 把本仓库软链到 `~/.claude/skills/voice-to-text`
4. 首次安装时生成 `hotwords.txt`（不会覆盖已有词表）

## 下载模型

```bash
./scripts/download_models.sh          # Qwen3-ASR + Whisper，约 4GB
./scripts/download_models.sh --firered # 额外下载 FireRedASR2，约 4.3GB
```

默认走 `hf-mirror.com`；也可以手动把模型放到 `~/.claude/tools/asr/models/`。

## 配置（可选）

```bash
mkdir -p ~/.config/voice-to-text
cp config.example.json ~/.config/voice-to-text/config.json
```

字段：

- `vault`：Obsidian 库根（用于读取「口述成文工作流」和自动词表）
- `rules`：规则文件路径；留空则用 `<vault>/01-notes/口述成文工作流.md`
- `claude`：Claude CLI 路径；留空自动查找

没有配置也能用，只是润色会使用内置的简化规则。

## 使用

```bash
# 纯转写
python3 scripts/to_text.py 音频.wav

# 转写 + 口述整理
python3 scripts/to_text.py 音频.m4a --refine

# 词表 / 上下文
python3 scripts/to_text.py 音频.wav --hotwords "张三,产品名" --context "项目排期"

# 批量
python3 scripts/to_text.py --dir ./recordings --refine --out ./out

# 多模型对比
python3 scripts/to_text.py 音频.wav --ab
```

作为 Claude skill 使用时，直接说「把这段录音转成文字/整理成文章」即可触发。

## 迭代

- 换模型：权重放 `~/.claude/tools/asr/models/`，改 `engine/asr.py` 的 `MODEL_PATHS`
- 词表：`~/.claude/tools/asr/hotwords.txt`；自动词表由 `engine/build_hotwords.py` 生成
- 规则：编辑知识库的 `01-notes/口述成文工作流.md`
- 回归：样本放 `samples/user/`，跑 `--ab`，结论更新 `references/benchmarks.md`

## License

MIT

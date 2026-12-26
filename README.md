[![Voice to Text · 本地语音转写](.github/cover.png)](https://ink110.github.io/ink110/#voice-to-text)

**[对照两份转写 ↗](https://ink110.github.io/ink110/#voice-to-text)**　·　[安装](#安装)　·　[用法](#使用)　·　[Ink 的全部作品](https://ink110.github.io/ink110/)

# Voice to Text

在 Apple Silicon Mac 上把录音转成文字。给每个项目指定一份专名词表，也可以让 Qwen 和 Whisper 听同一段录音，再对照结果。

*Transcribe audio locally on Apple Silicon and compare two models with the same project vocabulary.*

## 一段语音，两份结果

下表来自同一段合成测试音频，词表含 `Obsidian`。两次都保留了专名，断句不同。此例只演示如何比较输出。

| 模型 | 转写原文 |
| --- | --- |
| Qwen3-ASR | 今天讨论的是设计评审。先把笔记导入Obsidian。 |
| Whisper | 今天讨论的是设计评审,先把笔记导入Obsidian。 |

**隐私边界**　语音识别在本机进行。可选的 `--refine` 会将文字、上下文和整理规则交给本机配置的 Claude CLI，可能调用远程服务。只需要本地转写时省略该选项。

## 安装

要求：macOS Apple Silicon、Python 3.12、ffmpeg。可选润色需要 `claude` CLI。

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

把本项目的人名、产品名写在 UTF-8 词表里，每行一词。`--hotwords-file` 只在本次识别中替代默认手写词表，仍可叠加自动词表和 `--hotwords`。模型对词表的支持程度不同。A/B 模式也会接收语言、上下文和结果目录参数。

```bash
python3 scripts/to_text.py 音频.wav --ab --hotwords-file engine/hotwords.example.txt --out ./out
```

在 `out/` 下查看同一轮对比的 Markdown 和 JSON 报告。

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

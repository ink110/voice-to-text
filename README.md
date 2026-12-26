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

## 1.1 新增的原稿保护

把两份同名录音存到同一个目录，第一份保留为 `设计评审.txt`，第二份自动存成 `设计评审-2.txt`。已有文件不会被覆盖。批量处理中某份失败，后面的录音仍会继续。

**默认在本机识别。** 加上 `--refine` 才会调用 Claude CLI，可能联网。指定 `--out` 时先保存原稿，润色成功后再写同编号的 `.refined.md`。如果润色失败，原稿仍然可用。可[单独重试润色](references/pipeline.md#失败后继续)。

| 输入内容 | 本地识别 | 使用 Claude 润色时 |
| --- | --- | --- |
| 录音文件、手写和自动词表文件 | 使用 | 不传文件 |
| 转写文字、参考稿、整理规则 | 生成转写文字 | 传入 |
| 本次手动传入的 `--context` 和 `--hotwords` | 使用 | 传入 |

## 安装

适用于 Apple Silicon Mac，需安装 Python 3.12 和 ffmpeg。可选润色使用支持安全模式的 Claude CLI，本次实测版本为 2.1.282。

```bash
git clone https://github.com/ink110/voice-to-text.git
cd voice-to-text
./install.sh
```

安装脚本完成以下操作。

1. 把引擎安装到 `~/.claude/tools/asr/`（可用 `VOICE_TO_TEXT_HOME` 覆盖）
2. 创建 Python venv 并安装 `requirements.txt`
3. 把本仓库软链到 `~/.claude/skills/voice-to-text`
4. 首次安装时生成 `hotwords.txt`（不会覆盖已有词表）

## 下载模型

```bash
./scripts/download_models.sh          # Qwen3-ASR + Whisper，约 4GB
./scripts/download_models.sh --firered # 额外下载 FireRedASR2，约 4.3GB
```

默认从 `hf-mirror.com` 下载。也可将模型放在引擎目录的 `models/` 下。已有模型无需重新下载。

## 配置（可选）

```bash
mkdir -p ~/.config/voice-to-text
cp -n config.example.json ~/.config/voice-to-text/config.json
```

默认使用内置润色规则。若需自定义，在配置的 `rules` 中填写 Markdown 文件路径，规则写在首个 `text` 围栏代码块里。也可通过 `VOICE_TO_TEXT_RULES` 指定文件。`claude` 留空时自动查找 CLI。

**从旧版升级**　更新仓库后运行 `./install.sh` 同步引擎。若手工修改过引擎脚本，先备份。1.1 不再根据 `vault` 自动读取知识库中的润色规则，需要时请显式指定规则文件。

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
python3 scripts/to_text.py 音频.m4a --refine --out ./out

# 词表 / 上下文
python3 scripts/to_text.py 音频.wav --hotwords "张三,产品名" --context "项目排期"

# 批量
python3 scripts/to_text.py --dir ./recordings --out ./out --json

# 多模型对比
python3 scripts/to_text.py 音频.wav --ab
```

在 Claude Code 中可以直接说“把这两段录音转成文字，分别保存到文稿目录，只在本机处理”。如果需要用第二份文字交叉核对，请在允许使用 Claude 润色时同时加上 `--refine --alt-file "参考稿.txt"`。

普通转写可加 `--json` 查看每份文件的状态、原文和实际保存路径。对比模式单独生成 Markdown 和 JSON 报告，某个模型失败时仍保留成功的转写并返回非零退出码。

## 测试

以下测试只用 Python 标准库，无需模型、网络或私人录音。

```bash
python3 -B -m unittest discover -s scripts
```

更多细节见[处理说明](references/pipeline.md)和[历史测试记录](references/benchmarks.md)。

## License

MIT

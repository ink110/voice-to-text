<a href="https://ink110.github.io/ink110/#voice-to-text">
  <picture>
    <source media="(max-width: 640px)" srcset=".github/hero-mobile.jpg">
    <img src=".github/hero.jpg" width="100%" alt="Voice to Text · 一段录音，两份稿。Apple Silicon Mac 本地转写，可选 AI 润色。点击试听。">
  </picture>
</a>

<p align="center">
  <strong><a href="https://ink110.github.io/ink110/#voice-to-text">▶ 试听 5 秒</a></strong>　·　
  <a href="#安装">安装到 Mac</a>　·　
  <a href="#使用">用法</a>　·　
  <a href="#english">EN</a>
</p>

# Voice to Text

**在 Apple Silicon Mac 上离线把录音转成文字，原稿和整理稿分开保存。**

解决敏感访谈/评审不敢传云端、AI 润色误改关键数字或原话后无处核对的痛点：默认纯本机转写（Qwen3-ASR / Whisper），支持词表与双模型 A/B 对比；可选 Claude 整理时也不覆盖原稿。

`Apple Silicon Mac` · `纯本地离线转写` · `支持 M4A/WAV/MP3/MP4/MOV` · `Claude Code Skill / CLI`

## 评审完，下一步改什么？

<picture>
  <source media="(max-width: 640px)" srcset=".github/demo-mobile.png">
  <img src=".github/demo.png" width="100%" alt="11.6 秒设计评审实测。原稿以「嗯」开头，整理稿保留一千条数据和十七条有问题，单独写出「下一步，请保留原来的输入，只让用户修改出错的行。」">
</picture>

这段合成录音里，Qwen 在本机转写。Claude 按[这份规则](examples/review-rules.md)去掉了开头的「嗯」，把下一步单独写出来。「一千条」和「十七条」都保留了。

- **做用户访谈**　给项目准备一份人名和产品名词表。遇到听不准的词，让 Qwen 和 Whisper 分别听一遍。
- **整理一周的录音**　两份都叫「设计评审」也能放在同一目录。第二份自动加上 `-2`，原稿和整理稿用同一编号。
- **只想留下原话**　默认只做本地转写。指定输出目录后先存原稿，即使后续润色失败，也能打开原稿继续改。

## 安装

适用于 **Apple Silicon Mac**。准备好 Git、Python 3.12 和 ffmpeg，首次下载两个模型约 4 GB。只做本地转写无需 Claude 账号。

```bash
git clone https://github.com/ink110/voice-to-text.git
cd voice-to-text
./install.sh
./scripts/download_models.sh
```

安装后，在 Claude Code 里试试这句话。

> 用 Voice to Text 把「录音」文件夹里的访谈转成文字，每段单独保存到「文稿」。只在本机转写，告诉我哪些文件没成功。

<details>
<summary>已经安装过？查看升级方式和安装位置</summary>

在已有仓库目录运行 `git pull --ff-only`，再执行 `./install.sh`。已有模型无需重复下载。如果手动改过引擎脚本，请先备份。

安装器会在 `~/.claude/tools/asr/` 建立引擎和 Python 虚拟环境，保留已有的 `hotwords.txt`，并把仓库链接到 `~/.claude/skills/voice-to-text`。可用 `VOICE_TO_TEXT_HOME` 自定义引擎位置。请保留仓库目录。

1.1 不再根据 `vault` 自动读取知识库里的润色规则。需要自定义时请显式指定规则文件。

</details>

## 使用

### 先用公开样音试试

在仓库目录运行下面三行，下载[作品页里的合成样音](https://ink110.github.io/ink110/#voice-to-text)，看看两种模型怎么听写「Obsidian」。无需拿私人录音做测试。

```bash
demo=$(mktemp -d)
curl -fsSL https://ink110.github.io/ink110/assets/review.mp3 -o "$demo/review.mp3"
python3 scripts/to_text.py "$demo/review.mp3" --hotwords "Obsidian" --ab --out ./out
```

打开 `out` 里的 Markdown 报告，逐句对比结果。还有一份 JSON 便于批量核对。专名和标点可能随词表、模型及录音变化。

### 换成自己的录音

把命令中的文件名换成录音路径。支持 M4A、WAV、MP3，也能从 MP4 和 MOV 中提取声音。

```bash
# 只保存本地原稿
python3 scripts/to_text.py "设计评审.m4a" --out ./out

# 同时保留原稿和整理稿，需 Claude CLI，文字可能联网处理
VOICE_TO_TEXT_RULES=examples/review-rules.md python3 scripts/to_text.py "设计评审.m4a" --refine --out ./out

# 一次处理整个录音目录，逐份列出结果
python3 scripts/to_text.py --dir ./recordings --out ./out --json
```

某一份失败，其他录音仍会继续处理。可以[只重试润色](references/pipeline.md#失败后继续)，省去重新转写的时间。

## 哪些内容会离开电脑？

**本地转写**使用已下载的模型。**可选润色**通过 Claude CLI 处理文字，可能联网。涉及敏感内容时，省略 `--refine`，直接在终端运行本地转写命令。

| 内容 | 启用 Claude 润色时 |
| --- | --- |
| 原始音频、视频和本地词表文件 | 不发送这些文件 |
| 转写正文、整理规则、你提供的参考稿 | 发送文字，包括正文里出现的专名 |
| 手动填写的 `--context` 和 `--hotwords` | 一并发送 |

<details>
<summary>项目词表、上下文与第二份参考稿</summary>

[项目词表](engine/hotwords.example.txt)为 UTF-8 纯文本，每行一词。`--hotwords-file` 只在本次识别中替代默认手写词表，仍可叠加自动词表和 `--hotwords`。不同模型对词表的支持程度不同。

```bash
python3 scripts/to_text.py "访谈.wav" --hotwords-file "项目词表.txt" --context "项目排期" --out ./out
python3 scripts/to_text.py "访谈.wav" --refine --alt-file "参考稿.txt" --out ./out
```

</details>

<details>
<summary>模型下载、可选配置与离线测试</summary>

### 下载模型

默认从 `hf-mirror.com` 下载 Qwen3-ASR 和 Whisper。可设置 `HF_ENDPOINT` 更换来源，或自行将模型放入引擎目录的 `models/`。运行 `./scripts/download_models.sh --firered` 可额外下载 FireRedASR2，约 4.3 GB。

### 配置

可选润色需已登录且支持安全模式的 Claude CLI，实测版本为 2.1.282。

```bash
mkdir -p ~/.config/voice-to-text
cp -n config.example.json ~/.config/voice-to-text/config.json
```

默认使用内置规则。在 `rules` 中填写 Markdown 文件路径，规则写在第一个 `text` 围栏代码块中，也可以设置 `VOICE_TO_TEXT_RULES`。`claude` 留空时自动查找 CLI。

### 测试

```bash
python3 -B -m unittest discover -s scripts
```

测试只使用 Python 标准库。详见[处理说明](references/pipeline.md)、[历史测试记录](references/benchmarks.md)和[版本记录](CHANGELOG.md)。

</details>

## English

Voice to Text transcribes recordings locally on Apple Silicon Macs. Use it in Claude Code or from the command line. [Try the audio demo](https://ink110.github.io/ink110/#voice-to-text) or [install the models](#安装). Optional Claude editing sends text for processing and keeps the original transcript in a separate file when you use `--out`.

[MIT License](LICENSE) · [Ink 的全部作品](https://ink110.github.io/ink110/)

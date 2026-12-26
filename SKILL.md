---
name: voice-to-text
description: 把本地录音或视频中的语音转成文字，支持中文口述整理、项目专名词表、参考稿核对和 Qwen 与 Whisper 对比。用于录音转文字、听写稿、批量转写或比较识别效果。调试麦克风、设置实时输入法或制作带截图的讲座笔记时不使用。
metadata:
  version: "1.1.0"
---

# Voice to Text · 本地录音转写

根据用户需要交付原稿、润色稿或模型对比报告。保留用户指定的语言、数字、人名和原始时间表述。不要编造原文没有的内容。

## 选择处理方式

- **只要文字或要求离线**。默认用本地 Qwen。需要英文或指定模型时可加 `--model whisper --language en`。没装模型时说明缺项，不自动改用在线服务。
- **整理口述或合并两份转写**。先确认用户允许 Claude CLI 处理转写文字，可能联网。说明还会传入整理规则及本次提供的参考稿、上下文和 `--hotwords`。已明确允许时直接使用 `--refine`。用户未授权时先完成本地转写。脚本不会把音频或本地词表文件交给润色服务。
- **比较模型**。用 `--ab` 对比同一份录音的 Qwen 和 Whisper 输出。核对实际差异。没有人工校对的参考文字时，不报告字错率或断言哪个模型更准。

## 执行

在本技能目录运行。替换为实际路径，换目录前将用户提供的相对路径转成绝对路径。用户只要文字时可省略 `--out`。需要保存、批量处理或润色时，优先指定输出目录，保留原稿。

```bash
python3 scripts/to_text.py "录音.m4a" --out "文稿" --json
python3 scripts/to_text.py --dir "录音目录" --hotwords-file "项目词表.txt" --out "文稿" --json
python3 scripts/to_text.py "录音.wav" --refine --alt-file "参考稿.txt" --out "文稿" --json
python3 scripts/to_text.py "录音.wav" --ab --out "对比报告"
```

- 手写词表为 UTF-8，每行一词。`--hotwords-file` 仅用于本地识别。单独指定的 `--hotwords` 和 `--context` 在润色时也会传给 Claude。
- 批量核对参考稿时，`--alt-file` 指向按录音同名存放 .txt 或 .md 的目录。不同来源的同名录音需要分别指定参考稿。遇到矛盾先核对原稿，无法确定的专名标待核对。
- 普通转写支持 WAV、M4A、MP3、AAC、FLAC、OGG、MP4 和 MOV。SILK 需先解码。默认不做说话人分离。

## 核对交付

检查退出码和每份结果的 `status`。有失败时仍要交付其他成功项。文件名可能自动编号，使用实际的 `raw_path` 和 `refined_path`。路径为空时不要声称已保存。

| 状态 | 需要告知用户的结果 |
| --- | --- |
| `ok` | 返回文字或文件位置。对成稿抽查数字、时间和专名。 |
| `refine_failed` | 转写完成，润色失败。交付原稿和失败原因，可用原稿重试。 |
| `transcription_failed` | 指出哪份录音未完成及原因。 |
| `save_failed` | 明确哪些文件未保存，保留仍可用的文字。 |

对比模式单独生成 Markdown 和 JSON 报告。核对每个模型是否成功，缺模型时只描述实际得到的结果。重试和配置见 [处理说明](references/pipeline.md)，安装与示例见 [README](README.md)。

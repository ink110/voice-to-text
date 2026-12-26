---
name: voice-to-text
description: 把音频/录音转成可直接使用的文字（中文优先）。当用户说「语音转文字」「音频转文字」「转写」「听写」「把这段录音整理成文字」「口述成文」「录音转笔记」，或给出 wav/m4a/mp3/silk 文件要求转文字、比较识别效果时使用。支持本地 Qwen3-ASR（默认）、Whisper 兜底、双稿合并、按口述成文规则润色，以及多模型字错率对比。Make sure to use this skill whenever audio transcription, dictation cleanup, or ASR comparison is involved, even if the user doesn't explicitly say "ASR" or "transcribe".
version: 1.0.0
---

# voice-to-text · 语音转文本

把一段音频变成可直接用的文字：默认本地 Qwen3-ASR，带词表和上下文；需要时再走「口述成文」规则润色。底层引擎在 `~/.claude/tools/asr/`，这个 skill 是统一入口。

## 快速开始

```bash
# 单文件
python3 ~/.claude/skills/voice-to-text/scripts/to_text.py 音频.wav

# 转写 + 润色（输出成文）
python3 ~/.claude/skills/voice-to-text/scripts/to_text.py 音频.m4a --refine

# 用项目词表替代默认手写词表（UTF-8，每行一词），不改写原词表
python3 ~/.claude/skills/voice-to-text/scripts/to_text.py 音频.wav --hotwords-file 项目词表.txt

# 指定词表/上下文
python3 ~/.claude/skills/voice-to-text/scripts/to_text.py 音频.wav \
  --hotwords "张三,产品名,项目名" --context "项目排期讨论"

# 整目录批量，并写成 md
python3 ~/.claude/skills/voice-to-text/scripts/to_text.py --dir ./recordings --refine --out ./out

# 多模型 A/B（qwen / whisper / firered）
python3 ~/.claude/skills/voice-to-text/scripts/to_text.py 音频.wav --ab
```

单文件默认输出纯文本。`--json` 返回一个数组，含 file、text、refined、model、seconds。m4a/mp3/aac 会自动转成 16k 单声道 wav；`.silk` 请走微信入口的 `silk2wav`。

## 什么时候用哪个模式

- **只要文字**：默认模式。适合记笔记、转字幕、要原文。
- **要能直接发出去**：加 `--refine`。会去掉口头禅、改口只留最后一次、执行「另起一段/列表」等口述命令，并按词表纠正同音字。
- **有两份转写**：加 `--alt-file 微信转写.txt`（或 `--alt "文本"`），先交叉核对再整理，冲突时按词表选一个。
- **想知道哪个模型好**：`--ab`，报告写到 `~/.claude/tools/asr/out/`。

## 模型选择

| 模型 | 何时用 |
| --- | --- |
| `qwen`（默认） | 中文、有标点、要人名数字准确；长音频单次可到 20 分钟 |
| `whisper` | 只要速度、或英文素材；中文无标点，同音字错多 |
| `firered` | 追求极限准确率且能接受无标点（需另配 FireRedPunc）；通常不用 |

## 关键规则

- **不编造**：润色只改表达，不添加原文没有的事实、数字、观点。
- **专有名词优先**：人名/产品名按 `~/.claude/tools/asr/hotwords.txt` 和自动词表校正；两份转写冲突时只选一个，禁止用「/」并列。
- **数字与时间保持原样**：不要擅自换算（「三万五」不要改成「3.5 万」，除非用户要求）。
- **长音频**：Qwen 17 分钟约 45 秒；超过 20 分钟会分块，结果按块拼接。
- **子会话隔离**：调用 `claude -p` 润色前必须清掉所有 `CLAUDE*` 环境变量，否则会继承父会话上下文，出现串台。
- **隐私**：音频只在本地处理；除非用户要求，不长期保留。

## 迭代升级

这个 skill 刻意做薄，升级点在底层工具，改完不用动 SKILL.md：

- **换/加模型**：把权重放到 `~/.claude/tools/asr/models/`，更新 `asr.py` 的 `MODEL_PATHS`。
- **改词表**：手动词表 `tools/asr/hotwords.txt`；自动词表由 `build_hotwords.py` 每天 04:17 重建。
- **改润色规则**：编辑知识库 `01-notes/口述成文工作流.md`，微信入口和本 skill 共用同一份规则。
- **回归测试**：把样本放进 `tools/asr/samples/user/`，跑 `to_text.py <file> --ab`，把结论写进 `references/benchmarks.md`。
- **评估触发**：`evals/evals.json` 里是 3 条真实提示，改完 description 或流程后重跑。

## 参考文件

- `references/models.md` — 模型体积、速度、许可、Mac 调用方式
- `references/pipeline.md` — 双稿合并、润色、会话隔离、与微信入口的关系
- `references/benchmarks.md` — 2026-12-05 真实音频结果与复跑方法

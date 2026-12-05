# 基准测试（2026-12-05）

## 样本

| 文件 | 时长 | 内容 | 位置 |
| --- | --- | --- | --- |
| `income_1m.wav` | 57s | 英文演讲 | `tools/asr/samples/user/` |
| `proj_req_5m.wav` | 5m34s | 中文演讲录音 | 同上 |
| `ai_agent_17m.wav` | 16m46s | 中文分享 | 同上 |

## 结果

| 模型 | 57s | 5m34s | 16m46s | 中文标点 | 结论 |
| --- | ---: | ---: | ---: | --- | --- |
| Qwen3-ASR-1.7B | 1.08s | 10.52s | 44.95s | 有 | 默认 |
| Whisper turbo | 0.49s | 5.00s | 13.67s | 无 | 快 2–4×，但同音字错多 |
| FireRedASR2 | 4.51s | 44.73s | 未跑 | 无 | 不默认 |

典型错例：Whisper 会把专业术语和同音字写错（例如「歧义」→「起义」），并且整段没有标点；Qwen 保留标点，专业词更接近原词。

端到端：Qwen 转写 + 润色，把 5m34s 中文录音变成 1271 字结构化成文。

## 复跑

```bash
ASR=~/.claude/tools/asr
$ASR/.venv/bin/python $ASR/ab_test.py --dir $ASR/samples/user \
  --models qwen,whisper --include-builtin
```

报告在 `tools/asr/out/ab-*.md`。换模型、改词表、改润色规则后都跑一遍，更新本文件。

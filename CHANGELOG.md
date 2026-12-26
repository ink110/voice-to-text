# Changelog

## v1.1.0 — 2026-12-26

- 原稿和润色稿按同一编号另存，保留已有文件。批量任务逐份报告成功与失败。
- 润色失败时明确报错，保留原稿。合并参考稿时需显式启用 `--refine`。
- Claude CLI 在独立的临时目录中处理文字，关闭工具调用和会话持久化。不再自动读取知识库规则或把本地词表传给 Claude。
- 对比报告列出模型加载失败和空结果，保留成功的转写。

## v1.0.0 — 2026-12-05

- Initial release.
- Qwen3-ASR-1.7B default, Whisper fallback, FireRed optional.
- `to_text.py`: single/batch/m4a conversion/refine/A-B.
- `refine.py`: dictation cleanup with hotwords and dual-transcript merge.
- `build_hotwords.py`: auto vocabulary from an Obsidian vault.

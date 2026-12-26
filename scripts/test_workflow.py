"""Offline tests. No model, account, recording or external service is required."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import refine
import to_text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "engine"))
import ab_test


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "文稿"
        self.out.mkdir()
        self.err = StringIO()
        stack = ExitStack()
        self.addCleanup(stack.close)
        for p in (
            patch.dict(os.environ, {"VOICE_TO_TEXT_RULES": "", "CLAUDE_SESSION_ID": "private"}),
            patch.object(refine, "CONFIG_PATH", self.root / "config.json"),
            patch.object(to_text, "to_wav", side_effect=lambda path, tmp: path),
            patch.object(to_text, "transcribe", side_effect=lambda path, args: {"text": "原稿 " + path}),
            patch("subprocess.run"),
            redirect_stderr(self.err),
        ):
            stack.enter_context(p)
        self.run_cli = subprocess.run
        self.run_cli.return_value = subprocess.CompletedProcess(
            [], 0, json.dumps({"subtype": "success", "is_error": False, "result": "完成稿"}))

    def invoke(self, *args):
        out = StringIO()
        with redirect_stdout(out), patch.object(sys, "argv", [
            "to_text.py", *args, "--json", "--out", str(self.out)
        ]):
            code = to_text.main()
        return code, json.loads(out.getvalue())

    def test_same_names_and_reruns(self):
        (self.out / "会议.txt").write_text("用户修改")
        (self.out / "会议-2.refined.md").write_text("旧稿")
        code, rows = self.invoke("a/会议.wav", "b/会议.m4a", "--refine")
        self.assertEqual(code, 0)
        self.assertEqual([Path(r["raw_path"]).name for r in rows], ["会议-3.txt", "会议-4.txt"])
        for n, r in enumerate(rows, 3):
            self.assertEqual(Path(r["raw_path"]).read_text().strip(), "原稿 " + r["file"])
            self.assertEqual(Path(r["refined_path"]).name, f"会议-{n}.refined.md")
        self.assertEqual((self.out / "会议.txt").read_text(), "用户修改")
        self.assertEqual((self.out / "会议-2.refined.md").read_text(), "旧稿")
        self.assertTrue(self.invoke("a/会议.wav")[1][0]["raw_path"].endswith("会议-5.txt"))

    def test_concurrent_saves(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            files = list(pool.map(lambda n: to_text.save_raw(self.out, "录音", str(n))[0], range(8)))
        self.assertEqual(len(set(files)), 8)
        self.assertEqual([p.read_text().strip() for p in files], list(map(str, range(8))))

    def test_dangling_link(self):
        target = self.root / "unrelated"
        (self.out / "录音.txt").symlink_to(target)
        code, rows = self.invoke("录音.mp3")
        self.assertEqual(code, 0)
        self.assertFalse(target.exists())
        self.assertTrue(rows[0]["raw_path"].endswith("录音-2.txt"))

    def test_local_only_and_no_reference_without_opt_in(self):
        code, rows = self.invoke("a.wav")
        self.assertEqual(code, 0)
        self.assertEqual(rows[0]["refined"], "")
        with self.assertRaises(SystemExit):
            self.invoke("a.wav", "--alt", "未授权")
        self.run_cli.assert_not_called()

    def test_early_failure_preserves_later_results(self):
        to_text.transcribe.side_effect = [to_text.TranscriptionError("损坏"), {"text": "后续录音"}]
        code, rows = self.invoke("坏.wav", "好.wav")
        self.assertEqual(code, 1)
        self.assertEqual([r["status"] for r in rows], ["transcription_failed", "ok"])
        self.assertFalse((self.out / "坏.txt").exists())
        self.assertEqual((self.out / "好.txt").read_text().strip(), "后续录音")

    def test_empty_transcript(self):
        to_text.transcribe.side_effect = [{"text": "  "}]
        code, rows = self.invoke("empty.wav", "--refine")
        self.assertEqual(code, 1)
        self.assertEqual(rows[0]["status"], "transcription_failed")
        self.run_cli.assert_not_called()
        self.assertEqual(list(self.out.iterdir()), [])

    def test_refinement_failure_keeps_only_raw(self):
        for i, failure in enumerate([
            FileNotFoundError(), subprocess.TimeoutExpired("cli", 300),
            subprocess.CompletedProcess([], 1, "不可输出的服务响应"),
            subprocess.CompletedProcess([], 0, "not-json"),
            subprocess.CompletedProcess([], 0, '{"is_error":true,"result":"故障"}'),
            subprocess.CompletedProcess([], 0, '{"is_error":false,"subtype":"success","result":" "}'),
        ]):
            with self.subTest(i=i):
                self.run_cli.side_effect = [failure]
                code, rows = self.invoke(f"{i}.wav", "--refine", "--alt", "参考稿")
                row = rows[0]
                self.assertEqual((code, row["status"]), (1, "refine_failed"))
                self.assertEqual((row["refined"], row["refined_path"]), ("", None))
                self.assertNotIn("参考稿", row["text"])
                self.assertTrue(Path(row["raw_path"]).exists())
        self.assertEqual(list(self.out.glob("*.md")), [])
        self.assertNotIn("不可输出的服务响应", self.err.getvalue())

    def test_draft_created_during_refinement(self):
        draft = self.out / "a.refined.md"
        def concurrent_save(*args, **kwargs):
            self.assertTrue((self.out / "a.txt").exists())
            draft.write_text("别的程序刚写的内容")
            return "新稿"
        with patch.object(to_text, "refine_text", side_effect=concurrent_save):
            code, rows = self.invoke("a.wav", "--refine")
        self.assertEqual((code, rows[0]["status"]), (1, "save_failed"))
        self.assertIsNone(rows[0]["refined_path"])
        self.assertEqual(draft.read_text(), "别的程序刚写的内容")

    def test_missing_reference_is_not_replaced_with_own_output(self):
        code, rows = self.invoke("a.wav", "--refine", "--alt-file", str(self.out))
        self.assertEqual((code, rows[0]["status"]), (1, "refine_failed"))
        self.assertTrue((self.out / "a.txt").exists())
        self.run_cli.assert_not_called()

    def test_reject_ambiguous_reference(self):
        for alt in (["--alt", "同一稿"], ["--alt-file", str(self.root)]):
            with self.assertRaises(SystemExit):
                self.invoke("a/one.wav", "b/one.wav", "--refine", *alt)
        self.run_cli.assert_not_called()

    def test_prompt_scope_and_isolation(self):
        terms = self.root / "terms.txt"
        terms.write_text("仅供本地识别的私有词")
        folder = self.root / "01-notes"
        folder.mkdir()
        (folder / "口述成文工作流.md").write_text("```text\n未选择的内容\n```")
        refine.CONFIG_PATH.write_text(json.dumps({"vault": str(self.root)}))
        code, rows = self.invoke("xyz.wav", "--refine", "--hotwords-file", str(terms),
                                 "--context", "设计评审", "--alt", "对照文字")
        self.assertEqual(code, 0)
        self.assertEqual(rows[0]["refined"], "完成稿")
        cmd = self.run_cli.call_args.args[0]
        opts = self.run_cli.call_args.kwargs
        self.assertNotIn("bypassPermissions", cmd)
        self.assertEqual(cmd[cmd.index("--tools")+1], "")
        for flag in ("--strict-mcp-config", "--safe-mode", "--no-session-persistence"):
            self.assertIn(flag, cmd)
        self.assertNotIn("CLAUDE_SESSION_ID", opts["env"])
        self.assertFalse(Path(opts["cwd"]).exists())
        for item in ("设计评审", "对照文字", "原稿 xyz.wav"):
            self.assertIn(item, opts["input"])
            self.assertNotIn(item, " ".join(cmd))
        for item in ("仅供本地识别的私有词", "未选择的内容"):
            self.assertNotIn(item, opts["input"])

    def test_explicit_rules_only_pass_selected_block(self):
        rules = self.root / "rules.md"
        rules.write_text("无关资料\n```text\n按主题分段\n```")
        refine.CONFIG_PATH.write_text(json.dumps({"rules": str(rules)}))
        self.invoke("a.wav", "--refine")
        prompt = self.run_cli.call_args.kwargs["input"]
        self.assertIn("按主题分段", prompt)
        self.assertNotIn("无关资料", prompt)

    def test_refine_standalone_failure(self):
        self.run_cli.side_effect = FileNotFoundError()
        out = StringIO()
        with patch.object(sys, "argv", ["refine.py", "--json"]), \
                patch.object(sys, "stdin", StringIO("样稿")), redirect_stdout(out):
            self.assertEqual(refine.main(), 1)
        response = json.loads(out.getvalue())
        self.assertFalse(response["ok"])
        self.assertEqual(response["text"], "")

    def test_missing_rules_stop_before_service_call(self):
        refine.CONFIG_PATH.write_text(json.dumps({"rules": str(self.root / "missing.md")}))
        code, rows = self.invoke("a.wav", "--refine")
        self.assertEqual((code, rows[0]["status"]), (1, "refine_failed"))
        self.assertTrue(Path(rows[0]["raw_path"]).exists())
        self.run_cli.assert_not_called()

    def test_distinct_references_are_matched_by_name(self):
        (self.root / "a.txt").write_text("甲稿")
        (self.root / "b.md").write_text("乙稿")
        code, rows = self.invoke("b.m4a", "a.wav", "--refine", "--alt-file", str(self.root))
        self.assertEqual(code, 0)
        self.assertEqual(len(rows), 2)
        first, second = [call.kwargs["input"] for call in self.run_cli.call_args_list]
        self.assertIn("乙稿", first)
        self.assertNotIn("甲稿", first)
        self.assertIn("甲稿", second)
        self.assertNotIn("乙稿", second)

    def test_model_failure_is_visible(self):
        (self.root / "a.txt").write_text("人工参考文字")
        with patch.object(ab_test, "load_model", side_effect=[object(), ValueError("模型缺失")]), \
                patch.object(ab_test, "transcribe", return_value=SimpleNamespace(text="成功")), \
                patch.object(sys, "argv", ["ab_test.py", "a.wav", "--ref-dir", str(self.root), "--out-dir", str(self.out)]), \
                redirect_stdout(StringIO()):
            self.assertEqual(ab_test.main(), 1)
        rows = json.loads(next(self.out.glob("*.json")).read_text())["rows"]
        self.assertEqual([r["model"] for r in rows], ["qwen", "whisper"])
        self.assertTrue(rows[1]["error"])
        self.assertIsNone(rows[1]["cer"])
        self.assertIsNotNone(rows[0]["cer"])
        self.assertIn("失败 1 项", next(self.out.glob("*.md")).read_text())


if __name__ == "__main__":
    unittest.main()

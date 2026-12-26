import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import to_text


class Vocabulary(unittest.TestCase):
    def test_comparison(self):
        terms = str(Path(__file__).parents[1] / "engine" / "hotwords.example.txt")
        with patch.object(sys, "argv", ["cli", "sample.wav", "--ab", "--hotwords-file", terms,
                                        "--language", "en", "--hotwords", "INK", "--out", "report"]), \
             patch("to_text.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "OK"
            to_text.main()
            cmd = run.call_args.args[0]
            for key, value in [("--language", "en"), ("--hotwords-file", terms),
                               ("--hotwords", "INK"), ("--out-dir", "report")]:
                self.assertEqual(cmd[cmd.index(key)+1], value)

    def test_missing(self):
        with patch.object(sys, "argv", ["cli", "sample.wav", "--hotwords-file", "no-such-file"]), \
             patch("sys.stderr"), patch("to_text.subprocess.run") as run:
            with self.assertRaises(SystemExit):
                to_text.main()
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()

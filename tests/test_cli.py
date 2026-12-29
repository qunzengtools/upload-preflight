import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from upload_preflight.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def run(argv):
    out, err = StringIO(), StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def test_check_example_passes(self):
        code, out, _ = run([
            "check",
            "--title", "How I Plan a Week of Videos in 30 Minutes",
            "--description", str(EXAMPLES / "description.txt"),
            "--subtitles", str(EXAMPLES / "subtitles.srt"),
            "--tags", str(EXAMPLES / "tags.txt"),
        ])
        self.assertEqual(code, 0, out)
        self.assertIn("Ready to upload", out)

    def test_check_json_and_failure_exit_code(self):
        code, out, _ = run(["check", "--title", "x" * 101, "--json"])
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out)["ok"])

    def test_chapters_from_subtitles(self):
        code, out, _ = run(["chapters", "--from-subtitles",
                            str(EXAMPLES / "subtitles.srt")])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("00:00 "))

    def test_fix_subtitles_and_pack_and_init(self):
        with tempfile.TemporaryDirectory() as tmp:
            fixed = Path(tmp) / "fixed.vtt"
            code, _, _ = run(["fix-subtitles", str(EXAMPLES / "subtitles.srt"),
                              "-o", str(fixed)])
            self.assertEqual(code, 0)
            self.assertTrue(fixed.read_text().startswith("WEBVTT"))

            pack = Path(tmp) / "pack"
            code, _, _ = run([
                "pack", "--title", "How I Plan a Week of Videos",
                "--summary", str(EXAMPLES / "summary.txt"),
                "--subtitles", str(EXAMPLES / "subtitles.srt"),
                "--links", str(EXAMPLES / "links.txt"),
                "--hashtags", "CreatorTips, VideoPlanning",
                "--outdir", str(pack),
            ])
            self.assertEqual(code, 0)
            for name in ("description.txt", "chapters.txt",
                         "pinned-comment.txt", "checklist.md", "report.md",
                         "subtitles.fixed.srt"):
                self.assertTrue((pack / name).exists(), name)
            self.assertIn("00:00", (pack / "description.txt").read_text())

            starter = Path(tmp) / "starter"
            code, _, _ = run(["init", str(starter)])
            self.assertEqual(code, 0)
            self.assertTrue((starter / "description.txt").exists())


if __name__ == "__main__":
    unittest.main()

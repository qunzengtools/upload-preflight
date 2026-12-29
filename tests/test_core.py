import struct
import tempfile
import unittest
from pathlib import Path

from upload_preflight.core import (
    Chapter,
    Cue,
    check_chapters,
    check_description,
    check_subtitles,
    check_tags,
    check_thumbnail,
    check_title,
    fix_chapters,
    fix_subtitles,
    generate_chapters,
    parse_chapters,
    parse_subtitles,
    render_subtitles,
)

SRT = """1
00:00:00,000 --> 00:00:03,000
Welcome to the video.

2
00:00:03,200 --> 00:00:06,000
Today we fix chapters and subtitles.
"""

VTT = """WEBVTT

00:00.000 --> 00:03.000
Welcome to the video.

00:03.200 --> 00:06.000
Today we fix chapters and subtitles.
"""


def codes(report):
    return {issue.code for issue in report.issues}


class SubtitleTests(unittest.TestCase):
    def test_parse_srt_and_vtt(self):
        self.assertEqual(len(parse_subtitles(SRT)), 2)
        cues = parse_subtitles(VTT)
        self.assertEqual(len(cues), 2)
        self.assertAlmostEqual(cues[1].start, 3.2)

    def test_round_trip_vtt(self):
        cues = parse_subtitles(SRT)
        self.assertEqual(len(parse_subtitles(render_subtitles(cues, "vtt"))), 2)

    def test_detects_overlap_and_fast_cue(self):
        cues = [Cue(0, 2, "Hello there, this is a fairly long opening line"),
                Cue(1, 1.4, "Overlapping flash")]
        found = codes(check_subtitles(cues))
        self.assertIn("subtitles.overlap", found)
        self.assertIn("subtitles.too_short", found)

    def test_fix_removes_overlap_and_wraps(self):
        cues = [Cue(0, 4, "This is a very long subtitle line that definitely "
                           "needs wrapping onto two shorter lines for phones"),
                Cue(3, 6, "Second cue overlaps the first one")]
        fixed = fix_subtitles(cues)
        self.assertNotIn("subtitles.overlap", codes(check_subtitles(fixed)))
        for cue in fixed:
            for line in cue.plain.splitlines():
                self.assertLessEqual(len(line), 42)

    def test_fix_cjk_without_spaces(self):
        cues = [Cue(0, 6, "这是一个没有空格的中文长字幕需要被正确地拆分到多行显示")]
        fixed = fix_subtitles(cues, max_line=10)
        self.assertTrue(all(len(line) <= 10
                            for cue in fixed for line in cue.plain.splitlines()))


class ChapterTests(unittest.TestCase):
    def test_parse_and_validate_good_chapters(self):
        chapters = parse_chapters(
            "Summary first.\n00:00 Intro\n01:20 Main part\n04:00 Wrap up\n")
        self.assertEqual(len(chapters), 3)
        self.assertTrue(check_chapters(chapters).ok)

    def test_first_chapter_must_be_zero(self):
        chapters = [Chapter(1, "Intro"), Chapter(60, "Main"), Chapter(120, "End")]
        self.assertIn("chapters.first_not_zero", codes(check_chapters(chapters)))

    def test_fix_merges_short_chapters(self):
        chapters = [Chapter(5, "Intro"), Chapter(11, "Real topic"),
                    Chapter(90, "Second"), Chapter(180, "Third")]
        fixed = fix_chapters(chapters)
        self.assertEqual(fixed[0].start, 0)
        self.assertTrue(check_chapters(fixed).ok)

    def test_generate_chapters_from_cues(self):
        cues = []
        for section in range(5):
            start = section * 120
            cues.append(Cue(start, start + 4, f"Section {section} begins here."))
            cues.append(Cue(start + 30, start + 34, "More detail in this section."))
            cues.append(Cue(start + 90, start + 94, "Wrapping this section up."))
        chapters = generate_chapters(cues)
        self.assertGreaterEqual(len(chapters), 3)
        self.assertEqual(chapters[0].start, 0)
        self.assertTrue(check_chapters(chapters).ok)

    def test_generate_rejects_too_short_video(self):
        with self.assertRaises(ValueError):
            generate_chapters([Cue(0, 20, "Too short.")])


class MetadataTests(unittest.TestCase):
    def test_title_limits(self):
        self.assertIn("title.too_long", codes(check_title("x" * 101)))
        self.assertIn("title.invalid_chars", codes(check_title("A < B")))
        self.assertTrue(check_title("How I Plan a Week of Videos").ok)

    def test_hashtag_spam_is_an_error(self):
        description = "Summary.\n" + " ".join(f"#tag{i}" for i in range(61))
        self.assertIn("description.hashtag_spam",
                      codes(check_description(description)))

    def test_disclosure_warning(self):
        description = "Buy it here, this is an affiliate link: https://example.com"
        self.assertIn("description.disclosure",
                      codes(check_description(description)))
        disclosed = "Disclosure: affiliate links below.\n" + description
        self.assertNotIn("description.disclosure",
                         codes(check_description(disclosed)))

    def test_tags_total_limit(self):
        self.assertIn("tags.too_long", codes(check_tags(["x" * 501])))


class ThumbnailTests(unittest.TestCase):
    def _png(self, width, height):
        header = b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + \
            struct.pack(">II", width, height)
        tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
        tmp.write(header)
        tmp.close()
        return Path(tmp.name)

    def test_good_thumbnail(self):
        report = check_thumbnail(self._png(1920, 1080))
        self.assertTrue(report.ok)
        self.assertEqual(report.stats["thumbnail"], "PNG 1920x1080")

    def test_wrong_aspect_warns(self):
        report = check_thumbnail(self._png(1000, 1000))
        self.assertIn("thumbnail.aspect", codes(report))


if __name__ == "__main__":
    unittest.main()

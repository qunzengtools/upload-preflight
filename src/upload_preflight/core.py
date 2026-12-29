"""Core checks for upload-preflight.

Everything in this module works on files the creator already owns:
a draft title/description, their own subtitle file, and their own
thumbnail.  It never contacts YouTube, scrapes a page, downloads a
video, or automates engagement.
"""

from __future__ import annotations

import math
import re
import struct
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterable, Sequence

# --- YouTube limits / rules (see docs/COMPLIANCE.md for sources) ----------
TITLE_LIMIT = 100
DESCRIPTION_LIMIT = 5_000
TAGS_TOTAL_LIMIT = 500
HASHTAG_IGNORE_LIMIT = 60
CHAPTER_MIN_SECONDS = 10.0
CHAPTER_MIN_COUNT = 3
THUMBNAIL_MAX_BYTES = 50 * 1024 * 1024  # desktop upload limit
THUMBNAIL_MIN_WIDTH = 640
THUMBNAIL_RECOMMENDED = (3840, 2160)

# --- Readability defaults (widely used captioning practice, configurable) -
DEFAULT_MAX_CPS = 20.0          # characters per second
DEFAULT_MAX_LINE = 42           # characters per subtitle line
DEFAULT_MAX_LINES = 2
DEFAULT_MIN_CUE_SECONDS = 0.8
DEFAULT_MAX_CUE_SECONDS = 7.0

_TAG_RE = re.compile(r"<[^>]+>")
_TIMING_RE = re.compile(
    r"(?P<start>\d{1,2}:\d{2}(?::\d{2})?[,.]\d{1,3})\s*-->\s*"
    r"(?P<end>\d{1,2}:\d{2}(?::\d{2})?[,.]\d{1,3})"
)
_CHAPTER_RE = re.compile(
    r"^\s*(?:[-*•]\s*)?(?P<time>(?:\d{1,2}:)?\d{1,2}:\d{2})\s*[-–—:|]?\s+(?P<title>.+?)\s*$"
)
_HASHTAG_RE = re.compile(r"#([\w\u4e00-\u9fff]+)", re.UNICODE)
_URL_RE = re.compile(r"https?://[^\s)>\]]+")

RISKY_PROMISES = (
    "you won't believe", "you wont believe", "shocking truth",
    "guaranteed money", "get rich quick", "100% free money",
    "震惊", "不看后悔", "百分百赚钱", "保证赚钱", "一夜暴富",
)
COMMERCIAL_HINTS = (
    "affiliate", "sponsored", "sponsor", "commission", "promo code",
    "discount code", "赞助", "推广链接", "联盟链接", "优惠码", "返佣",
)
DISCLOSURE_HINTS = (
    "disclosure", "paid promotion", "sponsored by", "advertisement",
    "广告", "赞助声明", "包含推广", "付费推广", "利益相关",
)


@dataclass
class Issue:
    level: str  # "error" | "warning" | "info"
    code: str
    message: str
    hint: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Cue:
    start: float
    end: float
    text: str

    @property
    def duration(self) -> float:
        return self.end - self.start

    @property
    def plain(self) -> str:
        return clean_text(self.text)

    @property
    def cps(self) -> float:
        if self.duration <= 0:
            return math.inf
        return len(self.plain.replace("\n", "")) / self.duration


@dataclass
class Chapter:
    start: float
    title: str


@dataclass
class Report:
    issues: list[Issue] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    def add(self, level: str, code: str, message: str, hint: str = "") -> None:
        self.issues.append(Issue(level, code, message, hint))

    def extend(self, other: "Report") -> None:
        self.issues.extend(other.issues)
        self.stats.update(other.stats)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "error_count": len(self.errors),
            "warning_count": len(self.warnings),
            "stats": self.stats,
            "issues": [i.to_dict() for i in self.issues],
        }

    def to_markdown(self, title: str = "upload-preflight report") -> str:
        icon = {"error": "❌", "warning": "⚠️", "info": "ℹ️"}
        lines = [f"# {title}", ""]
        verdict = "Ready to upload ✅" if self.ok else "Fix the errors below before uploading ❌"
        lines += [f"**{verdict}**  ", f"Errors: {len(self.errors)} · Warnings: {len(self.warnings)}", ""]
        if self.stats:
            lines += ["## Summary", ""]
            for key, value in self.stats.items():
                lines.append(f"- **{key}**: {value}")
            lines.append("")
        if self.issues:
            lines += ["## Findings", ""]
            for issue in self.issues:
                lines.append(f"- {icon.get(issue.level, '•')} `{issue.code}` {issue.message}")
                if issue.hint:
                    lines.append(f"  - Fix: {issue.hint}")
            lines.append("")
        else:
            lines += ["No issues found. 🎉", ""]
        lines.append("_Generated locally by upload-preflight. Always review the final "
                     "title, description and chapters yourself before publishing._")
        return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# Time helpers
# --------------------------------------------------------------------------

def parse_clock(value: str) -> float:
    """Parse 'MM:SS', 'HH:MM:SS', optionally with ,mmm / .mmm fractions."""
    value = value.strip().replace(",", ".")
    if "." in value:
        main, frac = value.split(".", 1)
        seconds = float("0." + (frac + "000")[:3])
    else:
        main, seconds = value, 0.0
    parts = [int(p) for p in main.split(":")]
    if len(parts) == 2:
        minutes, secs = parts
        hours = 0
    elif len(parts) == 3:
        hours, minutes, secs = parts
    else:
        raise ValueError(f"Invalid timestamp: {value!r}")
    return hours * 3600 + minutes * 60 + secs + seconds


def format_chapter_time(seconds: float) -> str:
    seconds = max(0, int(round(seconds)))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def _format_cue_time(seconds: float, *, vtt: bool) -> str:
    seconds = max(0.0, seconds)
    millis = int(round((seconds - int(seconds)) * 1000))
    whole = int(seconds)
    if millis == 1000:
        whole += 1
        millis = 0
    hours, rem = divmod(whole, 3600)
    minutes, secs = divmod(rem, 60)
    sep = "." if vtt else ","
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{sep}{millis:03d}"


def clean_text(text: str) -> str:
    text = _TAG_RE.sub("", text)
    text = re.sub(r"\{[^}]*\}", "", text)  # ASS-style override tags
    return "\n".join(line.strip() for line in text.strip().splitlines() if line.strip())


# --------------------------------------------------------------------------
# Subtitles (SRT / WebVTT)
# --------------------------------------------------------------------------

def parse_subtitles(text: str) -> list[Cue]:
    """Parse SRT or WebVTT content. Format is auto-detected."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    cues: list[Cue] = []
    blocks = re.split(r"\n\s*\n", text)
    for block in blocks:
        lines = [ln for ln in block.splitlines() if ln.strip() != ""]
        if not lines:
            continue
        if lines[0].startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            # A WEBVTT header block may still be followed by cues in the
            # same block only in malformed files; skip header lines.
            lines = [ln for ln in lines if not ln.startswith(("WEBVTT", "NOTE", "STYLE", "REGION"))]
            if not lines:
                continue
        timing_index = next((i for i, ln in enumerate(lines) if _TIMING_RE.search(ln)), None)
        if timing_index is None:
            continue
        match = _TIMING_RE.search(lines[timing_index])
        assert match is not None
        body = "\n".join(lines[timing_index + 1:]).strip()
        cues.append(Cue(parse_clock(match["start"]), parse_clock(match["end"]), body))
    return cues


def render_subtitles(cues: Sequence[Cue], fmt: str = "srt") -> str:
    fmt = fmt.lower()
    if fmt not in {"srt", "vtt"}:
        raise ValueError("fmt must be 'srt' or 'vtt'")
    out: list[str] = []
    if fmt == "vtt":
        out.append("WEBVTT\n")
    for index, cue in enumerate(cues, 1):
        if fmt == "srt":
            out.append(str(index))
        out.append(
            f"{_format_cue_time(cue.start, vtt=fmt == 'vtt')} --> "
            f"{_format_cue_time(cue.end, vtt=fmt == 'vtt')}"
        )
        out.append(clean_text(cue.text))
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def check_subtitles(
    cues: Sequence[Cue],
    *,
    max_cps: float = DEFAULT_MAX_CPS,
    max_line: int = DEFAULT_MAX_LINE,
    max_lines: int = DEFAULT_MAX_LINES,
) -> Report:
    report = Report()
    if not cues:
        report.add("error", "subtitles.empty", "No subtitle cues were found.",
                   "Export an .srt or .vtt file from your editor and try again.")
        return report

    fast = long_lines = many_lines = overlaps = too_short = too_long = empty = 0
    total_chars = 0
    for i, cue in enumerate(cues):
        plain = cue.plain
        total_chars += len(plain.replace("\n", ""))
        if not plain:
            empty += 1
        if cue.duration <= 0:
            report.add("error", "subtitles.bad_timing",
                       f"Cue {i + 1} ends at or before it starts "
                       f"({format_chapter_time(cue.start)}).")
        elif cue.duration < DEFAULT_MIN_CUE_SECONDS:
            too_short += 1
        elif cue.duration > DEFAULT_MAX_CUE_SECONDS:
            too_long += 1
        if cue.cps > max_cps:
            fast += 1
        lines = plain.splitlines() or [""]
        if len(lines) > max_lines:
            many_lines += 1
        if any(len(line) > max_line for line in lines):
            long_lines += 1
        if i and cue.start < cues[i - 1].end:
            overlaps += 1

    duration = max(c.end for c in cues)
    spoken = sum(max(0.0, c.duration) for c in cues)
    report.stats.update({
        "subtitle_cues": len(cues),
        "subtitle_coverage": f"{spoken / duration:.0%}" if duration else "0%",
        "last_cue_ends": format_chapter_time(duration),
        "avg_chars_per_second": round(total_chars / spoken, 1) if spoken else 0,
    })
    checks = [
        (empty, "error", "subtitles.empty_cues", "empty cue(s)",
         "Delete them or add the missing line."),
        (overlaps, "error", "subtitles.overlap", "cue(s) overlap the previous cue",
         "Run `upload-preflight fix-subtitles` to trim overlaps automatically."),
        (fast, "warning", "subtitles.too_fast",
         f"cue(s) are faster than {max_cps:g} characters/second — hard to read",
         "Split long cues or give them more time (fix-subtitles does this)."),
        (long_lines, "warning", "subtitles.long_line",
         f"cue(s) have a line longer than {max_line} characters",
         "Re-wrap to two shorter lines; fix-subtitles can do it for you."),
        (many_lines, "warning", "subtitles.many_lines",
         f"cue(s) use more than {max_lines} lines",
         "Two lines maximum keeps captions readable on phones."),
        (too_short, "warning", "subtitles.too_short",
         f"cue(s) show for under {DEFAULT_MIN_CUE_SECONDS}s (they flash past)",
         "Extend them into the following pause where possible."),
        (too_long, "info", "subtitles.too_long",
         f"cue(s) stay on screen over {DEFAULT_MAX_CUE_SECONDS:g}s",
         "Consider splitting; long static captions feel stale."),
    ]
    for count, level, code, label, hint in checks:
        if count:
            report.add(level, code, f"{count} {label}.", hint)
    return report


def _wrap(text: str, max_line: int) -> list[str]:
    """Wrap one cue's text. Handles space-separated and CJK text."""
    text = " ".join(clean_text(text).split())
    if len(text) <= max_line:
        return [text] if text else []
    if " " not in text:  # CJK / no spaces: hard-wrap by character
        return [text[i:i + max_line] for i in range(0, len(text), max_line)]
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_line or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _split_cue(cue: Cue, max_line: int, max_lines: int) -> list[Cue]:
    """Split an over-long cue into sequential cues, time shared by length."""
    lines = _wrap(cue.text, max_line)
    if len(lines) <= max_lines:
        return [Cue(cue.start, cue.end, "\n".join(lines))]
    chunks = ["\n".join(lines[i:i + max_lines])
              for i in range(0, len(lines), max_lines)]
    weights = [max(1, len(c.replace("\n", ""))) for c in chunks]
    total = sum(weights)
    # Only split if every piece still gets a readable amount of time.
    if cue.duration / len(chunks) < DEFAULT_MIN_CUE_SECONDS:
        return [Cue(cue.start, cue.end, "\n".join(lines))]
    result, cursor = [], cue.start
    for chunk, weight in zip(chunks, weights):
        span = cue.duration * weight / total
        result.append(Cue(cursor, cursor + span, chunk))
        cursor += span
    result[-1].end = cue.end
    return result


def fix_subtitles(
    cues: Sequence[Cue],
    *,
    max_line: int = DEFAULT_MAX_LINE,
    max_lines: int = DEFAULT_MAX_LINES,
) -> list[Cue]:
    """Return a cleaned copy: sorted, de-overlapped, re-wrapped, split."""
    cleaned = [c for c in sorted(cues, key=lambda c: c.start) if c.plain]
    # Resolve overlaps *before* splitting, so split pieces can never
    # spill into the next cue's time slot.
    resolved: list[Cue] = []
    for cue in cleaned:
        cue = Cue(cue.start, cue.end, cue.text)
        if resolved and cue.start < resolved[-1].end:
            if cue.start <= resolved[-1].start + 0.1:
                # Same start time: merge the text into one cue.
                prev = resolved[-1]
                prev.text = f"{prev.plain} {cue.plain}"
                prev.end = max(prev.end, cue.end)
                continue
            resolved[-1].end = max(resolved[-1].start + 0.1, cue.start - 0.04)
        resolved.append(cue)

    fixed: list[Cue] = []
    for cue in resolved:
        end = cue.end if cue.end > cue.start else cue.start + 1.0
        fixed.extend(_split_cue(Cue(cue.start, end, cue.text), max_line, max_lines))

    for i, cue in enumerate(fixed):
        next_start = fixed[i + 1].start if i + 1 < len(fixed) else None
        if next_start is not None and cue.end > next_start:
            cue.end = max(cue.start + 0.4, next_start - 0.04)
        # Give flashing cues a little more time, using the pause after them.
        if cue.duration < DEFAULT_MIN_CUE_SECONDS:
            room = (next_start - 0.04) if next_start is not None else cue.start + DEFAULT_MIN_CUE_SECONDS
            cue.end = max(cue.end, min(room, cue.start + DEFAULT_MIN_CUE_SECONDS))
    return fixed


# --------------------------------------------------------------------------
# Chapters
# --------------------------------------------------------------------------

def parse_chapters(text: str) -> list[Chapter]:
    chapters = []
    for line in text.splitlines():
        match = _CHAPTER_RE.match(line)
        if match:
            title = match["title"].strip(" -–—:|")
            if title:
                chapters.append(Chapter(parse_clock(match["time"]), title))
    return chapters


def check_chapters(chapters: Sequence[Chapter], *, duration: float | None = None) -> Report:
    report = Report()
    if not chapters:
        report.add("warning", "chapters.missing",
                   "No chapters found. Viewers of longer videos use chapters to jump around.",
                   "Add at least 3 timestamps starting at 00:00, or generate a draft "
                   "with `upload-preflight chapters --from-subtitles your.srt`.")
        return report
    report.stats["chapters"] = len(chapters)
    if chapters[0].start != 0:
        report.add("error", "chapters.first_not_zero",
                   f"First chapter starts at {format_chapter_time(chapters[0].start)}, "
                   "not 00:00 — YouTube will ignore the whole chapter list.",
                   "Change the first timestamp to 00:00.")
    if len(chapters) < CHAPTER_MIN_COUNT:
        report.add("error", "chapters.too_few",
                   f"Only {len(chapters)} chapter(s); YouTube needs at least "
                   f"{CHAPTER_MIN_COUNT}.")
    for prev, cur in zip(chapters, chapters[1:]):
        if cur.start <= prev.start:
            report.add("error", "chapters.out_of_order",
                       f"'{cur.title}' ({format_chapter_time(cur.start)}) is not after "
                       f"'{prev.title}' ({format_chapter_time(prev.start)}).",
                       "List timestamps in ascending order.")
        elif cur.start - prev.start < CHAPTER_MIN_SECONDS:
            report.add("error", "chapters.too_short",
                       f"Chapter '{prev.title}' is only {cur.start - prev.start:.0f}s; "
                       f"the minimum is {CHAPTER_MIN_SECONDS:.0f}s.",
                       "Merge it with the neighbouring chapter.")
    if duration and chapters and duration - chapters[-1].start < CHAPTER_MIN_SECONDS:
        report.add("warning", "chapters.last_too_short",
                   "The final chapter starts less than 10s before the video ends.")
    titles = [c.title.lower() for c in chapters]
    if len(set(titles)) != len(titles):
        report.add("warning", "chapters.duplicate_titles",
                   "Two chapters share the same title; distinct titles help viewers scan.")
    return report


def fix_chapters(chapters: Sequence[Chapter]) -> list[Chapter]:
    """Make a chapter list satisfy YouTube's three mechanical rules.

    Sorts, moves the first chapter to 00:00, and merges chapters that are
    shorter than 10 seconds. It cannot invent chapters: if fewer than
    three remain, the caller should surface that to the creator.
    """
    ordered = sorted(chapters, key=lambda c: c.start)
    deduped: list[Chapter] = []
    for chapter in ordered:
        if deduped and abs(deduped[-1].start - chapter.start) < 0.5:
            continue
        deduped.append(Chapter(chapter.start, chapter.title))
    if not deduped:
        return []
    deduped[0].start = 0.0
    result: list[Chapter] = []
    for chapter in deduped:
        if result and chapter.start - result[-1].start < CHAPTER_MIN_SECONDS:
            # The earlier chapter is too short. Keep the later (usually the
            # real topic) title, but preserve a 00:00 start if needed.
            keep_start = result[-1].start
            result[-1] = Chapter(keep_start, chapter.title)
        else:
            result.append(chapter)
    if result:
        result[0].start = 0.0
    return result


def render_chapters(chapters: Sequence[Chapter]) -> str:
    return "\n".join(f"{format_chapter_time(c.start)} {c.title}" for c in chapters) + "\n"


def _chapter_title_from_cue(text: str, fallback: str) -> str:
    plain = " ".join(clean_text(text).split())
    plain = re.sub(r"^\[(?:music|applause|laughter|音乐|掌声)\]\s*", "", plain, flags=re.I)
    if not plain:
        return fallback
    # First sentence, capped so the description stays scannable.
    sentence = re.split(r"(?<=[.!?。！？])\s+", plain)[0].strip(" .!?。！？")
    sentence = re.sub(
        r"^(?:first|next|then|finally|so|now|okay|alright)[,，]\s*",
        "", sentence, flags=re.I)
    if len(sentence) > 64:
        sentence = sentence[:64].rsplit(" ", 1)[0].strip(" ,") or sentence[:64]
    return sentence[:1].upper() + sentence[1:] if sentence else fallback


def generate_chapters(
    cues: Sequence[Cue],
    *,
    target_count: int | None = None,
    intro_title: str = "Introduction",
) -> list[Chapter]:
    """Draft chapters from subtitle pauses.

    Boundaries prefer natural pauses (gaps between cues) near evenly
    spaced points in the video. Titles come from the first line spoken
    in each section, so they are a draft to edit — not a promise about
    content the creator has not reviewed.
    """
    if not cues:
        raise ValueError("No subtitle cues to generate chapters from.")
    ordered = sorted(cues, key=lambda c: c.start)
    duration = max(c.end for c in ordered)
    if duration < CHAPTER_MIN_COUNT * CHAPTER_MIN_SECONDS:
        raise ValueError(
            f"Video is only {duration:.0f}s of subtitles; chapters need at "
            f"least {CHAPTER_MIN_COUNT} sections of {CHAPTER_MIN_SECONDS:.0f}s."
        )
    count = target_count or max(3, min(12, round(duration / 120)))
    count = max(3, min(count, int(duration // CHAPTER_MIN_SECONDS)))

    chapters = [Chapter(0.0, intro_title)]
    previous = 0.0
    for index in range(1, count):
        ideal = duration * index / count
        best: Cue | None = None
        best_score = -math.inf
        for i, cue in enumerate(ordered):
            if cue.start < previous + CHAPTER_MIN_SECONDS:
                continue
            if cue.start > duration - CHAPTER_MIN_SECONDS:
                continue
            gap = cue.start - ordered[i - 1].end if i else 0.0
            # Reward pauses, penalise drifting far from the ideal point.
            score = min(gap, 4.0) * 18 - abs(cue.start - ideal)
            if score > best_score:
                best, best_score = cue, score
        if best is None:
            break
        title = _chapter_title_from_cue(best.text, f"Part {index + 1}")
        chapters.append(Chapter(round(best.start), title))
        previous = chapters[-1].start
    return fix_chapters(chapters)


# --------------------------------------------------------------------------
# Title / description / tags
# --------------------------------------------------------------------------

def _contains_any(text: str, phrases: Iterable[str]) -> str | None:
    lowered = text.lower()
    return next((p for p in phrases if p in lowered), None)


def check_title(title: str) -> Report:
    report = Report()
    title = title.strip()
    report.stats["title_chars"] = f"{len(title)}/{TITLE_LIMIT}"
    if not title:
        report.add("error", "title.empty", "Title is empty.")
        return report
    if len(title) > TITLE_LIMIT:
        report.add("error", "title.too_long",
                   f"Title is {len(title)} characters; the limit is {TITLE_LIMIT}.",
                   "Shorten it — put the key words first so truncation hurts less.")
    if "<" in title or ">" in title:
        report.add("error", "title.invalid_chars",
                   "Title contains '<' or '>', which YouTube does not allow.")
    letters = [c for c in title if c.isalpha()]
    if len(letters) >= 8 and sum(c.isupper() for c in letters) / len(letters) > 0.7:
        report.add("warning", "title.all_caps",
                   "Title is mostly ALL CAPS, which reads as shouting and can "
                   "look like misleading metadata.",
                   "Use sentence case and let the topic carry the click.")
    if re.search(r"[!?！？]{3,}", title):
        report.add("warning", "title.punctuation",
                   "Title stacks 3+ '!'/'?' marks; one is plenty.")
    risky = _contains_any(title, RISKY_PROMISES)
    if risky:
        report.add("warning", "title.risky_promise",
                   f"Title contains '{risky}'. Misleading titles that promise "
                   "what the video does not deliver violate YouTube's spam policy.",
                   "Keep it only if the video genuinely delivers exactly that.")
    if len(title) > 60:
        report.add("info", "title.truncation",
                   f"On small screens viewers may only see about: \"{title[:57]}…\"",
                   "Make sure the first ~55 characters stand on their own.")
    hashtags = _HASHTAG_RE.findall(title)
    if len(hashtags) > 3:
        report.add("warning", "title.hashtags",
                   f"Title carries {len(hashtags)} hashtags; keep hashtags in "
                   "the description and the title readable.")
    return report


def check_description(description: str, *, duration: float | None = None) -> Report:
    report = Report()
    report.stats["description_chars"] = f"{len(description)}/{DESCRIPTION_LIMIT}"
    if len(description) > DESCRIPTION_LIMIT:
        report.add("error", "description.too_long",
                   f"Description is {len(description)} characters; the limit "
                   f"is {DESCRIPTION_LIMIT}.")
    if "<" in description or ">" in description:
        report.add("error", "description.invalid_chars",
                   "Description contains '<' or '>', which YouTube does not allow.")
    if not description.strip():
        report.add("warning", "description.empty",
                   "Description is empty. The first lines help viewers (and "
                   "search) understand what the video covers.")
        return report

    first_lines = [ln for ln in description.strip().splitlines() if ln.strip()][:2]
    if first_lines and _CHAPTER_RE.match(first_lines[0]):
        report.add("info", "description.starts_with_chapters",
                   "Description opens with timestamps. A one/two-line summary "
                   "first tells new viewers what they will get.")
    hashtags = _HASHTAG_RE.findall(description)
    report.stats["hashtags"] = len(hashtags)
    if len(hashtags) > HASHTAG_IGNORE_LIMIT:
        report.add("error", "description.hashtag_spam",
                   f"{len(hashtags)} hashtags: over {HASHTAG_IGNORE_LIMIT}, YouTube "
                   "ignores every hashtag and over-tagging can remove the video "
                   "from search.",
                   "Keep a handful of hashtags that are directly about this video.")
    elif len(hashtags) > 15:
        report.add("warning", "description.many_hashtags",
                   f"{len(hashtags)} hashtags is a lot; only up to 3 show above "
                   "the title. Unrelated hashtags are misleading metadata.",
                   "Trim to the few that truly describe this video.")
    if len(set(h.lower() for h in hashtags)) != len(hashtags):
        report.add("warning", "description.duplicate_hashtags",
                   "The same hashtag appears more than once.")

    links = _URL_RE.findall(description)
    report.stats["links"] = len(links)
    if len(set(links)) != len(links):
        report.add("info", "description.duplicate_links",
                   "A link is repeated in the description.")

    commercial = _contains_any(description, COMMERCIAL_HINTS)
    if commercial and not _contains_any(description, DISCLOSURE_HINTS):
        report.add("warning", "description.disclosure",
                   f"Description mentions '{commercial}' but no clear disclosure "
                   "was found. Paid/affiliate relationships should be disclosed "
                   "clearly (and YouTube's paid-promotion checkbox used where it applies).",
                   "Add a plain line near the top, e.g. 'Disclosure: this video "
                   "contains affiliate links / a paid promotion.'")

    chapters = parse_chapters(description)
    # Only judge chapters when the creator clearly attempted them, or the
    # video is long enough that missing chapters are worth a nudge.
    if chapters or (duration and duration >= 300):
        report.extend(check_chapters(chapters, duration=duration))
    return report


def check_tags(tags: Sequence[str]) -> Report:
    report = Report()
    cleaned = [t.strip() for t in tags if t.strip()]
    total = len(",".join(cleaned))
    report.stats["tags"] = f"{len(cleaned)} tags, {total}/{TAGS_TOTAL_LIMIT} chars"
    if total > TAGS_TOTAL_LIMIT:
        report.add("error", "tags.too_long",
                   f"Tags total {total} characters including commas; the limit "
                   f"is {TAGS_TOTAL_LIMIT}.")
    lowered = [t.lower() for t in cleaned]
    if len(set(lowered)) != len(lowered):
        report.add("warning", "tags.duplicates", "Duplicate tags waste the tag budget.")
    if any(t.startswith("#") for t in cleaned):
        report.add("info", "tags.hashtags",
                   "Tags do not need '#'; hashtags belong in the description.")
    if len(cleaned) > 30:
        report.add("info", "tags.many",
                   "YouTube says tags mainly help with common misspellings and "
                   "otherwise have minimal effect — a few accurate tags beat a long list.")
    return report


# --------------------------------------------------------------------------
# Thumbnail (header-only parsing, no image library needed)
# --------------------------------------------------------------------------

def image_size(path: str | Path) -> tuple[str, int, int]:
    data = Path(path).read_bytes()[:262_144]
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        width, height = struct.unpack(">II", data[16:24])
        return "PNG", width, height
    if data.startswith((b"GIF87a", b"GIF89a")) and len(data) >= 10:
        width, height = struct.unpack("<HH", data[6:10])
        return "GIF", width, height
    if data.startswith(b"\xff\xd8"):
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in {0xC0, 0xC1, 0xC2}:
                height, width = struct.unpack(">HH", data[i + 5:i + 9])
                return "JPEG", width, height
            length = struct.unpack(">H", data[i + 2:i + 4])[0]
            i += 2 + length
    raise ValueError("Unsupported or unreadable image (expected JPG or PNG).")


def check_thumbnail(path: str | Path, *, shorts: bool = False) -> Report:
    report = Report()
    file = Path(path)
    if not file.exists():
        report.add("error", "thumbnail.missing", f"Thumbnail not found: {path}")
        return report
    size = file.stat().st_size
    report.stats["thumbnail_file"] = f"{size / 1024 / 1024:.2f} MB"
    if size > THUMBNAIL_MAX_BYTES:
        report.add("error", "thumbnail.too_large",
                   "Thumbnail is over the 50 MB desktop upload limit.")
    try:
        fmt, width, height = image_size(file)
    except ValueError as exc:
        report.add("error", "thumbnail.format", str(exc),
                   "Export the thumbnail as JPG or PNG.")
        return report
    report.stats["thumbnail"] = f"{fmt} {width}x{height}"
    if fmt not in {"JPEG", "PNG"}:
        report.add("warning", "thumbnail.format",
                   f"YouTube recommends JPG or PNG thumbnails, not {fmt}.")
    expected = 9 / 16 if shorts else 16 / 9
    ratio = width / height if height else 0
    if abs(ratio - expected) / expected > 0.02:
        report.add("warning", "thumbnail.aspect",
                   f"Aspect ratio is {width}:{height}; "
                   f"{'9:16 is recommended for Shorts' if shorts else '16:9 is recommended for videos'}.")
    if shorts:
        if height < THUMBNAIL_MIN_WIDTH:
            report.add("warning", "thumbnail.small",
                       "Shorts thumbnails should be at least 640px tall.")
    elif width < THUMBNAIL_MIN_WIDTH:
        report.add("warning", "thumbnail.small",
                   f"Thumbnail is {width}px wide; the minimum recommended "
                   f"width is {THUMBNAIL_MIN_WIDTH}px (larger is better, up to "
                   f"{THUMBNAIL_RECOMMENDED[0]}x{THUMBNAIL_RECOMMENDED[1]}).")
    return report

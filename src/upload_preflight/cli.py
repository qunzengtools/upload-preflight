"""Command line interface for upload-preflight."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .core import (
    Report,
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
    render_chapters,
    render_subtitles,
)


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8-sig")


def _write_or_print(text: str, output: str | None) -> None:
    if output:
        Path(output).write_text(text, encoding="utf-8")
        print(f"Wrote {output}", file=sys.stderr)
    else:
        print(text, end="" if text.endswith("\n") else "\n")


def _duration_from_subtitles(path: str | None) -> float | None:
    if not path:
        return None
    cues = parse_subtitles(_read(path))
    return max((c.end for c in cues), default=None)


# --------------------------------------------------------------------------
# check
# --------------------------------------------------------------------------

def cmd_check(args: argparse.Namespace) -> int:
    report = Report()
    duration = args.duration or _duration_from_subtitles(args.subtitles)

    if args.title:
        report.extend(check_title(args.title))
    if args.description:
        report.extend(check_description(_read(args.description), duration=duration))
    if args.subtitles:
        cues = parse_subtitles(_read(args.subtitles))
        report.extend(check_subtitles(
            cues, max_cps=args.max_cps, max_line=args.max_line))
    if args.tags:
        raw = _read(args.tags) if Path(args.tags).exists() else args.tags
        tags = [t for chunk in raw.replace("\n", ",").split(",") if (t := chunk.strip())]
        report.extend(check_tags(tags))
    if args.thumbnail:
        report.extend(check_thumbnail(args.thumbnail, shorts=args.shorts))

    if not any([args.title, args.description, args.subtitles, args.tags, args.thumbnail]):
        print("Nothing to check. Pass at least one of --title, --description, "
              "--subtitles, --tags, --thumbnail.", file=sys.stderr)
        return 2

    if args.json:
        _write_or_print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
                        args.output)
    else:
        _write_or_print(report.to_markdown(), args.output)
    if report.errors or (args.strict and report.warnings):
        return 1
    return 0


# --------------------------------------------------------------------------
# fix-subtitles
# --------------------------------------------------------------------------

def cmd_fix_subtitles(args: argparse.Namespace) -> int:
    cues = parse_subtitles(_read(args.input))
    if not cues:
        print(f"No cues found in {args.input}", file=sys.stderr)
        return 2
    before = check_subtitles(cues, max_cps=args.max_cps, max_line=args.max_line)
    fixed = fix_subtitles(cues, max_line=args.max_line)
    fmt = args.to or (Path(args.output).suffix.lstrip(".").lower()
                      if args.output else Path(args.input).suffix.lstrip(".").lower())
    if fmt not in {"srt", "vtt"}:
        fmt = "srt"
    _write_or_print(render_subtitles(fixed, fmt), args.output)
    after = check_subtitles(fixed, max_cps=args.max_cps, max_line=args.max_line)
    print(f"Cues: {len(cues)} -> {len(fixed)} · "
          f"issues {len(before.issues)} -> {len(after.issues)} "
          f"(errors {len(before.errors)} -> {len(after.errors)})",
          file=sys.stderr)
    return 0


# --------------------------------------------------------------------------
# chapters
# --------------------------------------------------------------------------

def cmd_chapters(args: argparse.Namespace) -> int:
    if args.from_subtitles:
        cues = parse_subtitles(_read(args.from_subtitles))
        try:
            chapters = generate_chapters(
                cues, target_count=args.count, intro_title=args.intro_title)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
        print("Draft chapters from subtitle pauses — edit the titles so they "
              "accurately describe each section before publishing.",
              file=sys.stderr)
    else:
        chapters = parse_chapters(_read(args.from_description))
        if not chapters:
            print("No timestamps found. Expected lines like '00:00 Introduction'.",
                  file=sys.stderr)
            return 2
        report = check_chapters(chapters)
        for issue in report.issues:
            print(f"{issue.level}: {issue.message}", file=sys.stderr)
        if args.fix:
            chapters = fix_chapters(chapters)
            if len(chapters) < 3:
                print("After merging chapters shorter than 10s, fewer than 3 "
                      "remain — add another real section; upload-preflight will "
                      "not invent one.", file=sys.stderr)
                return 1
    _write_or_print(render_chapters(chapters), args.output)
    return 0


# --------------------------------------------------------------------------
# pack
# --------------------------------------------------------------------------

def cmd_pack(args: argparse.Namespace) -> int:
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    summary = _read(args.summary) if args.summary and Path(args.summary).exists() \
        else (args.summary or "")

    chapters_text = ""
    duration = None
    if args.subtitles:
        cues = parse_subtitles(_read(args.subtitles))
        duration = max((c.end for c in cues), default=None)
        try:
            chapters_text = render_chapters(generate_chapters(
                cues, target_count=args.count, intro_title=args.intro_title))
        except ValueError as exc:
            print(f"Chapters skipped: {exc}", file=sys.stderr)
        fixed = fix_subtitles(cues)
        (outdir / "subtitles.fixed.srt").write_text(
            render_subtitles(fixed, "srt"), encoding="utf-8")

    links = ""
    if args.links:
        links = _read(args.links).strip() if Path(args.links).exists() else args.links
    hashtags = " ".join(
        tag if tag.startswith("#") else f"#{tag}"
        for tag in (args.hashtags or "").replace(",", " ").split()
    )

    parts = [summary.strip()]
    if chapters_text:
        parts.append("Chapters:\n" + chapters_text.strip())
    if links:
        parts.append(links)
    if args.disclosure:
        parts.append(args.disclosure)
    if hashtags:
        parts.append(hashtags)
    description = "\n\n".join(p for p in parts if p) + "\n"

    (outdir / "description.txt").write_text(description, encoding="utf-8")
    if chapters_text:
        (outdir / "chapters.txt").write_text(chapters_text, encoding="utf-8")
    pinned = (
        "Thanks for watching! Which part was most useful to you?\n"
        + ("\n" + chapters_text if chapters_text else "")
    )
    (outdir / "pinned-comment.txt").write_text(pinned, encoding="utf-8")

    report = Report()
    if args.title:
        report.extend(check_title(args.title))
    report.extend(check_description(description, duration=duration))
    if args.subtitles:
        report.extend(check_subtitles(parse_subtitles(_read(args.subtitles))))
    (outdir / "report.md").write_text(report.to_markdown(), encoding="utf-8")

    checklist = """# Upload checklist

- [ ] Title accurately promises only what the video delivers
- [ ] First two description lines summarise the video
- [ ] Chapter titles edited by a human and start at 00:00
- [ ] Subtitles reviewed (names, numbers, technical terms)
- [ ] Thumbnail text readable at phone size, image matches the video
- [ ] Paid promotion / affiliate disclosure added if applicable
- [ ] Music, footage and images are licensed or your own
- [ ] Audience setting (made for kids or not) chosen correctly
- [ ] End screen / cards point to a relevant next video
"""
    (outdir / "checklist.md").write_text(checklist, encoding="utf-8")
    print(f"Upload pack written to {outdir}/ "
          f"(errors: {len(report.errors)}, warnings: {len(report.warnings)} — "
          "see report.md)")
    return 1 if report.errors else 0


# --------------------------------------------------------------------------
# init
# --------------------------------------------------------------------------

def cmd_init(args: argparse.Namespace) -> int:
    outdir = Path(args.directory)
    outdir.mkdir(parents=True, exist_ok=True)
    files = {
        "title.txt": "How I Plan a Week of Videos in 30 Minutes\n",
        "description.txt": (
            "In this video I show the exact weekly planning routine I use, "
            "including the checklist I run before every upload.\n\n"
            "00:00 Introduction\n"
            "01:20 The weekly planning routine\n"
            "04:45 My pre-upload checklist\n\n"
            "#VideoPlanning #CreatorTips\n"
        ),
        "tags.txt": "video planning, creator workflow, youtube checklist\n",
        "summary.txt": (
            "In this video I show the exact weekly planning routine I use, "
            "including the checklist I run before every upload.\n"
        ),
        "links.txt": "My checklist template: https://example.com/checklist\n",
        "subtitles.srt": (
            "1\n00:00:00,000 --> 00:00:04,000\n"
            "Welcome back. Today we plan a whole week of videos.\n\n"
            "2\n00:00:04,200 --> 00:00:09,000\n"
            "First, I look at what viewers asked for in the comments.\n"
        ),
    }
    for name, content in files.items():
        target = outdir / name
        if target.exists() and not args.force:
            print(f"Skipped existing {target}", file=sys.stderr)
            continue
        target.write_text(content, encoding="utf-8")
    print(f"Starter files in {outdir}/ — edit them, then run:\n"
          f"  upload-preflight check --title \"$(cat {outdir}/title.txt)\" "
          f"--description {outdir}/description.txt "
          f"--subtitles {outdir}/subtitles.srt --tags {outdir}/tags.txt")
    return 0


# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="upload-preflight",
        description="Offline pre-upload checks for YouTube creators: "
                    "title, description, chapters, subtitles, tags, thumbnail.")
    parser.add_argument("--version", action="version", version=f"upload-preflight {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="Check a draft upload before publishing")
    p.add_argument("--title")
    p.add_argument("--description", help="Path to a description .txt file")
    p.add_argument("--subtitles", help="Path to an .srt/.vtt file")
    p.add_argument("--tags", help="Comma-separated tags, or a path to a tags file")
    p.add_argument("--thumbnail", help="Path to a JPG/PNG thumbnail")
    p.add_argument("--shorts", action="store_true", help="Use Shorts thumbnail rules (9:16)")
    p.add_argument("--duration", type=float, help="Video length in seconds (optional)")
    p.add_argument("--max-cps", type=float, default=20.0)
    p.add_argument("--max-line", type=int, default=42)
    p.add_argument("--json", action="store_true", help="Output JSON instead of Markdown")
    p.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("fix-subtitles",
                       help="Fix overlaps, flashing cues and over-long lines")
    p.add_argument("input")
    p.add_argument("-o", "--output")
    p.add_argument("--to", choices=["srt", "vtt"], help="Convert format")
    p.add_argument("--max-cps", type=float, default=20.0)
    p.add_argument("--max-line", type=int, default=42)
    p.set_defaults(func=cmd_fix_subtitles)

    p = sub.add_parser("chapters",
                       help="Draft chapters from subtitles, or validate/fix a list")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--from-subtitles")
    group.add_argument("--from-description")
    p.add_argument("--count", type=int, help="Target number of chapters")
    p.add_argument("--intro-title", default="Introduction")
    p.add_argument("--fix", action="store_true",
                   help="Fix 00:00 start, ordering and <10s chapters")
    p.add_argument("-o", "--output")
    p.set_defaults(func=cmd_chapters)

    p = sub.add_parser("pack", help="Build a ready-to-paste upload pack")
    p.add_argument("--title")
    p.add_argument("--summary", help="Summary text, or a path to a summary file")
    p.add_argument("--subtitles", help="Subtitle file used for chapters + a fixed copy")
    p.add_argument("--links", help="Links text, or a path to a links file")
    p.add_argument("--hashtags", help="e.g. 'CreatorTips, VideoPlanning'")
    p.add_argument("--disclosure",
                   help="e.g. 'Disclosure: this video contains affiliate links.'")
    p.add_argument("--count", type=int)
    p.add_argument("--intro-title", default="Introduction")
    p.add_argument("--outdir", default="upload-pack")
    p.set_defaults(func=cmd_pack)

    p = sub.add_parser("init", help="Create editable starter files")
    p.add_argument("directory", nargs="?", default="my-video")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

![upload-preflight — the 30-second pre-upload check for YouTube creators](docs/social-preview.png)

# upload-preflight ✈️

**The 30-second pre-upload check for YouTube creators.**
Catch broken chapters, unreadable subtitles and metadata mistakes *before*
you publish — offline, free, no account, no API key.

[▶ Try it in your browser](https://qunzengtools.github.io/upload-preflight/) (demo UI in Chinese, runs locally) · [中文说明](README.zh-CN.md) · [Compliance notes](docs/COMPLIANCE.md) · MIT licensed

## Why this exists

The same help requests show up in creator communities again and again:

- *"My chapters don't show up!"* — usually because the first timestamp is
  `00:01` instead of `00:00`, there are fewer than three chapters, or one
  chapter is shorter than 10 seconds.
- *"Auto-captions are a mess."* — lines flash past, overlap, or run so long
  that nobody can read them on a phone.
- *"Upload day takes forever."* — title, description, chapters, tags and a
  pinned comment get re-typed by hand for every single video.

upload-preflight turns those three chores into one local command.

## What it does

| Command | What you get |
|---|---|
| `check` | A Markdown/JSON report on your title, description, chapters, subtitles, tags and thumbnail — with the exact fix for every finding. Exit code `1` on errors, so it works in CI too. |
| `chapters` | Draft chapters generated from the pauses in **your own** subtitle file, or validation + auto-fix of a chapter list you already wrote. |
| `fix-subtitles` | Fixes overlapping cues, flashing cues and over-long lines; converts SRT ⇄ VTT. |
| `pack` | A ready-to-paste upload pack: `description.txt`, `chapters.txt`, `pinned-comment.txt`, fixed subtitles, a report and an upload checklist. |
| `init` | Editable starter files so you can try everything in one minute. |

Checks include YouTube's mechanical rules (title ≤ 100 chars, description
≤ 5,000, chapters starting at `00:00` with ≥ 3 entries of ≥ 10s, > 60
hashtags ignored, thumbnail size/aspect) **and** the human ones: subtitle
reading speed (chars/second), line length, ALL-CAPS titles, stacked `!!!`,
risky promises, and missing affiliate/paid-promotion disclosure.

## Quick start

Requires Python 3.10+. **Zero dependencies.**

```bash
git clone https://github.com/qunzengtools/upload-preflight.git
cd upload-preflight
pip install -e .          # or: pipx install .

# Try it on the bundled example
upload-preflight check \
  --title "How I Plan a Week of Videos in 30 Minutes" \
  --description examples/description.txt \
  --subtitles examples/subtitles.srt \
  --tags examples/tags.txt

# Draft chapters from your subtitles (edit the titles afterwards!)
upload-preflight chapters --from-subtitles examples/subtitles.srt
# 00:00 Introduction
# 01:22 I collect viewer questions before choosing topics
# 03:16 I draft the description while the video is still rendering
# 05:18 Subtitles are where small creators quietly lose viewers
# 07:32 The thumbnail and title have to tell the same story

# Clean up a subtitle file and convert it
upload-preflight fix-subtitles captions.srt -o captions.vtt

# Build the whole upload pack in one go
upload-preflight pack \
  --title "How I Plan a Week of Videos" \
  --summary examples/summary.txt \
  --subtitles examples/subtitles.srt \
  --links examples/links.txt \
  --hashtags "CreatorTips, VideoPlanning" \
  --outdir upload-pack
```

No install? `PYTHONPATH=src python3 -m upload_preflight --help` works too.

## A typical workflow

1. Export subtitles from your editor (or transcribe locally with Whisper).
2. `upload-preflight fix-subtitles` → readable captions.
3. `upload-preflight pack` → description with chapters, pinned comment, checklist.
4. Edit the chapter titles so they honestly describe each section.
5. `upload-preflight check` → fix anything red, then do a final human
   review before uploading. Passing the checks is a helpful signal, not a
   guarantee of platform compliance.

## Compliance by design

upload-preflight only reads files **you** created, on **your** machine:

- ❌ No scraping, no downloading other people's videos or captions
- ❌ No fake views/likes/comments, no engagement automation
- ❌ No keyword stuffing or misleading-metadata generation — it actively
  warns about risky promises, hashtag spam and missing disclosures
- ✅ No network access, no account, no API key, no telemetry

Chapter titles drafted from subtitles are a starting point for a human to
edit, so the final metadata always describes the video truthfully.
See [docs/COMPLIANCE.md](docs/COMPLIANCE.md) for the rule sources.

> upload-preflight is an independent open-source project and is not affiliated
> with YouTube or Google. Platform rules change; the linked help pages are
> the source of truth.

## Related tools

- [SubClean](https://github.com/qunzengtools/subclean) focuses on subtitle
  cleanup itself: fixing overlaps, merging duplicates, stripping tags and
  converting SRT/VTT/TXT. Use SubClean when the subtitle file is the main
  job; use upload-preflight when you want the whole upload package checked
  (title, description, chapters, tags, thumbnail and subtitles together).
- More creator tools and tutorials: [qunzeng.com](https://qunzeng.com)

## Development

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## Roadmap

- [ ] ASS/SSA subtitle input
- [ ] Thumbnail text-size estimation
- [ ] Per-language reading-speed presets (CJK, RTL)
- [ ] Optional official YouTube Data API mode (your own channel, OAuth)

Contributions welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)

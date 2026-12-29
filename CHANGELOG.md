# Changelog

## 0.1.0

- `check`: title, description, chapters, subtitles, tags and thumbnail
  report (Markdown or JSON, CI-friendly exit codes).
- `chapters`: draft chapters from subtitle pauses; validate/fix existing
  chapter lists against YouTube's 00:00 / ≥3 / ≥10s rules.
- `fix-subtitles`: repair overlaps, flashing cues and long lines;
  SRT ⇄ VTT conversion, including CJK text without spaces.
- `pack`: one-command upload pack (description, chapters, pinned comment,
  fixed subtitles, report, checklist).
- `init`: editable starter files.
- English and Chinese documentation; compliance notes with rule sources.

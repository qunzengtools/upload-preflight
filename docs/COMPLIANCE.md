# Compliance notes

upload-preflight is designed to help creators spot common metadata and
subtitle problems before publishing. Passing its checks does not guarantee
that a video complies with platform rules; the creator remains responsible
for the final title, description, chapters, subtitles and disclosures. This page records where each enforced rule comes from and what the
tool deliberately does **not** do.

## What the tool does not do

- **No scraping or downloading.** It never fetches a YouTube page, video,
  caption track or comment. Inputs are local files the creator made.
- **No engagement manipulation.** No fake views, likes, comments or
  subscribers; no bots; no comment automation.
- **No misleading-metadata generation.** It does not invent clickbait
  titles, stuffed tags or unrelated hashtags. Draft chapter titles come
  from the creator's own spoken words and are labelled as drafts to edit.
- **No network, account or telemetry.** Everything runs offline.

## Rules encoded in the checks

| Rule | Value used | Source |
|---|---|---|
| Manual chapters | First timestamp `00:00`, at least 3 timestamps in ascending order, minimum chapter length 10s | [Video Chapters – YouTube Help](https://support.google.com/youtube/answer/9884579?hl=en) |
| Title length | Max 100 characters, no invalid characters (`<`, `>`) | [Edit video settings – YouTube Help](https://support.google.com/youtube/answer/57404) |
| Description length | Max 5,000 characters, no invalid characters | [Edit video settings – YouTube Help](https://support.google.com/youtube/answer/57404) |
| Hashtags | More than 60 → all hashtags ignored; over-tagging / unrelated hashtags can remove the video from search; up to 3 show above the title | [Hashtags – YouTube Help](https://support.google.com/youtube/answer/6390658) |
| Misleading metadata | Maliciously misleading titles/thumbnails/descriptions ("malicious clickbait") violate the spam policy | [Spam policy – YouTube Help](https://support.google.com/youtube/answer/2801973?hl=en-uk) |
| Custom thumbnail | JPG/PNG recommended, 16:9 for videos (9:16 for Shorts), minimum width 640px, up to 3840×2160, under 50 MB on desktop | [Add custom thumbnails – YouTube Help](https://support.google.com/youtube/answer/72431) |
| Tags total | 500 characters including commas (YouTube Studio behaviour) | YouTube Studio upload flow |

Subtitle readability thresholds (20 chars/sec, 42 chars/line, max 2 lines,
0.8–7s per cue) are widely used captioning practice, **not** YouTube rules;
they are configurable via `--max-cps` / `--max-line` and reported as
warnings, not errors.

Disclosure reminders (affiliate / paid promotion) are prompts to help
creators meet YouTube's paid-promotion requirements and local advertising
law. They are heuristics — the creator remains responsible for correct
disclosure.

## Disclaimer

Independent open-source project, not affiliated with YouTube or Google.
Platform rules change over time; always confirm against the official help
pages linked above before publishing.

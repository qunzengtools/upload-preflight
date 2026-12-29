"""upload-preflight: offline pre-upload checks for YouTube creators."""

from .core import (  # noqa: F401
    Chapter,
    Cue,
    Issue,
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

__version__ = "0.1.0"
__all__ = [
    "Chapter", "Cue", "Issue", "Report",
    "check_chapters", "check_description", "check_subtitles", "check_tags",
    "check_thumbnail", "check_title", "fix_chapters", "fix_subtitles",
    "generate_chapters", "parse_chapters", "parse_subtitles",
    "render_chapters", "render_subtitles", "__version__",
]

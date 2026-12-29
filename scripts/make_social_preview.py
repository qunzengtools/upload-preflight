#!/usr/bin/env python3
"""Generate the GitHub social preview image (1280x640).

Usage:
    python3 scripts/make_social_preview.py --lang en -o docs/social-preview.png
    python3 scripts/make_social_preview.py --lang zh -o docs/social-preview-zh.png

Requires Pillow (dev-only; the tool itself has zero dependencies) and
Noto Sans / Noto Sans CJK fonts. Adjust FONT_* paths for your system.
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, S = 1280, 640, 2  # supersample 2x, then downscale

FONT_BOLD = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
FONT_SEMI = "/usr/share/fonts/truetype/noto/NotoSans-SemiBold.ttf"
FONT_CJK_BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
FONT_CJK_REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FONT_MONO_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"

COPY = {
    "en": {
        "badge": "OPEN SOURCE · MIT",
        "subtitle1": "The 30-second pre-upload check",
        "subtitle2": "for YouTube creators",
        "chips": ["Chapters", "Subtitles", "Metadata", "Thumbnail"],
        "footer": "Offline  ·  Zero dependencies  ·  No account  ·  No API key",
        "term_title": "upload-preflight — check",
        "rows": [("title", "41/100"), ("chapters", "start 00:00"),
                 ("subtitles", "readable"), ("hashtags", "3 / 60"),
                 ("thumbnail", "1920×1080")],
        "ready": "READY TO UPLOAD",
        "errors": "0 errors",
    },
    "zh": {
        "badge": "开源项目 · MIT 许可证",
        "subtitle1": "发布前 30 秒检查",
        "subtitle2": "专为 YouTube 创作者而做",
        "chips": ["章节", "字幕", "元数据", "封面"],
        "footer": "完全离线  ·  零依赖  ·  无需账号  ·  无需 API Key",
        "term_title": "upload-preflight — 发布前检查",
        "rows": [("标题", "41 / 100"), ("章节", "00:00 开头"),
                 ("字幕", "阅读速度正常"), ("话题标签", "3 / 60"),
                 ("封面", "1920×1080")],
        "ready": "可以发布了",
        "errors": "0 个错误",
    },
}


def make(lang: str, output: Path) -> None:
    c = COPY[lang]
    zh = lang == "zh"
    bold = FONT_CJK_BOLD if zh else FONT_BOLD
    reg = FONT_CJK_REG if zh else FONT_REG
    semi = FONT_CJK_BOLD if zh else FONT_SEMI

    def font(path: str, size: int) -> ImageFont.FreeTypeFont:
        return ImageFont.truetype(path, size * S, index=2 if "CJK" in path else 0)

    img = Image.new("RGB", (W * S, H * S), (13, 17, 23))
    d = ImageDraw.Draw(img)
    for x in range(W * S):  # horizontal gradient
        t = x / (W * S)
        d.line([(x, 0), (x, H * S)],
               fill=(int(13 + 9 * t), int(17 + 10 * t), int(23 + 23 * t)))
    glow = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([820 * S, -260 * S, 1420 * S, 340 * S], fill=(255, 62, 62, 70))
    gd.ellipse([-260 * S, 380 * S, 340 * S, 860 * S], fill=(56, 132, 255, 55))
    img = Image.alpha_composite(img.convert("RGBA"),
                                glow.filter(ImageFilter.GaussianBlur(90 * S)))
    d = ImageDraw.Draw(img)

    def text(x, y, s, f, fill, anchor="la"):
        d.text((x * S, y * S), s, font=f, fill=fill, anchor=anchor)

    def tw(s, f):
        return d.textlength(s, font=f) / S

    def rrect(box, r, fill=None, outline=None, width=1):
        d.rounded_rectangle([v * S for v in box], radius=r * S,
                            fill=fill, outline=outline, width=width * S)

    for gx in range(64, W, 56):  # dot grid
        for gy in range(52, H, 56):
            d.ellipse([(gx - 1.5) * S, (gy - 1.5) * S,
                       (gx + 1.5) * S, (gy + 1.5) * S], fill=(42, 50, 64))

    # check badge + open-source pill
    rrect([80, 74, 148, 122], 14, fill=(255, 62, 62))
    d.line([(98 * S, 99 * S), (109 * S, 110 * S)], fill=(255, 255, 255), width=7 * S)
    d.line([(109 * S, 110 * S), (132 * S, 85 * S)], fill=(255, 255, 255), width=7 * S)
    bf = font(semi, 17)
    bw = tw(c["badge"], bf) + 36
    rrect([168, 78, 168 + bw, 118], 20, outline=(110, 118, 129))
    text(168 + bw / 2, 99, c["badge"], bf, (201, 209, 217), anchor="mm")

    # title
    tf = font(FONT_BOLD, 56)
    text(78, 150, "upload-", tf, (255, 78, 69))
    text(78 + tw("upload-", tf), 150, "preflight", tf, (240, 246, 252))
    rrect([82, 268, 238, 276], 4, fill=(255, 62, 62))

    if zh:
        text(80, 296, c["subtitle1"], font(bold, 42), (240, 246, 252))
        text(80, 352, c["subtitle2"], font(reg, 30), (201, 209, 217))
    else:
        text(80, 300, c["subtitle1"], font(reg, 33), (201, 209, 217))
        text(80, 346, c["subtitle2"], font(reg, 33), (201, 209, 217))

    cf = font(semi, 20)
    for i, label in enumerate(c["chips"]):
        cx, cy = 80 + (i % 2) * 196, 420 + (i // 2) * 58
        rrect([cx, cy, cx + 180, cy + 44], 22,
              fill=(27, 34, 47), outline=(72, 79, 88))
        d.line([(cx + 20) * S, (cy + 22) * S, (cx + 27) * S, (cy + 29) * S],
               fill=(63, 185, 80), width=3 * S)
        d.line([(cx + 27) * S, (cy + 29) * S, (cx + 38) * S, (cy + 15) * S],
               fill=(63, 185, 80), width=3 * S)
        text(cx + 48, cy + 22, label, cf, (240, 246, 252), anchor="lm")

    text(80, 556, c["footer"], font(reg, 19), (139, 148, 158))

    # terminal card
    rrect([712, 104, 1208, 508], 18, fill=(13, 17, 23), outline=(72, 79, 88))
    rrect([712, 104, 1208, 152], 18, fill=(22, 27, 34))
    d.rectangle([712 * S, 134 * S, 1208 * S, 152 * S], fill=(22, 27, 34))
    for i, colour in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        cx = 742 + i * 30
        d.ellipse([(cx - 8) * S, 120 * S, (cx + 8) * S, 136 * S], fill=colour)
    text(848, 128, c["term_title"], font(reg, 17), (139, 148, 158), anchor="lm")

    text(748, 178, "$ upload-preflight check", font(FONT_MONO_BOLD, 20), (240, 246, 252))
    mf = font(reg, 20)
    y = 246
    for label, value in c["rows"]:
        text(748, y, "✓", font("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20), (63, 185, 80))
        text(782, y, label, mf, (63, 185, 80))
        text(940, y, value, mf, (63, 185, 80))
        y += 34

    rrect([748, 436, 1172, 480], 12, fill=(16, 42, 26), outline=(63, 185, 80))
    text(772, 459, c["ready"], font(bold, 22), (63, 185, 80), anchor="lm")
    text(1148, 459, c["errors"], font(reg, 19), (201, 209, 217), anchor="rm")

    img.convert("RGB").resize((W, H), Image.LANCZOS).save(output, optimize=True)
    print(f"{output} ({W}x{H}, {output.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lang", choices=["en", "zh"], default="en")
    parser.add_argument("-o", "--output", required=True)
    args = parser.parse_args()
    make(args.lang, Path(args.output))

#!/usr/bin/env python3
"""Build a KDP paperback wrap cover and a Kindle cover.

Paperback: one RGB JPEG inside a PDF whose page size is the KDP full-wrap
size (back + spine + front, plus 0.125 in bleed). White paper, black ink.
Spine width is page count times 0.002252 in. No barcode is drawn; the lower
right of the back cover is left empty so KDP can stamp one.

Kindle: 1600 x 2560 JPEG, the front cover only.
"""

import argparse
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

DPI = 300
BLEED = 0.125
TRIM_W = 7.5
TRIM_H = 9.25
# White paper. Cream would be 0.0025.
SPINE_PER_PAGE = 0.002252
# KDP: text at least 0.0625 in from each spine edge, and at least 7 pt.
SPINE_TEXT_MARGIN = 0.0625
MIN_SPINE_PT = 7

SANS = "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf"
SANS_BOLD = "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf"

INK = (20, 20, 20)
MUTED = (70, 70, 70)
RULE = (20, 20, 20)


def font(path, pt, dpi=DPI):
    return ImageFont.truetype(path, max(1, int(round(pt * dpi / 72))))


def fit_font(draw, text, path, max_pt, max_px, dpi=DPI):
    pt = max_pt
    while pt > 8:
        face = font(path, pt, dpi)
        if draw.textlength(text, font=face) <= max_px:
            return face, pt
        pt -= 0.5
    return font(path, 8, dpi), 8


def wrap(draw, text, face, max_px):
    lines = []
    current = ""
    for word in text.split():
        trial = word if not current else current + " " + word
        if draw.textlength(trial, font=face) <= max_px:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def jpeg_pdf(image, width_in, height_in, path):
    buf = BytesIO()
    image.save(buf, format="JPEG", quality=92, optimize=True, subsampling=0)
    jpeg = buf.getvalue()
    px_w, px_h = image.size
    wpt = width_in * 72
    hpt = height_in * 72
    content = f"q {wpt:.5f} 0 0 {hpt:.5f} 0 0 cm /Im Do Q\n".encode()

    objects = []
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>")
    objects.append(
        (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {wpt:.5f} {hpt:.5f}] "
            f"/Contents 4 0 R /Resources << /XObject << /Im 5 0 R >> >> >>"
        ).encode()
    )
    objects.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"endstream")
    objects.append(
        (
            f"<< /Type /XObject /Subtype /Image /Width {px_w} /Height {px_h} "
            f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
            f"/Length {len(jpeg)} >>\nstream\n"
        ).encode()
        + jpeg
        + b"\nendstream"
    )

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for off in offsets[1:]:
        out += f"{off:010d} 00000 n \n".encode()
    out += (
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref}\n%%EOF\n"
    ).encode()
    with open(path, "wb") as fh:
        fh.write(out)


def draw_centered(draw, text, face, cx, y, fill):
    width = draw.textlength(text, font=face)
    draw.text((cx - width / 2, y), text, font=face, fill=fill)
    return y + face.size * 1.15


def build(args):
    spine = args.pages * SPINE_PER_PAGE
    full_w = BLEED + TRIM_W + spine + TRIM_W + BLEED
    full_h = BLEED + TRIM_H + BLEED
    image = Image.new("RGB", (int(round(full_w * DPI)), int(round(full_h * DPI))), "white")
    draw = ImageDraw.Draw(image)

    def x_of(inches):
        return inches / full_w * image.width

    def y_of(inches):
        return inches / full_h * image.height

    back_left = BLEED
    back_right = BLEED + TRIM_W
    spine_left = back_right
    spine_right = back_right + spine
    front_left = spine_right
    front_right = front_left + TRIM_W

    # Front
    front_cx = x_of((front_left + front_right) / 2)
    safe = 0.45
    max_title = x_of(front_right - safe) - x_of(front_left + safe)
    title_face, title_pt = fit_font(draw, args.line1, SANS_BOLD, 84, max_title)
    sub_face, _ = fit_font(draw, args.line2, SANS_BOLD, 28, max_title)
    author_face = font(SANS, 13)
    kicker_face = font(SANS, 11)
    small_face = font(SANS, 10)

    y = y_of(BLEED + 2.15)
    y = draw_centered(draw, args.line1, title_face, front_cx, y, INK)
    y += y_of(0.12)
    rule_w = x_of(1.4)
    draw.rectangle([front_cx - rule_w / 2, y, front_cx + rule_w / 2, y + y_of(0.015)], fill=RULE)
    y += y_of(0.28)
    draw_centered(draw, args.line2, sub_face, front_cx, y, INK)
    draw_centered(draw, args.author, author_face, front_cx, y_of(BLEED + TRIM_H - 0.85), INK)

    # Spine text, top to bottom, tops of letters toward the front cover.
    usable = spine - 2 * SPINE_TEXT_MARGIN
    spine_pt = MIN_SPINE_PT
    if usable * 72 >= spine_pt and args.pages >= 79:
        spine_face = font(SANS_BOLD, spine_pt)
        label = args.spine
        # Shrink the tracking by shrinking point size until the em box fits.
        while spine_face.size > usable * DPI and spine_pt > 6:
            spine_pt -= 0.25
            spine_face = font(SANS_BOLD, spine_pt)
        text_w = draw.textlength(label, font=spine_face)
        text_img = Image.new("RGB", (int(text_w) + 8, spine_face.size), "white")
        ImageDraw.Draw(text_img).text((4, 0), label, font=spine_face, fill=INK)
        rotated = text_img.rotate(90, expand=True, fillcolor="white")
        if rotated.width <= usable * DPI + 1:
            sx = int(x_of((spine_left + spine_right) / 2) - rotated.width / 2)
            sy = int(y_of(BLEED + 0.45))
            # Keep it off the bottom trim as well.
            max_h = y_of(TRIM_H - 0.7)
            if rotated.height > max_h:
                rotated = rotated.crop((0, 0, rotated.width, int(max_h)))
            image.paste(rotated, (sx, sy))

    # Back
    body = font(SANS, 11)
    back_title = font(SANS_BOLD, 18)
    left = x_of(back_left + 0.5)
    right = x_of(back_right - 0.5)
    y = y_of(BLEED + 0.55)
    draw.text((left, y), args.line1, font=back_title, fill=INK)
    y += back_title.size * 1.15
    draw.text((left, y), args.line2, font=font(SANS, 13), fill=INK)
    y += y_of(0.38)
    draw.rectangle([left, y, left + x_of(1.1), y + 2], fill=RULE)
    y += y_of(0.35)
    max_w = right - left
    for para in args.paragraph:
        for line in wrap(draw, para, body, max_w):
            draw.text((left, y), line, font=body, fill=INK)
            y += body.size * 1.45
        y += y_of(0.18)
    if args.kicker:
        y += y_of(0.15)
        draw.text((left, y), args.kicker, font=kicker_face, fill=MUTED)
        y += kicker_face.size * 1.4
    if args.site:
        if not args.kicker:
            y += y_of(0.15)
        draw.text((left, y), args.site, font=font(SANS_BOLD, 12), fill=INK)

    # Kindle front, 1600x2560, same arrangement with extra vertical room.
    kindle = Image.new("RGB", (1600, 2560), "white")
    kd = ImageDraw.Draw(kindle)
    k_title, _ = fit_font(kd, args.line1, SANS_BOLD, 120, 1400, dpi=72)
    # fit_font with dpi=72 treats pt as pixels. Override with a direct size.
    k_title = ImageFont.truetype(SANS_BOLD, 210)
    while kd.textlength(args.line1, font=k_title) > 1400 and k_title.size > 40:
        k_title = ImageFont.truetype(SANS_BOLD, k_title.size - 4)
    k_sub = ImageFont.truetype(SANS_BOLD, 64)
    while kd.textlength(args.line2, font=k_sub) > 1400 and k_sub.size > 28:
        k_sub = ImageFont.truetype(SANS_BOLD, k_sub.size - 2)
    k_author = ImageFont.truetype(SANS, 42)
    ky = 820
    ky = draw_centered(kd, args.line1, k_title, 800, ky, INK)
    ky += 50
    kd.rectangle([800 - 90, ky, 800 + 90, ky + 6], fill=RULE)
    ky += 70
    draw_centered(kd, args.line2, k_sub, 800, ky, INK)
    draw_centered(kd, args.author, k_author, 800, 2280, INK)
    kindle.save(args.kindle, format="JPEG", quality=92, optimize=True, subsampling=0)

    jpeg_pdf(image, full_w, full_h, args.cover)
    preview = image.resize((image.width // 6, image.height // 6), Image.Resampling.LANCZOS)
    preview.save(args.preview)
    print(f"pages {args.pages}")
    print(f"spine {spine:.6f} in")
    print(f"cover {full_w:.6f} x {full_h:.6f} in")
    print(f"wrote {args.cover}")
    print(f"wrote {args.kindle}")


def read_backcover(path):
    """Read back-cover copy from an AsciiDoc file.

    `:kicker:` and `:site:` attributes are optional. Every other block of
    text, separated by a blank line, is one paragraph. The document title
    and // comments are ignored.
    """
    kicker = ""
    site = ""
    paragraphs = []
    buf = []

    def flush():
        if buf:
            paragraphs.append(" ".join(buf))
            buf.clear()

    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line:
                flush()
                continue
            if line.startswith("=") or line.startswith("//"):
                continue
            if line.startswith(":") and ":" in line[1:]:
                flush()
                name, value = line[1:].split(":", 1)
                name = name.strip()
                value = value.strip()
                if name == "kicker":
                    kicker = value
                elif name == "site":
                    site = value
                continue
            buf.append(line)
    flush()
    if not paragraphs:
        raise SystemExit(f"{path} has no back-cover paragraphs")
    return paragraphs, kicker, site


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", type=int, required=True)
    parser.add_argument("--line1", required=True)
    parser.add_argument("--line2", required=True)
    parser.add_argument("--spine", required=True)
    parser.add_argument("--author", default="Robert Winkler")
    parser.add_argument("--backcover", required=True)
    parser.add_argument("--cover", required=True)
    parser.add_argument("--kindle", required=True)
    parser.add_argument("--preview", required=True)
    args = parser.parse_args()
    args.paragraph, args.kicker, args.site = read_backcover(args.backcover)
    build(args)


if __name__ == "__main__":
    main()

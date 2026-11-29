"""Turn the avatar into the ASCII art drawn on the left of the card.

Run it again only when the avatar changes (it needs Pillow, the Action
does not):

    python tools/make_ascii.py [path/to/avatar.png]

Writes assets/avatar_ascii.json with one set of lines per theme.
"""

import colorsys
import json
import sys
import urllib.request

from PIL import Image, ImageEnhance, ImageFilter

from profile import ASCII, CACHE, LOGIN

COLS = 132
ROWS = 104
# Lightest to densest. In the dark theme a dense glyph is a lit pixel.
RAMP = " .,:;+*?%S#@"


def load(path=None):
    if path is None:
        CACHE.mkdir(parents=True, exist_ok=True)
        path = CACHE / "avatar.png"
        if not path.exists():
            url = f"https://github.com/{LOGIN}.png?size=460"
            urllib.request.urlretrieve(url, path)
    return Image.open(path).convert("RGBA")


def backdrop_mask(img):
    """Flood-fill the dull backdrop inwards from the top half of the circle.

    Colour alone cannot tell the backdrop from the dark trousers, but the two
    never touch: the arms and shirt sit between them.
    """
    w, h = img.size
    px = img.load()

    def dull(x, y):
        r, g, b, a = px[x, y]
        if a < 140:
            return True
        _, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        return v < 0.40 and s < 0.5

    mask = [[False] * w for _ in range(h)]
    stack = [(x, y) for y in range(h // 2) for x in (0, w - 1)] + [(x, 0) for x in range(w)]
    while stack:
        x, y = stack.pop()
        if not (0 <= x < w and 0 <= y < h) or mask[y][x] or not dull(x, y):
            continue
        mask[y][x] = True
        stack.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    return mask


def levels(img):
    """Return a ROWS x COLS grid of (keep, brightness)."""
    mask = backdrop_mask(img)
    w, h = img.size
    keep = Image.new("L", img.size, 0)
    keep.putdata([0 if mask[y][x] else 255 for y in range(h) for x in range(w)])
    # Crop to the figure so it fills the art area.
    left, top, right, bottom = keep.getbbox()
    side = max(right - left, bottom - top)
    cx = (left + right) / 2
    box = (round(cx - side / 2), bottom - side, round(cx + side / 2), bottom)
    img, keep = img.crop(box), keep.crop(box)

    img = img.resize((COLS, ROWS), Image.LANCZOS)
    keep = keep.resize((COLS, ROWS), Image.BILINEAR)
    img = img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=2))
    rgb = ImageEnhance.Contrast(img.convert("RGB")).enhance(1.15)
    grid = []
    for y in range(ROWS):
        row = []
        for x in range(COLS):
            r, g, b = (c / 255 for c in rgb.getpixel((x, y)))
            _, _, v = colorsys.rgb_to_hsv(r, g, b)
            lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
            # Mix value and luminance so the saturated red face reads as
            # mid-bright instead of dark.
            row.append((keep.getpixel((x, y)) > 128, 0.5 * v + 0.5 * lum))
        grid.append(row)
    return grid


def to_lines(grid, invert):
    lo, hi, gamma = 0.16, 0.95, 1.05
    lines = []
    for row in grid:
        chars = []
        for keep, bright in row:
            if not keep:
                chars.append(" ")
                continue
            t = min(1.0, max(0.0, (bright - lo) / (hi - lo))) ** gamma
            if invert:
                # Dark ink on white reads lighter than lit glyphs on black.
                t = (1.0 - t) ** 0.8
            chars.append(RAMP[min(len(RAMP) - 1, int(t * len(RAMP)))])
        lines.append("".join(chars).rstrip())
    return lines


def main():
    grid = levels(load(sys.argv[1] if len(sys.argv) > 1 else None))
    out = {
        "cols": COLS,
        "rows": ROWS,
        "dark": to_lines(grid, invert=False),
        "light": to_lines(grid, invert=True),
    }
    ASCII.parent.mkdir(parents=True, exist_ok=True)
    ASCII.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print("\n".join(out["dark"][::2]))
    print(f"wrote {ASCII}")


if __name__ == "__main__":
    main()

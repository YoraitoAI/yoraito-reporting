"""Generate the Yoraito Reporting app icon: desktop/assets/icon.ico and desktop/assets/icon.png.

The icon is the Yoraito Labs mark (a ring with a check inside) in gold and paper on an ink-navy rounded tile, the same artwork as
src/yoraito_reporting/web/static/insights/brand/app-icon.svg. Strokes are drawn a little bolder than in the lockups so the mark
still reads at 16 px. Usage:  python desktop/make_icon.py        (needs Pillow)
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent / "assets"
INK, PAPER, GOLD = (16, 25, 46, 255), (250, 248, 243, 255), (217, 164, 65, 255)
SIZE, SS = 1024, 4                      # final size, and the supersampling factor that gives smooth edges


def draw_icon() -> Image.Image:
    n = SIZE * SS
    img = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, n - 1, n - 1), radius=int(n * 26 / 128), fill=INK)
    k = n / 128                                              # the artwork is drawn in a 128-unit box; the mark sits at (14, 14) in a 100-unit box
    p = lambda x, y: ((14 + x) * k, (14 + y) * k)            # noqa: E731

    def stroke(points, width, color):                        # a round-capped polyline
        d.line([p(*a) for a in points], fill=color, width=round(width * k), joint="curve")
        for x, y in (points[0], points[-1]):
            cx, cy = p(x, y)
            r = width * k / 2
            d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=color)

    cx, cy = p(50, 50)
    ring, w = 38.5 * k, 3.6 * k
    d.ellipse((cx - ring - w / 2, cy - ring - w / 2, cx + ring + w / 2, cy + ring + w / 2), outline=GOLD, width=round(w))   # ring
    arc = [(50 + 31.8 * math.sin(math.radians(a)), 50 - 31.8 * math.cos(math.radians(a))) for a in range(0, 91, 2)]        # quarter arc, 12 to 3 o'clock
    stroke(arc, 3.6, GOLD)
    stroke([(33.5, 50.3), (45.3, 62.0), (70.4, 36.9)], 6.4, PAPER)                                                         # the check
    return img.resize((SIZE, SIZE), Image.LANCZOS)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    big = draw_icon()
    big.resize((512, 512), Image.LANCZOS).save(OUT / "icon.png")
    big.save(OUT / "icon.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("wrote", OUT / "icon.ico")

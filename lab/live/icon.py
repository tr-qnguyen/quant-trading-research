"""App icon for the Market State Board: a glowing price line that opens into the Monte Carlo probability fan.

    python -m lab.live.icon  -> lab/live/board_icon.ico (16-256 px) and board_icon.png (preview / page favicon)
Drawn at 1024 px with Pillow and downsampled, so the small sizes stay smooth.
"""
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
S = 1024
CYAN, VIOLET, WHITE = (56, 232, 255), (139, 92, 246), (255, 255, 255)
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def _gradient(top, bottom):
    g = Image.new("RGB", (1, S))
    for y in range(S):
        t = y / (S - 1)
        g.putpixel((0, y), tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    return g.resize((S, S))


def _glow(layer, radius):
    return ImageChops.add(layer.filter(ImageFilter.GaussianBlur(radius)), layer)


def _cone(origin, top, bottom, color, alpha):
    """Filled cone from `origin` to the right edge, brightest at the origin and fading outward."""
    m = Image.new("L", (S, S), 0)
    ImageDraw.Draw(m).polygon([origin, (S, origin[1] - top), (S, origin[1] + bottom)], fill=255)
    fade = Image.linear_gradient("L").rotate(90, expand=True).resize((S, S))     # 255 at left, 0 at right
    fade = fade.point(lambda v: round(alpha * (0.25 + 0.75 * v / 255)))
    layer = Image.new("RGBA", (S, S), color + (0,))
    layer.putalpha(ImageChops.multiply(m, fade))
    return layer


def draw():
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((24, 24, S - 24, S - 24), radius=230, fill=255)
    art = _gradient((12, 16, 34), (30, 16, 52)).convert("RGBA")

    grid = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    g = ImageDraw.Draw(grid)
    for x in range(128, S, 128):
        g.line([(x, 0), (x, S)], fill=(120, 140, 255, 22), width=3)
        g.line([(0, x), (S, x)], fill=(120, 140, 255, 22), width=3)
    art = Image.alpha_composite(art, grid)

    origin = (450, 560)
    for top, bottom, color, alpha in ((470, 250, VIOLET, 120), (330, 150, VIOLET, 150), (200, 70, CYAN, 150)):
        art = Image.alpha_composite(art, _cone(origin, top, bottom, color, alpha).filter(ImageFilter.GaussianBlur(4)))

    lines = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(lines)
    history = [(90, 760), (160, 690), (220, 730), (290, 610), (350, 650), (400, 540), origin]
    for (a, b), t in zip(zip(history, history[1:]), range(len(history) - 1)):
        k = t / (len(history) - 2)
        col = tuple(round(c1 + (c2 - c1) * k * 0.35) for c1, c2 in zip(CYAN, VIOLET))
        d.line([a, b], fill=col + (255,), width=40)
        d.ellipse((b[0] - 20, b[1] - 20, b[0] + 20, b[1] + 20), fill=col + (255,))          # round joints
    d.line([origin, (600, 500), (760, 450), (S - 60, 380)], fill=WHITE + (230,), width=16)   # median path
    r = 46
    d.ellipse((origin[0] - r, origin[1] - r, origin[0] + r, origin[1] + r), fill=WHITE + (255,))
    art = Image.alpha_composite(art, _glow(_glow(lines, 36), 12))

    rim = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(rim).rounded_rectangle((30, 30, S - 30, S - 30), radius=226, outline=(130, 120, 255, 150), width=10)
    art = Image.alpha_composite(art, rim)
    out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    out.paste(art, (0, 0), mask)
    return out


def main(folder=HERE):
    img = draw()
    img.resize((256, 256), Image.LANCZOS).save(Path(folder) / "board_icon.png")
    img.save(Path(folder) / "board_icon.ico", sizes=SIZES)
    return Path(folder) / "board_icon.ico"


if __name__ == "__main__":
    print(main())

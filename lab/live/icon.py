"""App icon for the Market State Board: a white pixel crab on black (owner's choice 2026-12-15).

    python -m lab.live.icon  -> lab/live/board_icon.ico (16-256 px) and board_icon.png (preview / page favicon)
Drawn at 1024 px with Pillow and downsampled, so the small sizes stay smooth.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
S = 1024
WHITE = (255, 255, 255)
SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


# Pixel crab, 14 x 8 cells: X = white, . = black (eyes are the gaps in row 1).
CRAB = [
    "..XXXXXXXXXX..",
    "..X.XXXXXX.X..",
    "XXXXXXXXXXXXXX",
    "XXXXXXXXXXXXXX",
    "..XXXXXXXXXX..",
    "..XXXXXXXXXX..",
    "..X.X....X.X..",
    "..X.X....X.X..",
]


def draw():
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle((24, 24, S - 24, S - 24), radius=230, fill=255)
    art = Image.new("RGBA", (S, S), (0, 0, 0, 255))

    cell = 50
    w, h = len(CRAB[0]) * cell, len(CRAB) * cell
    x0, y0 = (S - w) // 2, (S - h) // 2 + cell // 2
    crab = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(crab)
    for r, row in enumerate(CRAB):
        for c, ch in enumerate(row):
            if ch == "X":
                d.rectangle((x0 + c * cell, y0 + r * cell, x0 + (c + 1) * cell - 1, y0 + (r + 1) * cell - 1), fill=WHITE + (255,))
    halo = crab.filter(ImageFilter.GaussianBlur(40))
    halo.putalpha(halo.getchannel("A").point(lambda v: v * 0.35))
    art = Image.alpha_composite(Image.alpha_composite(art, halo), crab)

    rim = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(rim).rounded_rectangle((30, 30, S - 30, S - 30), radius=226, outline=(70, 70, 70, 255), width=8)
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

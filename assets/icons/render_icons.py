"""Render every icon in two variants: <name>.png (Candy gradient, for text and menus) and <name>_w.png (white,
for primary / success / danger buttons). One line, no outline or fill, so it stays readable at 20-22 px.

usage (from assets/icons, needs resvg-py and pillow): python render_icons.py [out_dir] [size]
"""
import io
import pathlib
import re
import subprocess
import sys
import tempfile

import resvg_py
from PIL import Image, ImageChops

HERE = pathlib.Path(__file__).parent
C = 2048  # render canvas
WIDTH = 52  # line width in 512-canvas units
# dense icons get a lighter line so their gaps stay open at 20-22 px
WIDTHS = {"gradient": 38, "docs": 42, "trash": 44, "bubble": 44, "palette": 44, "wheel": 44, "warn": 48, "layers": 46,
          "gear": 46, "history": 46, "share": 46, "pipette": 46}
SOLID_STROKE = 26  # the "!" in warn is already filled: its stroke only rounds and thickens it
CANDY = ((0xFC, 0x5C, 0x7D), (0x6A, 0x82, 0xFB))  # the bot's Candy preset; >= 3:1 on both Discord themes


def line_mask(svg: str, width: int) -> Image.Image:
    svg = svg.replace('stroke-width="56"', f'stroke-width="{round(width * 1.35)}"')
    svg = svg.replace('stroke-width="36"', f'stroke-width="{width}"')
    svg = re.sub(r'data-solid="1"', f'data-solid="1" stroke-width="{SOLID_STROKE}"', svg)
    png = resvg_py.svg_to_bytes(svg_string=svg, width=C, height=C)
    return Image.open(io.BytesIO(bytes(png))).convert("RGBA").getchannel("A")


def gradient() -> Image.Image:
    """Top-left to bottom-right, the same on every icon."""
    g = Image.linear_gradient("L")  # 0 at the top, 255 at the bottom
    diag = ImageChops.add(g, g.rotate(90), scale=2.0).resize((C, C), Image.BILINEAR)  # (x + y) / 2
    first, second = (Image.new("RGBA", (C, C), (*c, 255)) for c in CANDY)
    return Image.composite(second, first, diag)


def square(img: Image.Image, box: tuple[int, int, int, int], size: int) -> Image.Image:
    """Crop to the drawn shape, center it in a transparent square without margins."""
    shape = img.crop(box)
    side = max(shape.size)
    out = Image.new("RGBA", (side, side))
    out.paste(shape, ((side - shape.width) // 2, (side - shape.height) // 2))
    return out.resize((size, size), Image.LANCZOS)


def main(out_dir: pathlib.Path, size: int) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    color, white = gradient(), Image.new("RGBA", (C, C), (255, 255, 255, 255))
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(HERE / "make_icons.py"), tmp], check=True, stdout=subprocess.DEVNULL)
        for svg in sorted(pathlib.Path(tmp).glob("*.svg")):
            mask = line_mask(svg.read_text(), WIDTHS.get(svg.stem, WIDTH))
            box = mask.getbbox()
            for suffix, fill in (("", color), ("_w", white)):
                icon = fill.copy()
                icon.putalpha(mask)
                square(icon, box, size).save(out_dir / f"{svg.stem}{suffix}.png", optimize=True)
            print(svg.stem)


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "png"), int(sys.argv[2]) if len(sys.argv) > 2 else 2000)

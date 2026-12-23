"""Fill the enclosed interiors of the sticker PNGs with a background image; the outside stays transparent.

usage: python fill_icons.py png-sticker fill.webp png-filled
"""
import io
import pathlib
import sys

import resvg_py
from PIL import Image, ImageChops, ImageDraw, ImageFilter

# Shapes whose interior is open to the outside (a gap in the outline) but should still be filled, 512-canvas units.
FILL_HINTS = {"history": '<circle cx="266" cy="256" r="178"/>'}
# Enclosed areas that stay empty (transparent).
NO_FILL = {"wheel": '<circle cx="256" cy="256" r="72"/>', "gear": '<circle cx="256" cy="256" r="62"/>'}


def render(svg: str) -> Image.Image:
    return Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=4096, height=4096))))


def shape_mask(stem: str, shapes: str, size: tuple[int, int]) -> Image.Image:
    """Mask of shapes drawn in 512-canvas units, mapped through the same crop as to_png.py."""
    svg = (src.parent / "svg-sticker" / f"{stem}.svg").read_text()
    box = render(svg).getchannel("A").getbbox()
    side = max(box[2] - box[0], box[3] - box[1])
    cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    crop = (cx - side // 2, cy - side // 2, cx - side // 2 + side, cy - side // 2 + side)
    hinted = render(svg.replace("</svg>", f'<g fill="#f00" stroke="none">{shapes}</g></svg>'))
    r, g, _, a = hinted.convert("RGBA").crop(crop).resize(size, Image.LANCZOS).split()
    return ImageChops.multiply(ImageChops.subtract(r, g), a).point(lambda v: 255 if v > 128 else 0)


src, bg_path, dst = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
dst.mkdir(parents=True, exist_ok=True)
for png in sorted(src.glob("*.png")):
    icon = Image.open(png).convert("RGBA")
    size = icon.size
    # transparent pixels not reachable from the border are the interior
    hole = icon.getchannel("A").point(lambda a: 255 if a < 128 else 0)
    padded = Image.new("L", (size[0] + 2, size[1] + 2), 255)
    padded.paste(hole, (1, 1))
    ImageDraw.floodfill(padded, (0, 0), 0)
    interior = padded.crop((1, 1, size[0] + 1, size[1] + 1))
    if png.stem in FILL_HINTS:
        interior = ImageChops.lighter(interior, ImageChops.multiply(shape_mask(png.stem, FILL_HINTS[png.stem], size), hole))
    # grow a little so the fill slides under the anti-aliased edge of the outline (no halo)
    interior = interior.filter(ImageFilter.MaxFilter(13))
    if png.stem in NO_FILL:
        interior = ImageChops.subtract(interior, shape_mask(png.stem, NO_FILL[png.stem], size))
    bg = Image.open(bg_path).convert("RGBA").resize(size, Image.LANCZOS)
    out = Image.new("RGBA", size)
    out.paste(bg, mask=interior)
    out.alpha_composite(icon)
    out.save(dst / png.name, optimize=True)
    print(png.stem)

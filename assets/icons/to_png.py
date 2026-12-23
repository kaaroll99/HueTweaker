"""Render each SVG big, crop to the drawn shape, center it in a transparent square of SIZE px."""
import io, pathlib, sys
import resvg_py
from PIL import Image

src, dst, size = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), int(sys.argv[3])
dst.mkdir(parents=True, exist_ok=True)
for svg in sorted(src.glob("*.svg")):
    data = resvg_py.svg_to_bytes(svg_string=svg.read_text(), width=4096, height=4096)
    img = Image.open(io.BytesIO(bytes(data))).convert("RGBA")
    shape = img.crop(img.getchannel("A").getbbox())
    side = max(shape.size)
    square = Image.new("RGBA", (side, side))
    square.paste(shape, ((side - shape.width) // 2, (side - shape.height) // 2))
    out = square.resize((size, size), Image.LANCZOS)
    assert out.getchannel("A").getbbox()[0] == 0 or out.getchannel("A").getbbox()[1] == 0  # touches an edge
    out.save(dst / f"{svg.stem}.png", optimize=True)
    print(svg.stem, shape.size)

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Puddle" / "static_src" / "brand"
FONTS = ROOT / "Puddle" / "assets" / "fonts"

PAPER = (246, 241, 232, 255)
FOREST = (30, 58, 50, 255)
CORAL = (225, 91, 61, 255)
INK = (23, 21, 18, 255)
MUTED = (111, 106, 97, 255)
TRANSPARENT = (0, 0, 0, 0)


def _draw_mark(size, background, arch, tag, hole, scale=4):
    """Render the arch + tag mark at `size`, supersampled for clean edges."""

    canvas_size = size * scale
    image = Image.new("RGBA", (canvas_size, canvas_size), background)

    def point(x, y):
        return (x * canvas_size / 64.0, y * canvas_size / 64.0)

    stroke = max(1, round(6.5 * canvas_size / 64.0))

    # The tag sits behind the arch, so the right leg covers its point.
    tag_layer = Image.new("RGBA", (canvas_size, canvas_size), TRANSPARENT)
    tag_draw = ImageDraw.Draw(tag_layer)
    tag_draw.polygon(
        [point(24, 36), point(40, 36), point(46, 43), point(40, 50), point(24, 50)],
        fill=tag,
    )
    hole_x, hole_y = point(28, 43)
    hole_radius = max(1, round(1.8 * canvas_size / 64.0))
    tag_draw.ellipse(
        [
            hole_x - hole_radius,
            hole_y - hole_radius,
            hole_x + hole_radius,
            hole_y + hole_radius,
        ],
        fill=hole,
    )
    # SVG uses rotate(-12) in a y-down coordinate system; Pillow's positive
    # rotation is counter-clockwise, which produces the same upward tilt.
    tag_layer = tag_layer.rotate(12, resample=Image.BICUBIC, center=point(32, 43))
    image.alpha_composite(tag_layer)

    draw = ImageDraw.Draw(image)
    draw.arc([point(16, 14), point(48, 46)], start=180, end=360, fill=arch, width=stroke)
    draw.line([point(16, 30), point(16, 56)], fill=arch, width=stroke)
    draw.line([point(48, 30), point(48, 56)], fill=arch, width=stroke)

    cap = stroke / 2.0
    for x, y in ((16, 30), (48, 30), (16, 56), (48, 56)):
        center_x, center_y = point(x, y)
        draw.ellipse(
            [center_x - cap, center_y - cap, center_x + cap, center_y + cap],
            fill=arch,
        )

    return image.resize((size, size), Image.LANCZOS)


def _font(name, size):
    path = FONTS / name
    if not path.exists():
        raise SystemExit(f"Missing font: {path}")
    return ImageFont.truetype(str(path), size)


def _og_image():
    width, height = 1200, 630
    image = Image.new("RGBA", (width, height), PAPER)
    mark = _draw_mark(220, TRANSPARENT, FOREST, CORAL, PAPER)
    image.alpha_composite(mark, (80, 205))

    draw = ImageDraw.Draw(image)
    display = _font("InstrumentSerif-Regular.ttf", 112)
    sans = _font("InterVariable.ttf", 40)
    small = _font("InterVariable.ttf", 24)

    draw.text((350, 205), "Passage", font=display, fill=FOREST)
    word_width = draw.textlength("Passage", font=display)
    draw.ellipse([350 + word_width + 10, 300, 350 + word_width + 28, 318], fill=CORAL)
    draw.rectangle([352, 342, 416, 346], fill=CORAL)
    draw.text((350, 374), "Good things, moving on.", font=sans, fill=INK)
    draw.text(
        (350, 438),
        "A peer-to-peer marketplace for buying and selling good things.",
        font=small,
        fill=MUTED,
    )

    image.convert("RGB").save(OUT / "og-image.png", format="PNG", optimize=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    icon = _draw_mark(512, FOREST, PAPER, CORAL, FOREST)
    icon.save(OUT / "icon-512.png", format="PNG", optimize=True)
    icon.resize((192, 192), Image.LANCZOS).save(
        OUT / "icon-192.png", format="PNG", optimize=True
    )

    _draw_mark(180, PAPER, FOREST, CORAL, PAPER).save(
        OUT / "apple-touch-icon.png", format="PNG", optimize=True
    )

    favicon = _draw_mark(512, PAPER, FOREST, CORAL, PAPER)
    favicon.save(
        OUT / "favicon.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48)],
    )

    _og_image()

    for name in (
        "icon-512.png",
        "icon-192.png",
        "apple-touch-icon.png",
        "favicon.ico",
        "og-image.png",
    ):
        path = OUT / name
        with Image.open(path) as result:
            print(f"{name}: {result.size[0]}x{result.size[1]}")


if __name__ == "__main__":
    main()

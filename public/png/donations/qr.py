"""Generate donation QR codes with a centered chain logo, then verify they decode."""
import os
import sys

import qrcode
import zxingcpp
from PIL import Image, ImageDraw, ImageFont
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer

OUT = sys.argv[1]
BTC_ADDRESS = "1ERyccKLgR58BCgCBjB9Gc7SFCuCpNF2jd"
EVM_ADDRESS = "0x95588Af254B66f766Ce79fCC2F3aA92A77C89f1c"
SS = 4  # supersampling factor for smooth logo edges


def bitcoin_logo(size: int) -> Image.Image:
    s = size * SS
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    # Orange "B" with two bars through top and bottom, rotated 14 degrees (official mark), no background
    glyph = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    g = ImageDraw.Draw(glyph)
    font = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", int(s * 0.84))
    l, t, r, b = g.textbbox((0, 0), "B", font=font)
    x, y = (s - (r - l)) / 2 - l + s * 0.01, (s - (b - t)) / 2 - t
    g.text((x, y), "B", font=font, fill="#F7931A")
    bw, bh = s * 0.07, s * 0.1
    for bx in (x + l + (r - l) * 0.22, x + l + (r - l) * 0.50):
        g.rectangle((bx, y + t - bh, bx + bw, y + t + 2), fill="#F7931A")
        g.rectangle((bx, y + b - 2, bx + bw, y + b + bh), fill="#F7931A")
    img.alpha_composite(glyph.rotate(-14, resample=Image.BICUBIC, center=(s / 2, s / 2)))
    return img.resize((size, size), Image.LANCZOS)


def ethereum_logo(size: int) -> Image.Image:
    s = size * SS
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    # Official diamond facets (256x417 artboard) in the classic grayscale colors, no background
    facets = [
        ([(128, 0), (128, 154), (256, 212)], "#343434"),
        ([(128, 0), (0, 212), (128, 154)], "#8C8C8C"),
        ([(128, 312), (128, 417), (256, 237)], "#3C3C3B"),
        ([(128, 417), (128, 312), (0, 237)], "#8C8C8C"),
        ([(128, 288), (256, 212), (128, 154)], "#141414"),
        ([(0, 212), (128, 288), (128, 154)], "#393939"),
    ]
    h = s * 0.92
    k = h / 417
    ox, oy = (s - 256 * k) / 2, (s - h) / 2
    draw = ImageDraw.Draw(img)
    for points, color in facets:
        draw.polygon([(ox + px * k, oy + py * k) for px, py in points], fill=color)
    return img.resize((size, size), Image.LANCZOS)


def make(data: str, logo_fn, path: str) -> Image.Image:
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_H, box_size=28, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    # Clear whole modules under the logo so the circle edge has no half-cut fragments
    n, box = qr.modules_count, qr.box_size
    radius = (n + 2 * qr.border) * 0.24 / 2 + 0.25
    centre = (n - 1) / 2
    for row in range(n):
        for col in range(n):
            if ((row - centre) ** 2 + (col - centre) ** 2) ** 0.5 < radius:
                qr.modules[row][col] = False
    img = qr.make_image(
        image_factory=StyledPilImage, module_drawer=RoundedModuleDrawer(), front_color=(17, 17, 17)
    ).convert("RGBA")
    w = img.size[0]
    # White circular pad + logo, ~24% of the code width (H level tolerates ~30% damage)
    pad = int(w * 0.24)
    logo = int(pad * 0.86)
    c = w // 2
    ImageDraw.Draw(img).ellipse((c - pad // 2, c - pad // 2, c + pad // 2, c + pad // 2), fill="white")
    img.alpha_composite(logo_fn(logo), (c - logo // 2, c - logo // 2))
    # Rounded white card with transparent corners, so it looks clean in GitHub dark mode too
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, w - 1), radius=int(w * 0.06), fill=255)
    img.putalpha(mask)
    img.save(path, optimize=True)
    print(f"{os.path.basename(path)}: version {qr.version}, {w}x{w}px, payload {data!r}")
    return img


def verify(img: Image.Image, expected: str) -> None:
    flat = Image.new("RGB", img.size, "white")
    flat.paste(img, mask=img.split()[3])
    for px in (img.size[0], 400, 240, 160, 120):
        test = flat.resize((px, px), Image.LANCZOS)
        results = zxingcpp.read_barcodes(test)
        got = [r.text for r in results]
        status = "OK " if got == [expected] else "FAIL"
        print(f"   {status} decode @ {px:>4}px -> {got}")
        if status == "FAIL":
            raise SystemExit(f"decode mismatch at {px}px")


os.makedirs(OUT, exist_ok=True)
for name, data, fn in (
    ("bitcoin.png", f"bitcoin:{BTC_ADDRESS}", bitcoin_logo),
    ("evm.png", EVM_ADDRESS, ethereum_logo),
):
    verify(make(data, fn, os.path.join(OUT, name)), data)

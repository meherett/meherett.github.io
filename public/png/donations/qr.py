"""Generate donation QR codes without a logo, then verify they decode."""
import os
import sys

import qrcode
import zxingcpp
from PIL import Image, ImageDraw
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers.pil import RoundedModuleDrawer

OUT = sys.argv[1]
BTC_ADDRESS = "1ERyccKLgR58BCgCBjB9Gc7SFCuCpNF2jd"
EVM_ADDRESS = "0x95588Af254B66f766Ce79fCC2F3aA92A77C89f1c"


def make(data: str, path: str) -> Image.Image:
    # No logo covers any modules, so M level (~15% recovery) is enough and keeps the code less dense
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=28, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(
        image_factory=StyledPilImage, module_drawer=RoundedModuleDrawer(), front_color=(17, 17, 17)
    ).convert("RGBA")
    w = img.size[0]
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
for name, data in (
    ("bitcoin.png", BTC_ADDRESS),
    ("evm.png", EVM_ADDRESS),
):
    verify(make(data, os.path.join(OUT, name)), data)

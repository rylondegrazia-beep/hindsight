#!/usr/bin/env python3
"""Phone-post kits that need no new AI images.

E2: a tips carousel (text slides in the brand colors).
E3: an "A or B" outfit carousel built from existing product photos.

Usage: python phone_kits.py   (writes phone/E2-*/ and phone/E3-*/)
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from engine import get_font, wrap

HERE = Path(__file__).resolve().parent
W, H = 1080, 1920
ORANGE, CREAM, INK = (222, 91, 42), (251, 241, 225), (30, 30, 30)


def text_block(d, text, font, y, color, max_w=W - 180, line_gap=1.2):
    for line in wrap(text, font, max_w):
        d.text(((W - font.getlength(line)) / 2, y), line, font=font, fill=color)
        y += int(font.size * line_gap)
    return y


def tip_slide(num, title, body, total):
    im = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 26], fill=ORANGE)
    d.ellipse([W // 2 - 95, 430, W // 2 + 95, 620], fill=ORANGE)
    nf = get_font(120)
    d.text(((W - nf.getlength(str(num))) / 2, 455), str(num), font=nf, fill=CREAM)
    y = text_block(d, title, get_font(84), 720, INK)
    text_block(d, body, get_font(52), y + 50, (80, 70, 60), line_gap=1.35)
    sf = get_font(36)
    tag = f"{num}/{total}  ·  @heart.and.hanger"
    d.text(((W - sf.getlength(tag)) / 2, H - 170), tag, font=sf, fill=(150, 130, 110))
    return im


def cover_slide(lines, sub):
    im = Image.new("RGB", (W, H), ORANGE)
    d = ImageDraw.Draw(im)
    y = 560
    for line in lines:
        y = text_block(d, line, get_font(88), y, CREAM, line_gap=1.15)
    text_block(d, sub, get_font(50), y + 60, (255, 225, 205))
    return im


def make_e2(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    tips = [
        ("Read the reviews with photos",
         "Real buyers' photos show the true color, fabric and fit, not just the seller's pictures."),
        ("Check the size chart, not just S/M/L",
         "Measure a piece you already own that fits well and compare the numbers."),
        ("Look at the rating and the reviews",
         "A high rating from lots of reviews usually means fewer surprises."),
        ("Know the return policy first",
         "Check the shipping and return details on the product page before you order."),
        ("Compare before you checkout",
         "Search the product name and compare a few listings. The same item is often sold by more than one shop."),
    ]
    slides = [cover_slide(["5 things to check", "before buying clothes", "on TikTok Shop"],
                          "Save this for your next order")]
    slides += [tip_slide(i, t, b, len(tips)) for i, (t, b) in enumerate(tips, start=1)]
    end = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(end)
    y = text_block(d, "Which one do you always skip?", get_font(92), 700, CREAM)
    text_block(d, "Tell me below, and follow for daily finds", get_font(52), y + 50, (230, 200, 180))
    slides.append(end)
    for i, s in enumerate(slides, start=1):
        s.save(out / f"slide-{i}.jpg", quality=92)
    (out / "caption.txt").write_text(
        "5 things to check before buying clothes on TikTok Shop 🛍️ Save this for your next order. "
        "Which one do you always skip? 👇 #tiktokshop #tiktokshopfinds #shoppingtips #fashionfinds #outfitideas\n",
        encoding="utf-8")


def fit(path, w, h):
    return ImageOps.fit(Image.open(path).convert("RGB"), (w, h), Image.LANCZOS, centering=(0.5, 0.45))


def label(d, text, x_center, y, size=64):
    f = get_font(size)
    d.text((x_center - f.getlength(text) / 2, y), text, font=f, fill="white",
           stroke_width=6, stroke_fill="black")


def make_e3(out: Path, img: dict):
    out.mkdir(parents=True, exist_ok=True)
    half = W // 2
    cover = Image.new("RGB", (W, H), CREAM)
    cover.paste(fit(img["leopard"], half - 6, H), (0, 0))
    cover.paste(fit(img["cardigan"], half - 6, H), (half + 6, 0))
    d = ImageDraw.Draw(cover)
    label(d, "A", half // 2, 140, 150)
    label(d, "B", half + half // 2, 140, 150)
    f = get_font(86)
    for k, line in enumerate(["Which winter", "outfit are you", "wearing?"]):
        d.text(((W - f.getlength(line)) / 2, 1250 + k * 100), line, font=f, fill="white",
               stroke_width=7, stroke_fill="black")

    def outfit(top, acc, letter, name_top, name_acc):
        im = Image.new("RGB", (W, H), CREAM)
        im.paste(fit(top, W, 1240), (0, 0))
        im.paste(fit(acc, W, 668), (0, 1252))
        dd = ImageDraw.Draw(im)
        label(dd, f"Outfit {letter}", W // 2, 90, 96)
        label(dd, name_top, W // 2, 1110, 58)
        label(dd, name_acc, W // 2, 1290, 58)
        return im

    a = outfit(img["leopard"], img["boots"], "A", "Leopard fleece pullover", "Faux fur lined boots")
    b = outfit(img["cardigan"], img["choker"], "B", "Striped cardigan", "Gold chain choker")
    end = Image.new("RGB", (W, H), ORANGE)
    dd = ImageDraw.Draw(end)
    y = text_block(dd, "A or B?", get_font(150), 640, CREAM)
    text_block(dd, "Comment your pick. Search the names on TikTok Shop", get_font(54), y + 60, (255, 225, 205))
    for i, s in enumerate([cover, a, b, end], start=1):
        s.save(out / f"slide-{i}.jpg", quality=92)
    (out / "caption.txt").write_text(
        "Which winter outfit are you wearing, A or B? 👇 A: leopard fleece pullover + faux fur lined boots. "
        "B: striped cardigan + gold chain choker. Photos are AI-generated; the products are real. "
        "Search the names on TikTok Shop. #tiktokshop #winteroutfits #outfitideas #fashionfinds #tiktokshopfinds\n",
        encoding="utf-8")


if __name__ == "__main__":
    imgs = {k: HERE / "images" / v / "01.jpg" for k, v in {
        "leopard": "leopard-fleece", "cardigan": "striped-cardigan",
        "boots": "furlined-boots", "choker": "gold-choker"}.items()}
    make_e2(HERE / "phone" / "E2-shopping-tips")
    make_e3(HERE / "phone" / "E3-a-or-b-outfit", imgs)
    print("kits written")

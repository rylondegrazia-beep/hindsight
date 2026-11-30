#!/usr/bin/env python3
"""TikTok Shop carousel engine.

Turns a product list (exported from a research site such as FastMoss or
Kalodata, or typed by hand) into ready-to-post TikTok carousel drafts:
slides, caption, hashtags, image prompts and a posting checklist.

Everything here is plain Python + Pillow (and ffmpeg for the optional video
mode), so a daily run costs no AI usage. AI is only needed for the parts
the script can't do: picking which products to try and making the product
photos (see the image prompts in each draft's prompts.txt).

Usage:
    python engine.py rank                 # score and rank products.csv
    python engine.py run                  # make today's drafts (rank+plan+render)
    python engine.py run --video          # also make an MP4 slideshow with SFX
    python engine.py run --count 3 --date 2026-12-01
    python engine.py mark-posted DRAFT_DIR  # record a draft as posted
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps
except ImportError:  # pragma: no cover - only hit on a machine without Pillow
    sys.exit("Pillow is required: pip install pillow")

HERE = Path(__file__).resolve().parent
W, H = 1080, 1920

TREND_MULT = {"up": 1.3, "flat": 1.0, "down": 0.7, "": 1.0}

# Hooks only use facts from the CSV row. {price} and {units} are skipped
# automatically when the row doesn't have them.
HOOKS = [
    "TikTok made me buy it: {short_name}",
    "Stop scrolling if you need a new {category}",
    "POV: you finally found the perfect {category}",
    "I can't believe this {category} is only ${price}",
    "{n_features} reasons this {short_name} is selling out",
    "The {category} everyone is buying right now",
    "Rating the {short_name} so you don't have to",
    "{units}+ people bought this {short_name} last week",
]

SCENES = [
    "worn or used by a real person in a bright bedroom, mirror selfie angle",
    "flat lay on a neutral bedsheet, top-down, soft morning light",
    "close-up detail shot showing texture and quality",
    "lifestyle shot outdoors on a city sidewalk, golden hour",
    "on a clean desk or shelf next to everyday items for scale",
]

CTAS = [
    "Tap the orange cart to get yours",
    "Link is in the product tab",
    "Grab it before it sells out again",
]


# ---------------------------------------------------------------- data ----

@dataclass
class Product:
    id: str
    name: str
    short_name: str
    category: str
    price: float | None
    commission_rate: float | None
    units_sold_7d: int | None
    trend: str
    features: list[str]
    image_desc: str
    product_url: str
    score: float = 0.0

    @property
    def commission_per_sale(self) -> float:
        if self.price is None or self.commission_rate is None:
            return 0.0
        return self.price * self.commission_rate


def _num(value: str, cast=float):
    value = (value or "").strip().replace("$", "").replace(",", "").replace("%", "")
    if not value:
        return None
    try:
        return cast(float(value))
    except ValueError:
        return None


def load_products(path: Path) -> list[Product]:
    products = []
    with path.open(newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if not (row.get("name") or "").strip():
                continue
            rate = _num(row.get("commission_rate", ""))
            if rate is not None and rate > 1:  # "15" means 15%
                rate /= 100
            name = row["name"].strip()
            products.append(Product(
                id=(row.get("id") or slugify(name)).strip(),
                name=name,
                short_name=(row.get("short_name") or name).strip(),
                category=(row.get("category") or "find").strip().lower(),
                price=_num(row.get("price", "")),
                commission_rate=rate,
                units_sold_7d=_num(row.get("units_sold_7d", ""), int),
                trend=(row.get("trend") or "").strip().lower(),
                features=[x.strip() for x in (row.get("features") or "").split("|") if x.strip()],
                image_desc=(row.get("image_desc") or name).strip(),
                product_url=(row.get("product_url") or "").strip(),
            ))
    return products


def rank(products: list[Product]) -> list[Product]:
    """Expected commission this week, nudged by trend direction."""
    for p in products:
        units = p.units_sold_7d or 0
        p.score = round(units * p.commission_per_sale * TREND_MULT.get(p.trend, 1.0), 2)
    return sorted(products, key=lambda p: p.score, reverse=True)


# --------------------------------------------------------------- state ----

def load_state(path: Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"posts": [], "hook_cursor": 0}


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def recently_used(state: dict, today: dt.date, cooldown_days: int) -> set[str]:
    cutoff = today - dt.timedelta(days=cooldown_days)
    return {
        p["product_id"] for p in state["posts"]
        if dt.date.fromisoformat(p["date"]) > cutoff
    }


# ---------------------------------------------------------------- plan ----

@dataclass
class Plan:
    product: Product
    hook: str
    slides: list[dict] = field(default_factory=list)  # {"text", "kind", "prompt"}
    caption: str = ""


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "post"


def fmt_price(price: float) -> str:
    return f"{price:.0f}" if float(price).is_integer() else f"{price:.2f}"


def pick_hook(p: Product, cursor: int) -> tuple[str, int]:
    facts = {
        "short_name": p.short_name,
        "category": p.category,
        "price": fmt_price(p.price) if p.price is not None else None,
        "units": f"{p.units_sold_7d:,}" if p.units_sold_7d else None,
        "n_features": len(p.features) if len(p.features) >= 3 else None,
    }
    for step in range(len(HOOKS)):
        i = (cursor + step) % len(HOOKS)
        needed = re.findall(r"{(\w+)}", HOOKS[i])
        if all(facts.get(k) is not None for k in needed):
            return HOOKS[i].format(**facts), i + 1
    return p.short_name, cursor + 1


def image_prompt(p: Product, scene: str) -> str:
    return (
        f"Photorealistic vertical 9:16 photo of {p.image_desc}, {scene}. "
        "Match the product exactly as in the attached seller photos: same color, "
        "shape, logo placement and materials. Natural lighting, shot on a phone, "
        "no text, no watermarks, no extra products."
    )


def make_plan(p: Product, hook: str, cfg: dict, index: int) -> Plan:
    plan = Plan(product=p, hook=hook)
    scenes = SCENES[index % len(SCENES):] + SCENES[:index % len(SCENES)]
    plan.slides.append({"kind": "hook", "text": hook, "prompt": image_prompt(p, scenes[0])})
    for i, feat in enumerate(p.features[: cfg.get("max_feature_slides", 3)]):
        plan.slides.append({
            "kind": "feature", "text": feat,
            "prompt": image_prompt(p, scenes[(i + 1) % len(scenes)]),
        })
    if p.price is not None:
        plan.slides.append({
            "kind": "price", "text": f"Only ${fmt_price(p.price)}",
            "subtext": "price when posted, check the cart for today's price",
            "prompt": image_prompt(p, scenes[-1]),
        })
    plan.slides.append({
        "kind": "cta", "text": CTAS[index % len(CTAS)],
        "prompt": image_prompt(p, scenes[0]),
    })

    tags = list(cfg.get("base_hashtags", []))
    tags.append("#" + re.sub(r"[^a-z0-9]", "", p.category))
    tags = list(dict.fromkeys(t for t in tags if len(t) > 1))
    first_feature = f" {p.features[0]}." if p.features else ""
    disclosure = cfg.get("disclosure", "").strip()
    plan.caption = " ".join(x for x in [
        f"{hook}.{first_feature}", cfg.get("caption_cta", ""), " ".join(tags), disclosure,
    ] if x).strip()
    return plan


# -------------------------------------------------------------- render ----

FONT_CANDIDATES = [
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/seguibl.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]


def get_font(size: int, cfg: dict | None = None) -> ImageFont.FreeTypeFont:
    paths = ([cfg["font"]] if cfg and cfg.get("font") else []) + FONT_CANDIDATES
    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def wrap(text: str, font, max_width: int) -> list[str]:
    words, lines, line = text.split(), [], ""
    for word in words:
        trial = f"{line} {word}".strip()
        if font.getlength(trial) <= max_width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def find_image(images_dir: Path, product_id: str, n: int) -> Path | None:
    folder = images_dir / product_id
    if not folder.is_dir():
        return None
    files = sorted(
        f for f in folder.iterdir()
        if f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    )
    if not files:
        return None
    exact = [f for f in files if f.stem in {f"{n}", f"{n:02d}", f"slide{n}"}]
    return exact[0] if exact else files[(n - 1) % len(files)]


def background(img_path: Path | None, seed: int) -> Image.Image:
    if img_path:
        im = Image.open(img_path).convert("RGB")
        return ImageOps.fit(im, (W, H), Image.LANCZOS)
    # Placeholder gradient so drafts render before photos exist.
    palettes = [((24, 24, 38), (88, 56, 140)), ((18, 40, 48), (32, 128, 120)),
                ((48, 20, 30), (170, 70, 70)), ((20, 30, 60), (60, 110, 200))]
    top, bottom = palettes[seed % len(palettes)]
    grad = Image.new("RGB", (1, H))
    for y in range(H):
        t = y / (H - 1)
        grad.putpixel((0, y), tuple(int(a + (b - a) * t) for a, b in zip(top, bottom)))
    return grad.resize((W, H))


def render_slide(slide: dict, bg: Image.Image, cfg: dict, placeholder: bool) -> Image.Image:
    im = bg.copy()
    # Soft dark band behind the text keeps it readable on busy photos.
    band = Image.new("L", (W, H), 0)
    bd = ImageDraw.Draw(band)
    bd.rectangle([0, int(H * 0.16), W, int(H * 0.48)], fill=120)
    band = band.filter(ImageFilter.GaussianBlur(80))
    im = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), im, band)

    d = ImageDraw.Draw(im)
    size = 92 if slide["kind"] in {"hook", "price"} else 78
    font = get_font(size, cfg)
    lines = wrap(slide["text"], font, W - 160)
    while len(lines) > 4 and size > 52:
        size -= 6
        font = get_font(size, cfg)
        lines = wrap(slide["text"], font, W - 160)
    line_h = int(size * 1.18)
    y = int(H * 0.32) - (line_h * len(lines)) // 2
    for line in lines:
        x = (W - font.getlength(line)) / 2
        d.text((x, y), line, font=font, fill="white",
               stroke_width=max(4, size // 14), stroke_fill="black")
        y += line_h

    if slide.get("subtext"):
        sf = get_font(40, cfg)
        for line in wrap(slide["subtext"], sf, W - 200):
            d.text(((W - sf.getlength(line)) / 2, y + 20), line, font=sf,
                   fill=(235, 235, 235), stroke_width=3, stroke_fill="black")
            y += 52

    if placeholder:
        pf = get_font(34, cfg)
        note = "PLACEHOLDER - add product photo (see prompts.txt)"
        d.text(((W - pf.getlength(note)) / 2, H - 260), note, font=pf,
               fill=(255, 220, 90), stroke_width=2, stroke_fill="black")
    return im


def render_plan(plan: Plan, out_dir: Path, images_dir: Path, cfg: dict, index: int) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for n, slide in enumerate(plan.slides, start=1):
        img = find_image(images_dir, plan.product.id, n)
        im = render_slide(slide, background(img, index), cfg, placeholder=img is None)
        path = out_dir / f"{n:02d}.png"
        im.save(path, optimize=True)
        paths.append(path)
    return paths


# --------------------------------------------------------------- video ----

def find_sfx(sfx_dir: Path, keyword: str) -> Path | None:
    hits = sorted(sfx_dir.glob(f"*{keyword}*.mp3"))
    return hits[0] if hits else None


def render_video(plan: Plan, slides: list[Path], out: Path, sfx_dir: Path,
                 sec_per_slide: float = 2.6) -> Path:
    """Slideshow MP4: pop on each change, ka-ching on the price, ding on the CTA."""
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found on PATH")
    durs = [sec_per_slide + 0.6 if i == 0 else sec_per_slide for i in range(len(slides))]
    total = sum(durs)
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
    for path, d in zip(slides, durs):
        cmd += ["-loop", "1", "-t", f"{d:.2f}", "-i", str(path)]

    cues = []  # (sfx path, start seconds)
    t = 0.0
    pop = find_sfx(sfx_dir, "bubble-pop")
    for i, (slide, d) in enumerate(zip(plan.slides, durs)):
        if i > 0 and pop:
            cues.append((pop, t))
        if slide["kind"] == "price":
            ka = find_sfx(sfx_dir, "kaching")
            if ka:
                cues.append((ka, t + 0.15))
        if slide["kind"] == "cta":
            ding = find_sfx(sfx_dir, "ding")
            if ding:
                cues.append((ding, t + 0.2))
        t += d
    for path, _ in cues:
        cmd += ["-i", str(path)]

    n = len(slides)
    vf = "".join(f"[{i}:v]scale={W}:{H},setsar=1,fps=30,format=yuv420p[v{i}];" for i in range(n))
    vf += "".join(f"[v{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[vout]"
    af = f"anullsrc=r=44100:cl=stereo,atrim=0:{total:.2f}[base];"
    for k, (_, start) in enumerate(cues):
        ms = int(start * 1000)
        af += f"[{n + k}:a]aresample=44100,volume=0.55,adelay={ms}|{ms}[s{k}];"
    mix_in = "[base]" + "".join(f"[s{k}]" for k in range(len(cues)))
    af += f"{mix_in}amix=inputs={len(cues) + 1}:duration=first:normalize=0[aout]"

    out.parent.mkdir(parents=True, exist_ok=True)
    cmd += ["-filter_complex", vf + ";" + af, "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.2f}", "-movflags", "+faststart",
            str(out)]
    subprocess.run(cmd, check=True)
    return out


# -------------------------------------------------------------- drafts ----

READY_TEMPLATE = """\
# {title}

Product: {name}
Product link: {url}
Score: {score} (whole market's commission pool last week: units sold x commission per sale x trend; not your earnings)
Status: DRAFT, not posted. Post only after Rylon's OK.

## Caption (copy this)

{caption}

## Before posting
- [ ] Swap any PLACEHOLDER slide for a real or AI photo (prompts in prompts.txt,
      use the seller's own product photos as the reference image)
- [ ] Every photo matches the real product: color, shape, logo, size
- [ ] Every slide claim is in the product listing (no made-up features)
- [ ] Price still matches the cart
- [ ] AI-made photos: turn on TikTok's "AI-generated content" label
- [ ] Add the product link in the TikTok app (Add link > Products)
- [ ] After posting: python engine.py mark-posted "{draft_dir}"
"""


def write_draft(plan: Plan, out_dir: Path, slides: list[Path], video: Path | None) -> None:
    p = plan.product
    (out_dir / "caption.txt").write_text(plan.caption + "\n", encoding="utf-8")
    prompts = [f"Slide {i:02d} ({s['kind']}): \"{s['text']}\"\n{textwrap.fill(s['prompt'], 88)}\n"
               for i, s in enumerate(plan.slides, start=1)]
    (out_dir / "prompts.txt").write_text("\n".join(prompts), encoding="utf-8")
    (out_dir / "plan.json").write_text(json.dumps({
        "product_id": p.id, "product": p.name, "hook": plan.hook, "score": p.score,
        "caption": plan.caption, "slides": plan.slides,
        "files": [s.name for s in slides] + ([video.name] if video else []),
    }, indent=2), encoding="utf-8")
    (out_dir / "READY.md").write_text(READY_TEMPLATE.format(
        title=plan.hook, name=p.name, url=p.product_url or "(add from TikTok Shop)",
        score=p.score, caption=plan.caption, draft_dir=out_dir,
    ), encoding="utf-8")


# ----------------------------------------------------------------- cli ----

def load_config(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def cmd_rank(args, cfg) -> None:
    ranked = rank(load_products(Path(args.products)))
    print(f"{'#':>2}  {'score':>9}  {'$/sale':>6}  {'units':>6}  trend  product")
    for i, p in enumerate(ranked, start=1):
        print(f"{i:>2}  {p.score:>9.2f}  {p.commission_per_sale:>6.2f}  "
              f"{(p.units_sold_7d or 0):>6}  {p.trend or '-':<5}  {p.name}")


def cmd_run(args, cfg) -> list[Path]:
    today = dt.date.fromisoformat(args.date) if args.date else dt.date.today()
    state_path = Path(args.state)
    state = load_state(state_path)
    ranked = rank(load_products(Path(args.products)))
    skip = recently_used(state, today, cfg.get("cooldown_days", 7))
    picks = [p for p in ranked if p.id not in skip and p.score > 0]
    picks = picks[: args.count or cfg.get("drafts_per_day", 3)]
    if not picks:
        print("No products to draft: add rows to the CSV or wait out the cooldown.")
        return []

    root = Path(args.out) / today.isoformat()
    made = []
    cursor = state.get("hook_cursor", 0)
    for i, p in enumerate(picks):
        hook, cursor = pick_hook(p, cursor)
        plan = make_plan(p, hook, cfg, index=len(state["posts"]) + i)
        out_dir = root / f"{i + 1:02d}-{slugify(p.short_name)}"
        slides = render_plan(plan, out_dir, Path(args.images), cfg, index=i)
        video = None
        if args.video:
            video = render_video(plan, slides, out_dir / "slideshow.mp4", Path(args.sfx))
        write_draft(plan, out_dir, slides, video)
        made.append(out_dir)
        print(f"draft: {out_dir}  ({len(slides)} slides{', video' if video else ''})")
    state["hook_cursor"] = cursor
    save_state(state_path, state)
    return made


def cmd_mark_posted(args, cfg) -> None:
    draft = Path(args.draft)
    plan = json.loads((draft / "plan.json").read_text(encoding="utf-8"))
    state_path = Path(args.state)
    state = load_state(state_path)
    state["posts"].append({
        "date": dt.date.today().isoformat(), "product_id": plan["product_id"],
        "hook": plan["hook"], "draft": str(draft),
    })
    save_state(state_path, state)
    print(f"marked posted: {plan['product']} (cooldown {cfg.get('cooldown_days', 7)} days)")


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(HERE / "config.json"))
    ap.add_argument("--products", default=str(HERE / "products.csv"))
    ap.add_argument("--images", default=str(HERE / "images"))
    ap.add_argument("--out", default=str(HERE / "drafts"))
    ap.add_argument("--state", default=str(HERE / "state" / "history.json"))
    ap.add_argument("--sfx", default=str(HERE.parent))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("rank")
    run = sub.add_parser("run")
    run.add_argument("--count", type=int)
    run.add_argument("--date")
    run.add_argument("--video", action="store_true")
    mp = sub.add_parser("mark-posted")
    mp.add_argument("draft")
    args = ap.parse_args(argv)

    if args.cmd != "mark-posted" and not Path(args.products).exists():
        example = HERE / "products.example.csv"
        sys.exit(f"{args.products} not found. Copy {example.name} to products.csv "
                 "and fill it from your product research export.")
    cfg = load_config(Path(args.config))
    {"rank": cmd_rank, "run": cmd_run, "mark-posted": cmd_mark_posted}[args.cmd](args, cfg)


if __name__ == "__main__":
    main()

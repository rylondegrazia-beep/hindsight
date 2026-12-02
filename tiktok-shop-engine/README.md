# TikTok Shop carousel engine

Set up for **@quilcoin** (fashion affiliate account since 2026-11-30) in
`config.json`. Its first post was a numbered "Which number are you getting?"
winter-outfit carousel, and `run --roundup` makes that format automatically.

This is the "engine" approach from the TikTok we analyzed: Claude writes the
scripts once, then the scripts make the posts. A daily run uses no AI usage.

```
products.csv  ->  rank  ->  plan (hook, slides, caption)  ->  render slides  ->  drafts/DATE/NN-product/
                                                                (optional MP4 with the repo's sound effects)
```

AI is only needed for two things the script can't do:

1. **Picking products:** fill `products.csv` from a research site (FastMoss,
   Kalodata or similar: top sellers this week in your country).
2. **Product photos:** each draft's `prompts.txt` has one image prompt per
   slide for ChatGPT or Gemini. Attach the seller's real product photos as the
   reference so the result matches the actual product. Save results to
   `images/<product id>/01.jpg, 02.jpg, ...` and re-run. Until then, slides
   render on a placeholder background marked PLACEHOLDER.

## Daily use

```bash
pip install pillow                      # once; ffmpeg is only needed for --video
cp products.example.csv products.csv    # once, then replace the EXAMPLE rows
python engine.py rank                   # see which products score highest
python engine.py run --roundup          # one numbered "which number?" carousel (roundup_size items)
python engine.py run                    # single-product drafts (drafts_per_day in config.json)
python engine.py run --video            # also make slideshow.mp4 with SFX
python engine.py mark-posted drafts/2026-12-01/01-velour-track-set
python -m unittest test_engine.py       # tests
```

Each draft folder has the slides (`01.png`...), `caption.txt`, `prompts.txt`,
`plan.json` and a `READY.md` checklist. **Nothing posts automatically.** A
person posts each draft in the TikTok app, because that's where the product
link gets added.

## Link modes (`link_mode` in config.json)

- `search` (current): the account can't add product links yet. TikTok Shop
  has a minimum follower count for affiliate links; check Creator Center for
  the current number. Captions name each product so viewers can search for it,
  and the CTA slide says "Search the name on TikTok Shop". These posts build
  the audience.
- `cart`: switch once product links unlock. The CTA changes to "Tap the orange
  cart", and READY.md asks for the product link to be added.

## products.csv columns

| column | example | notes |
|---|---|---|
| id | velour-set-brown | folder name under `images/` |
| name / short_name | Women's velour track suit set / velour track set | short_name goes in hooks |
| category | tracksuit | becomes a hashtag |
| price | 39.99 | |
| commission_rate | 15% or 0.15 | |
| units_sold_7d | 4200 | market-wide, from your research site |
| trend | up / flat / down | |
| features | Soft velour\|Zip hoodie\|6 colors | `\|`-separated, **copied from the listing** |
| image_desc | a brown velour zip hoodie and flare pants set | goes into image prompts |
| product_url | | |

`products.example.csv` contains made-up EXAMPLE rows, for testing only.

**Score** = units sold last week × commission per sale × trend (up 1.3,
flat 1.0, down 0.7). That's the market's commission pool, not your earnings.
It tells you where buyers already are.

## Rules the engine follows

- Slide text only uses facts from the CSV row. Hooks that need a missing fact
  (price, units) are skipped, and nothing is invented.
- Products marked posted cool down for `cooldown_days` (7) before they're
  drafted again. Hooks rotate across runs.
- READY.md reminds the poster to match photos to the real product, use TikTok's
  AI-generated label for AI photos, and re-check prices and sold counts. Set
  `disclosure` (e.g. `#affiliate`) when you switch to `cart` mode and start
  earning commission.

## Config (`config.json`)

`account_handle`, `link_mode`, `drafts_per_day`, `roundup_size`,
`roundup_category`, `scenes` (photo setups for image prompts), `ai_photo_note`,
`cooldown_days`, `max_feature_slides`, `caption_cta`, `base_hashtags`, `disclosure`, and `font` (blank picks Arial
Bold on Windows or DejaVu Sans Bold on Linux).

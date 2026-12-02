# Daily Cart Finds: operating plan (decided 2026-12-01)

**Goal:** grow a faceless, AI-run TikTok Shop fashion account until it qualifies for affiliate
product links, then earn commission. Until it qualifies, every post exists to win followers.

## Decisions
| What | Decision | Why |
|---|---|---|
| Brand | Daily Cart Finds, @dailycartfinds (formerly @quilcoin), orange cart and hanger logo | Says "TikTok Shop" and "daily" in 3 words, no face needed |
| Niche | Affordable women's fashion finds, following the season (winter now) | Breakout research shows the strongest demand there |
| Main format | Numbered "Which number are you getting?" roundup of 4 breakout products | Listicles with a number win, and the question drives comments |
| Output | 1 kit a day: a ~12 s video ad (zoom, sound effects) and the same slides as JPEG photos | Alternate days: video on odd days, photo carousel on even days. TikTok adds trending music to photo posts automatically |
| Post time | 7:00 PM Central every day | The kit arrives at 12:47 PM. Evening is the usual peak. Adjust after 2 weeks of data |
| Claims | Only what the research shows ("blowing up on TikTok"). No stock, price or sales claims without data | Keeps the account safe and honest |
| AI disclosure | TikTok's AI-generated label on every post, plus "AI-styled" in the bio and captions | Required for realistic AI images |
| Budget | Up to 100 vidIQ credits a day. Photos stop below 250 credits. No other paid tools | ~900 credits left, renews Dec 29 |
| Feedback loop | Every Monday the daily run checks the account's last 10 posts (views, likes) and changes the next week's themes, hooks and format to match | Spend more on what works |

## Growth tuning (2026-12-01)
- Videos are about 12 s (a 2.4 s hook, then 1.9 s per slide). Short videos get watched to the end and replayed, which TikTok rewards.
- The last slide says "Comment your number below", since comments push reach. The subtext tells viewers to search the names on TikTok Shop.
- The caption opens with search words ("Winter finds on TikTok Shop: which number are you getting?"), and there are 5 hashtags: #tiktokshop #tiktokshopfinds #outfitideas #fashionfinds plus the theme.
- Posting: vidIQ drafts each post, Rylon replies "post it", and it goes out at 7 PM Central as Public with comments on, the AI-generated label on, and Rylon's music-usage confirmation.

## Video v2 (2026-12-01): the default ad format
Each product photo becomes a 4 s AI motion clip (vidiq_generate_video, minimax-h3, 768p, startFrameUrl =
the photo's imageUrl, 20 credits each). The voiceover is one vidiq_voiceover_generate call with scriptLines
(hook / "Number one: ..." x4 / "Which number are you getting? Comment below!") in Jessica's voice (config
video_v2.voice_id, about 14 credits). vidiq_compose (about 5 credits) puts it together: the hook on a Ken Burns
photo, one clip per item timed to its voiceover line, a CTA card, number titles as text overlays,
captions "none", and the saved music track (video_v2.music_url) ducked under the voice. About 100 credits
per ad including the photos. Compose output is 1080x1920 upscaled from 768p clips.

## Account diagnosis (2026-12-02): reach is throttled at the account level
Every post since Nov 29 has 0-3 views: the 19 story videos, the Nov 30 carousel, the Dec 1 "Day 1/12" video, and the
Dec 1 v2 ad posted through vidIQ. The PC team checked TikTok Studio. Cause: a spam-like first day (account made
Nov 29, 19 web uploads, 5 of them within 4 minutes, no normal use) and reused YouTube Shorts. The first 4 uploads got
94/71/35/6 For You views, then everything dropped to 0. Ruled out: private account, business account, web warnings.
**Rules until reach returns:** no web or API posting (vidIQ publishing included); the cloud daily run is disabled.
Rylon posts 1 a day from the phone app, 5:30-9:30 PM CT, with an in-app sound (the PC team's E1-E4 test). Kits go in
phone/E<n>-<theme>/. Rylon also uses the app normally for 15 min a day, verifies phone and email, sets the photo in the app,
and screenshots Account status. **Gate around Dec 6:** if all 4 app posts are under 10 views, the account is likely burned,
so Rylon makes a fresh account on his phone and warms it up for 3 days before its first post (his decision).

## Milestones
1. Profile switched to Daily Cart Finds, and posts get views. If they're still at 0 after 48 h,
   check TikTok Studio for a restriction before posting more.
2. Reach TikTok Shop's affiliate follower minimum (see Creator Center > Requirements).
3. Apply for affiliate, then set config `link_mode` to `cart` and `disclosure` to `#affiliate`,
   and add product links.
4. Then: request free samples of winning products and add real try-on clips to the video ads.

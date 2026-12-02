"""Run with: python -m unittest test_engine.py"""
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

import engine

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE / "products.example.csv"


class EngineTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def run_engine(self, *extra):
        engine.main([
            "--products", str(EXAMPLE), "--images", str(self.tmp / "images"),
            "--out", str(self.tmp / "drafts"), "--state", str(self.tmp / "state.json"),
            *extra,
        ])

    def test_rank_orders_by_market_commission(self):
        ranked = engine.rank(engine.load_products(EXAMPLE))
        self.assertEqual(ranked[0].id, "example-tracksuit")  # top score in the example CSV
        self.assertEqual([p.score for p in ranked], sorted((p.score for p in ranked), reverse=True))
        self.assertAlmostEqual(ranked[0].commission_rate, 0.15)

    def test_hooks_skip_templates_missing_facts(self):
        p = engine.load_products(EXAMPLE)[0]
        p.price = None
        p.units_sold_7d = None
        for cursor in range(len(engine.HOOKS)):
            hook, _ = engine.pick_hook(p, cursor)
            self.assertNotIn("$", hook)
            self.assertNotIn("None", hook)

    def test_run_writes_complete_drafts(self):
        self.run_engine("run", "--count", "2", "--date", "2026-12-01")
        drafts = sorted((self.tmp / "drafts" / "2026-12-01").iterdir())
        self.assertEqual(len(drafts), 2)
        for d in drafts:
            for name in ["READY.md", "caption.txt", "prompts.txt", "plan.json", "01.png"]:
                self.assertTrue((d / name).exists(), f"{d.name}/{name}")
            with Image.open(d / "01.png") as im:
                self.assertEqual(im.size, (1080, 1920))
            plan = json.loads((d / "plan.json").read_text())
            self.assertEqual(plan["slides"][0]["kind"], "hook")
            self.assertEqual(plan["slides"][-1]["kind"], "cta")

    def test_posted_products_cool_down(self):
        self.run_engine("run", "--count", "1", "--date", "2026-12-01")
        first = next((self.tmp / "drafts" / "2026-12-01").iterdir())
        self.run_engine("mark-posted", str(first))
        self.run_engine("run", "--count", "1", "--date", "2026-12-02")
        second = next((self.tmp / "drafts" / "2026-12-02").iterdir())
        a = json.loads((first / "plan.json").read_text())["product_ids"]
        b = json.loads((second / "plan.json").read_text())["product_ids"]
        self.assertNotEqual(a, b)

    def test_roundup_numbers_items_and_cools_them_down(self):
        self.run_engine("run", "--roundup", "--count", "4", "--date", "2026-12-01")
        d = next((self.tmp / "drafts" / "2026-12-01").iterdir())
        plan = json.loads((d / "plan.json").read_text())
        items = [s for s in plan["slides"] if s["kind"] == "item"]
        self.assertEqual([s["text"][:2] for s in items], ["1.", "2.", "3.", "4."])
        self.assertEqual(len(plan["product_ids"]), 4)
        self.assertEqual(len(list(d.glob("*.png"))), 6)  # hook + 4 items + cta
        self.assertIn("2026-12-01", plan["caption"])
        self.run_engine("mark-posted", str(d))
        self.run_engine("run", "--count", "1", "--date", "2026-12-02")
        nxt = next((self.tmp / "drafts" / "2026-12-02").iterdir())
        self.assertNotIn(json.loads((nxt / "plan.json").read_text())["product_ids"][0],
                         plan["product_ids"])

    def test_video_has_audio_and_right_length(self):
        if not engine.shutil.which("ffmpeg"):
            self.skipTest("ffmpeg not installed")
        self.run_engine("run", "--count", "1", "--video", "--date", "2026-12-01")
        d = next((self.tmp / "drafts" / "2026-12-01").iterdir())
        out = engine.subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
             "-show_entries", "format=duration", "-of", "json", str(d / "slideshow.mp4")],
            capture_output=True, text=True, check=True)
        info = json.loads(out.stdout)
        self.assertEqual({s["codec_type"] for s in info["streams"]}, {"video", "audio"})
        self.assertGreater(float(info["format"]["duration"]), 10)


if __name__ == "__main__":
    unittest.main()

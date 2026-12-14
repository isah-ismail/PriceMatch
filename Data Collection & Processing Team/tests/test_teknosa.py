"""Offline Teknosa catalog and daily-price pipeline tests."""
import asyncio
import csv
import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scrapers"))
sys.path.insert(0, str(ROOT))
import common
import teknosa_tech_specs as teknosa
from price_match import build_price_history as history, build_price_sample as sample


PHONES = "cep-telefonu-c-100001"
PAGE = b"""
<ul data-plp-page="0">
  <li><div id="product-item" data-product-id="001" data-product-name="Apple iPhone 17 256GB Mavi"
    data-product-url="/iphone-p-001" data-product-ean="TKNS01|195950638851"
    data-insider-img="//cdn.example.org/001.jpg" data-product-brand="Apple"
    data-product-stock="N" data-product-price="81000.0" data-price-with-discount="79999.900000"
    data-shop-id="2522" data-shop-name="Example" data-product-mpn="MFYM4TU/A"></div></li>
  <li><button data-product-id="001" data-product-shop-id="2522" data-product-stock="Y"></button></li>
  <li><div id="product-item" data-product-id="002" data-product-name="Telefon"
    data-product-url="/telefon-p-002" data-product-price="1320" data-shop-id="1001"></div></li>
  <li><div id="product-item" data-product-id="003" data-product-name="Ad"
    data-product-url="/ad-p-003"><a data-findgowitidplp="ad"></a></div></li>
</ul>
<a rel="next" href="/cep-telefonu-c-100001?page=1"></a>
"""
DATE = "2026-12-13"


def cards():
    doc, _ = teknosa.read_page(PAGE, 0)
    return teknosa.extract_items(doc, PHONES)


class TeknosaTests(unittest.TestCase):
    def test_rate_limit_stops_the_run(self):
        page = SimpleNamespace(goto=AsyncMock(return_value=SimpleNamespace(
            status=429, headers={"retry-after": "120"})))
        with patch.object(common, "today", return_value=DATE), patch.object(asyncio, "sleep", new_callable=AsyncMock):
            with self.assertRaisesRegex(RuntimeError, "HTTP 429.*Retry-After: 120"):
                asyncio.run(teknosa.fetch(page, PHONES, 0, DATE))
        page.goto.assert_awaited_once()

    def test_incomplete_cache_keeps_previous_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "tech/raw" / f"teknosa_{DATE}.csv"
            path.parent.mkdir(parents=True)
            path.write_text("previous snapshot")
            cache = root / DATE
            cache.mkdir()
            (cache / f"{PHONES}_0.html.gz").write_bytes(gzip.compress(PAGE))
            with patch.object(teknosa, "CATEGORY_CODES", {PHONES: "0812002"}), \
                    patch.object(common, "today", return_value=DATE), patch.object(common, "DATA_DIR", root), \
                    patch.object(sys, "argv", ["teknosa", "--offline", "--cache-dir", tmp]):
                with self.assertRaisesRegex(SystemExit, "Missing cached page"):
                    teknosa.main()
            self.assertEqual(path.read_text(), "previous snapshot")

    def test_pagination_and_invalid_responses(self):
        self.assertTrue(teknosa.read_page(PAGE, 0)[1])
        self.assertFalse(teknosa.read_page(PAGE.split(b"<a rel=")[0], 0)[1])
        self.assertTrue(teknosa.page_url(PHONES, 1).endswith("?page=1"))
        with self.assertRaises(ValueError):
            teknosa.read_page(PAGE, 1)
        with self.assertRaises(ValueError):
            teknosa.read_page(b"<html>Blocked</html>", 0)

    def test_offer_level_stock_price_and_metadata(self):
        offer, unavailable = cards()
        self.assertEqual((offer["price"], offer["in_stock"], offer["is_marketplace"]),
                         ("79999.90", "True", "True"))
        self.assertEqual((unavailable["in_stock"], unavailable["is_marketplace"]), ("False", "False"))
        self.assertEqual(offer["image_url"], "https://cdn.example.org/001.jpg")
        self.assertEqual(offer["url"], "https://www.teknosa.com/iphone-p-001")
        spec = teknosa.to_spec(offer, DATE)
        self.assertEqual((spec["model_code"], spec["storage_gb"], spec["barcode"]),
                         ("MFYM4TU/A", 256, "195950638851"))
        self.assertFalse(teknosa.offer_price({"data-product-price": "NaN"}))
        self.assertFalse(teknosa.unique_barcode("195950638851|4006381333931"))
        self.assertEqual(teknosa.unique_barcode("0195950638851|195950638851"), "195950638851")

    def test_preference_and_filter(self):
        offer, _ = cards()
        direct = dict(offer, is_marketplace="False", price="81000.00")
        sold_out = dict(direct, in_stock="False")
        results = {1: [sold_out], 2: [offer]}
        self.assertEqual(teknosa.choose_products(results)["001"], offer)
        self.assertEqual(teknosa.choose_products(results, own_only=True)["001"], sold_out)
        results[3] = [direct]
        self.assertEqual(teknosa.choose_products(results)["001"], direct)
        self.assertFalse(teknosa.is_bundle("Watch GPS + Cellular", "akilli-saat"))
        self.assertTrue(teknosa.is_bundle("PS5 + FIFA", "oyun-konsolu"))
        self.assertTrue(teknosa.is_bundle("Karel TM140 Telefon 10 Adet", "masaustu-telsiz-telefon"))
        self.assertTrue(teknosa.is_bundle("Instax Hediye Seti", "fotograf-makinesi"))
        self.assertFalse(teknosa.is_bundle("4 Adet Fanlı Kasa", "bilgisayar-kasasi"))

    def test_category_specific_specs(self):
        memory = teknosa.name_specs("Kingston 32GB DDR5", "ram", "0813209")
        self.assertEqual((memory["ram_gb"], memory["storage_gb"]), (32, None))
        drive = teknosa.name_specs('Samsung 500GB 2.5" SSD', "ssd", "0813209")
        self.assertEqual((drive["storage_gb"], drive["screen_size_in"]), (500, None))
        laptop = teknosa.name_specs("Apple 13-inch MacBook Air M5 Chip 16GB 512GB SSD",
                                    "laptop-notebook", "0813101")
        self.assertEqual((laptop["processor"], laptop["screen_size_in"]), ("M5", 13))
        watch = teknosa.name_specs("Apple Watch GPS + Cellular", "akilli-saat", "0819103")
        self.assertEqual(watch["connectivity"], "GPS + Cellular")
        phone = teknosa.name_specs("Samsung Galaxy S25 8/256GB Mavi", "cep-telefonu", "0812002")
        self.assertEqual((phone["ram_gb"], phone["storage_gb"], phone["model_code"]), (8, 256, ""))
        notebook = teknosa.name_specs("Lenovo 83S0002VTR002 Ryzen 5 7520U 16GB 1TBSSD", "laptop-notebook", "0813101")
        self.assertEqual((notebook["storage_gb"], notebook["model_code"]), (1024, "83S0002VTR002"))

    def test_daily_and_history_join_and_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tech = root / "data/tech"
            raw, specs, prices = tech / "raw", tech / "clean", tech / "prices"
            study = root / "Datas"
            with patch.object(common, "CLEAN_DIR", specs), patch.object(history, "TEAM_ROOT", root), \
                    patch.multiple(sample, RAW=raw, SPECS=specs, OUT=prices):
                first, second = cards()
                products = [first, second, dict(first, product_id="004", is_bundle="True"),
                            dict(first, product_id="005", product_name="Yenilenmiş Telefon"),
                            dict(first, product_id="006", price="")]
                teknosa.write_raw_csv(raw / f"teknosa_{DATE}.csv", {r["product_id"]: r for r in products})
                common.merge_and_save("Teknosa", [teknosa.to_spec(first, "2026-12-12")])
                path, added, updated, kept = common.merge_and_save(
                    "Teknosa", [teknosa.to_spec(r, DATE) for r in products])
                self.assertEqual((added, updated, kept), (4, 1, 0))
                spec = common.load_specs(path)["8812002-001"]
                self.assertEqual(spec["first_seen"], "2026-12-12")
                self.assertEqual(json.loads(spec["attributes"])["shop_name"], "Example")
                sample.teknosa_tech_match()
                with (prices / f"teknosa_prices_{DATE}.csv").open(encoding="utf-8-sig") as f:
                    priced, = csv.DictReader(f)
                self.assertEqual(priced["listing_id"], "TEKNOSA-8812002-001")
                expected = [(priced["listing_id"], DATE, float(priced["price"]))]
                self.assertEqual(history.collect_tech(study, DATE, DATE), expected)
                # A partial external archive must neither suppress nor duplicate local dates.
                folder = study / "08_Communication/Teknosa"
                for day in ["2026-12-12", DATE]:
                    teknosa.write_raw_csv(folder / f"teknosa_{day}.csv", {"001": first})
                self.assertEqual(history.collect_tech(study, "2026-12-12", DATE),
                                 [(priced["listing_id"], "2026-12-12", 79999.9)] + expected)


if __name__ == "__main__":
    unittest.main()

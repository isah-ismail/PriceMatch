"""Offline tests for the shared retail photo pipeline."""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scrapers"))
import beymen_specs
import vatan_specs
import catalog_barcodes
import clean
import cosmetics_specs as specs
import image_catalogs
import product_images
import store_barcodes
import store_images

LINK = "https://www.gratis.com/krem-p-001"
PHOTO = "https://cdn.example.org/krem.jpg"
ROW = {"name": "Krem", "url": "", "retailer_product_id": "001"}


def sitemap(url, name="Krem"):
    return (f"<urlset><url><image:image><image:loc><![CDATA[{PHOTO}?x=1&amp;y=2]]></image:loc>"
            f"<image:title>{name}</image:title></image:image><loc>{url}</loc></url></urlset>")


class Photos(unittest.TestCase):
    def test_vatan_gallery_and_saved_image(self):
        link = "https://www.vatanbilgisayar.com/phone.html"
        photo = "https://cdn.vatanbilgisayar.com/Upload/PRODUCT/apple/thumb/phone_large.jpg"
        html = (f'<link rel="canonical" href="{link}"><input class="flixinpage" ean="123">'
                f'<a data-fancybox="images" href="{photo}"><img></a>')
        page = vatan_specs.parse_page(html, "2026-12-11", link)
        self.assertEqual((page["ean"], page["image_url"]), ("123", photo))
        self.assertFalse(vatan_specs.parse_page(html, "2026-12-11", link + "2")["image_url"])
        spec = {"url": link, "image_url": "", "attributes": {}}
        vatan_specs.apply_page(spec, {}, {"url": link + "2", "image_url": PHOTO})
        self.assertFalse(spec["image_url"])
        saved = {"url": link, "image_url": PHOTO, "barcode": "4006381333931"}
        vatan_specs.apply_page(spec, {"ean": "194253939665"}, saved)
        self.assertFalse(spec["image_url"])
        vatan_specs.apply_page(spec, {"ean": saved["barcode"]}, saved)
        self.assertEqual(spec["image_url"], PHOTO)
        spec["image_url"] = photo
        vatan_specs.apply_page(spec, {}, {"url": link, "image_url": PHOTO})
        self.assertEqual(spec["image_url"], photo)

    def test_decathlon_price_and_photo_must_identify_same_variant(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "decathlon_day.csv"
            header = "product_name,price,product_id,product_url"
            low = "Band,19.90,c2,https://www.decathlon.com.tr/p/band/1/c2"
            high = "Band,102.00,c5,https://www.decathlon.com.tr/p/band/1/c5"
            path.write_text(f"{header},image_url\n{low},{PHOTO}\n{high},https://example.com/c5.jpg\n")
            item = specs.read_rows(path)["Band"]
            self.assertEqual((item["id"], item["image_url"]), ("c2", PHOTO))
            path.write_text(f"{header}\n{low}\n{high}\n")
            self.assertTrue(specs.read_rows(path)["Band"]["ambiguous"])
            path.write_text(f"{header}\n{high}\n{low}\n")
            self.assertFalse(specs.read_rows(path)["Band"]["ambiguous"])
            tie = high.replace("102.00", "19.90")
            path.write_text(f"{header},image_url\n{low},{PHOTO}\n{tie},https://example.com/c5.jpg\n")
            self.assertFalse(specs.read_rows(path)["Band"]["image_url"])

    def test_product_graph_without_barcode(self):
        data = {"@graph": [{"@type": "Organization", "image": "/brand.jpg"},
                           {"@type": ["Product"], "image": [None, {"contentUrl": PHOTO}]}]}
        page = '<script type="application/ld+json">' + json.dumps(data) + '</script>'
        parsed = store_barcodes.parse_page(page, LINK)
        self.assertEqual((parsed["barcode"], parsed["image_url"]), ("", PHOTO))

    def test_multiple_barcodes_still_get_photo(self):
        page = ('<script type="application/ld+json">invalid</script>'
                '<meta content="//cdn.example.org/krem.jpg" property="og:image">'
                '<script>[{"gtin13":"4006381333931"},{"gtin13":"5901234123457"}]</script>')
        parsed = store_barcodes.parse_page(page, LINK)
        self.assertEqual(parsed["barcodes_on_page"], 2)
        self.assertEqual((parsed["barcode"], parsed["image_url"]), ("", PHOTO))

    def test_relative_and_unusable_images(self):
        self.assertEqual(product_images.page_image('<img itemprop="image" data-src="/a b.jpg">', LINK),
                         "https://www.gratis.com/a%20b.jpg")
        for value in [None, "", "https://", "https://example.com", "data:image/svg+xml,...",
                      "/nopic_image.png", "/gorsel-hazirlaniyor.jpg", "/resim-hazirlaniyor/tr.jpg",
                      "/thumb.ashx?Resim=/imaj/ResimYok.png&Watermark=true"]:
            self.assertEqual(product_images.image_url(value, LINK), "", value)

    def test_retailer_inventory(self):
        self.assertEqual(len(store_barcodes.CATEGORIES), 5)
        self.assertEqual(len(store_images.ALL), 59)
        self.assertEqual(set(store_images.ALL), set(store_images.SITEMAPS))

    def test_koctas_gallery_uses_exact_sku_and_photo_number(self):
        link = "https://www.koctas.com.tr/kirmizi-matkap/p/001"
        image = "https://koctas-img.mncdn.com/mnpadding/600/600/ffffff/productimages/001/001_1_MC/123_45.jpg"
        doc = (f"<url><loc>{link}</loc><image:title>Matkap &amp; Çanta</image:title>"
               f"<image:loc>{image.replace('_1_MC', '_4_MC')}</image:loc>"
               f"<image:loc>{image}</image:loc></url>")
        self.assertEqual(list(store_images.koctas_sitemap_entries(doc, {"001"})),
                         [("001", link, "Matkap & Çanta", image)])
        self.assertFalse(list(store_images.koctas_sitemap_entries(doc, {"01"})))
        self.assertFalse(list(store_images.koctas_sitemap_entries(doc.replace("www.", "other."), {"001"})))

    def test_koctas_does_not_borrow_another_products_photo(self):
        link = "https://www.koctas.com.tr/test/p/123"
        img = "https://koctas-img.mncdn.com/productimages/123/456_1_MC/111.jpg"
        doc = (f"<url><loc>{link}</loc><image:loc>{img}</image:loc></url>"
               f"<url><loc>{link}4</loc><image:loc>{img.replace('456', '123')}</image:loc></url>")
        self.assertEqual(list(store_images.koctas_sitemap_entries(doc, {"123"})), [("123", link, "", "")])

    def test_sitemap_is_scoped_to_one_unambiguous_product(self):
        doc = sitemap(LINK)
        result = store_images.resolve("Gratis", [ROW], {}, [doc], {})
        self.assertEqual(result["Krem"], (LINK, PHOTO + "?x=1&y=2", "sitemap"))
        other = sitemap(LINK.replace("001", "002"))
        self.assertFalse(store_images.resolve("Gratis", [ROW], {}, [doc, other], {}))
        self.assertFalse(store_images.resolve("Gratis", [ROW], {}, [sitemap("https://other.test/krem")], {}))

    def test_legacy_pages_and_list_fragments(self):
        page = {"name": "Krem", "barcodes_on_page": 2, "barcode": ""}
        result = store_images.resolve("Gratis", [ROW], {LINK: page}, [], {})
        self.assertEqual(result["Krem"], (LINK, "", ""))
        page["image_url"] = PHOTO
        self.assertEqual(store_images.resolve("Gratis", [ROW], {LINK: page}, [], {})["Krem"][1], PHOTO)
        self.assertFalse(store_images.resolve("SelcukEcza", [ROW], {LINK + "#3": page}, [], {}))

    def test_dr_exact_id_and_daily_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "dr.csv"
            raw.write_text("product_name,product_id\nKrem,001\n", encoding="utf-8")
            doc = sitemap("https://www.dr.com.tr/kitap/krem/urunno=001")
            daily = specs.read_rows(raw)
            self.assertIn("Krem", store_images.resolve("DR", [ROW], {}, [doc], daily))
            self.assertFalse(store_images.resolve("DR", [ROW], {}, [doc.replace("001", "1")], daily))
            raw.write_text("product_name,product_id\nKrem,001\nKrem,002\n", encoding="utf-8")
            self.assertFalse(store_images.resolve("DR", [ROW], {}, [doc], specs.read_rows(raw)))

    def test_catalog_variants_and_lazy_images(self):
        card = ('<div class="main-products-wrapper"><div class="product-layout">'
                '<div class="name"><a href="/krem">Krem</a></div>'
                f'<img class="img-first" src="placeholder.png" data-src="{PHOTO}"></div></div>')
        self.assertEqual(list(image_catalogs.parse_cards("HanCivata", card, LINK)),
                         [("https://www.gratis.com/krem", "Krem", PHOTO)])
        data = {"payload": {"products": [{"slug": "krem", "serial_id": i, "title": "Krem",
                                          "image_url": PHOTO} for i in (1, 2)]}}
        catalog = {url: (title, img) for url, title, img in image_catalogs.products("ToyzzShop", data)}
        self.assertEqual(len(catalog), 2)
        self.assertFalse(store_images.resolve("ToyzzShop", [ROW], {}, [], {}, catalog))

    def test_bauhaus_pagination_and_sku(self):
        base = "https://www.bauhaus.com.tr"
        route = base + "/bauhaus-bahce"
        first = ('<li class="col-6 col-sm-4"><a href="/saksi-00123456 ">'
                 '<span class="addToWishlist" data-sku="00123456"></span><h3 class="prodName">Saksı</h3>'
                 '<img class="owl-lazy" src="data:image/gif,foo" data-src="//cdn.example.org/00123456.jpg">'
                 '</a></li><a href="/bauhaus-bahce?pg=2">2</a>')
        second = first.replace("00123456", "00223456").replace("Saksı", "Vazo").replace(
            "saksi-", "vazo-").replace("00223456.jpg", "group_1/00123456.jpg")
        pages = [SimpleNamespace(content=s.encode(), text=s, status_code=200) for s in (first, second)]
        with patch.object(image_catalogs, "routes", return_value=[(route, {})]), \
                patch.object(image_catalogs.time, "sleep"), \
                patch.object(image_catalogs, "_get_with_retry", side_effect=pages) as get:
            result = image_catalogs.collect("Bauhaus")
        self.assertEqual([c.kwargs["params"] for c in get.call_args_list], [{"pg": 1}, {"pg": 2}])
        self.assertEqual(result[base + "/saksi-00123456"], ("Saksı", "https://cdn.example.org/00123456.jpg"))
        self.assertEqual(result[base + "/vazo-00223456"], ("Vazo", ""))

    def test_vivense_product_url_survives_missing_image(self):
        card = ('<div class="product-card" data-product-name="Masa">'
                '<a class="product-link" href="/masa-modeli.html"></a></div>')
        base = "https://www.vivense.com"
        records = list(image_catalogs.parse_cards("Vivense", card, base))
        self.assertEqual(records, [(base + "/masa-modeli.html", "Masa", "")])

    def test_new_catalog_parsers(self):
        # BeymenBeauty JSON
        beymen = {"Data": {"ProductListingItemList": [{
            "BrandName": "Nishane", "DisplayName": "Hacivat 100 ml",
            "ProductUrl": "p_nishane-hacivat_123",
            "ImageUrl": "https://cdn.beymen.com/mnresize/{width}/{height}/productimages/a.jpg",
        }]}}
        self.assertEqual(
            list(image_catalogs.products("BeymenBeauty", beymen)),
            [("https://www.beymen.com/tr/p_nishane-hacivat_123", "Nishane Hacivat 100 ml",
              "https://cdn.beymen.com/mnresize/600/800/productimages/a.jpg")],
        )
        # Vivense card
        vivense = (
            '<div class="product-card" data-product-name="Girona Koltuk" data-url="/girona.html">'
            '<img class="main_image" src="placeholder.png" data-main-img="https://img.vivense.com/480x320/a.jpg">'
            '</div>'
        )
        self.assertEqual(
            list(image_catalogs.parse_cards("Vivense", vivense, "https://www.vivense.com/koltuk.html")),
            [("https://www.vivense.com/girona.html", "Girona Koltuk", "https://img.vivense.com/480x320/a.jpg")],
        )
        # LCWHome embedded catalogModel JSON
        lcw_html = (
            '<script>var catalogModel = {"CatalogList": {"PageIndex": 1, "PageCount": 2, "Items": ['
            '{"Brand": "LCW HOME", "ProductDescription": "Kupa", "ModelUrl": "/kupa-o-1", '
            '"DefaultOptionImageUrl": "https://img-lcwaikiki.mncdn.com/kupa.jpg"}]}};</script>'
        )
        self.assertEqual(
            list(image_catalogs.products("LCWHome", image_catalogs.lcw_catalog(lcw_html))),
            [("https://www.lcw.com/kupa-o-1", "LCW HOME Kupa", "https://img-lcwaikiki.mncdn.com/kupa.jpg")],
        )
        # Yapimaks search card
        yapimaks = (
            '<div class="card"><a href="/vida-p123"><img alt="VIDA 5MM" '
            f'src="{PHOTO}"></a></div>'
            '<div class="card"><a href="/kategori-c12"><img alt="CAT" '
            f'src="{PHOTO}"></a></div>'
        )
        self.assertEqual(
            list(image_catalogs.parse_cards("Yapimaks", yapimaks, "https://yapimaks.com/arama")),
            [("https://yapimaks.com/vida-p123", "VIDA 5MM", PHOTO)],
        )
        # ZuhalMuzik AJAX card ignores discount badge image
        zuhal = (
            '<div data-zm-product="" data-name="1000 Record Covers">'
            '<img class="discount-badge-img" src="https://img.example.org/badge.png">'
            '<a href="1000-record-covers"><figure class="zm-card__figure">'
            f'<img src="{PHOTO}"></figure></a></div>'
        )
        self.assertEqual(
            list(image_catalogs.parse_cards("ZuhalMuzik", zuhal, "https://www.zuhalmuzik.com")),
            [("https://www.zuhalmuzik.com/1000-record-covers", "1000 Record Covers", PHOTO)],
        )
        # EnglishHome JSON strips quotes in names
        eh = {"products": [{
            "name": 'Kase "Mavi" 15 cm', "url": "/kase-1",
            "imageThumbPath": PHOTO,
        }]}
        self.assertEqual(
            list(image_catalogs.products("EnglishHome", eh)),
            [("https://www.englishhome.com/kase-1", "Kase Mavi 15 cm", PHOTO)],
        )

    def test_historical_product_id_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for day in ("01", "02"):
                (folder / f"karaca_2026-01-{day}.csv").write_text(
                    "product_name,Product ID,Product URL,Image URL\n"
                    f"Krem,{day},{LINK},{PHOTO}\nMilk,123,{LINK}2,{PHOTO}\n", encoding="utf-8")
            self.assertEqual(store_images.historical_images(folder, "karaca"), {"Milk": (LINK + "2", PHOTO)})

    def test_card_sku_preserves_listing_identity_and_rejects_conflicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "vivense.csv"
            files = [("2026-12-13", raw)]
            raw.write_text("product_name,price,category_number,sub_category_number\nMasa,500,05,0\n")
            original = specs.build("Vivense", files, lambda _: "", {})[0]
            header = "product_name,price,category_number,sub_category_number,sku,product_url,image_url\n"
            url = "https://www.vivense.com/masa-modeli.html"
            first = f"Masa,500,05,0,001,{url},{PHOTO}\n"
            raw.write_text(header + first)
            current = specs.build("Vivense", files, lambda _: "", {})[0]
            self.assertEqual(current["retailer_product_id"], original["retailer_product_id"])
            self.assertEqual((current["url"], current["image_url"]), (url, PHOTO))
            for other in (first.replace("001", "002"), first.replace("masa-", "masa-2-")):
                raw.write_text(header + first + other)
                self.assertTrue(specs.read_rows(raw)["Masa"]["ambiguous"])
                result = specs.build("Vivense", files, lambda _: "", {})[0]
                self.assertEqual((result["url"], result["image_url"]), ("", ""))

    def test_beymen_tech_daily_links_and_legacy_id(self):
        row = {"UrunID": "001", "product_name": "USB Kablo", "sub_category_number": "0819201"}
        before = beymen_specs.to_spec(row, "2026-12-11")
        self.assertEqual(before["url"], "https://www.beymen.com/tr/p_x_001")
        row.update(product_url="https://www.beymen.com/tr/p_kablo_001", image_url=PHOTO)
        now = beymen_specs.to_spec(row, "2026-12-12")
        self.assertEqual(now["retailer_product_id"], before["retailer_product_id"])
        self.assertEqual((now["url"], now["image_url"]), (row["product_url"], PHOTO))
        row.update(product_url="https://www.beymen.com/tr/p_kablo_002", image_url=PHOTO)
        invalid = beymen_specs.to_spec(row, "2026-12-13")
        self.assertEqual((invalid["url"], invalid["image_url"]), (before["url"], ""))

    def test_reused_title_does_not_restore_older_sku_media(self):
        for store, link in [
            ("Koctas", "https://www.koctas.com.tr/test/p/001"),
            ("Watsons", "https://www.watsons.com.tr/test/p/BP_001"),
            ("BeymenBeauty", "https://www.beymen.com/tr/p_test_001"),
        ]:
            self.assertTrue(specs.same_media_sku(store, {"photo_id": "001"}, link, PHOTO))
            self.assertFalse(specs.same_media_sku(store, {"photo_id": "002"}, link, PHOTO))
            self.assertTrue(specs.same_media_sku(store, {}, link, PHOTO))
        photo = "https://koctas-img.mncdn.com/productimages/001/001_1/photo.jpg"
        self.assertTrue(specs.same_media_sku("Koctas", {"photo_id": "001"}, "", photo))
        self.assertFalse(specs.same_media_sku("Koctas", {"photo_id": "002"}, "", photo))

    def test_daily_image_survives_blank_day_for_same_product(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "first.csv", Path(tmp) / "second.csv"
            first.write_text(f"product_name,product_id,image_url\nKrem,001,{PHOTO}\n", encoding="utf-8")
            files = [("2026-01-01", first), ("2026-01-02", second)]
            for pid, expected in [("001", PHOTO), ("002", "")]:
                second.write_text(f"product_name,product_id\nKrem,{pid}\n", encoding="utf-8")
                rows = specs.build("Gratis", files, lambda _: "", {})
                self.assertEqual(rows[0]["image_url"], expected)

    def test_page_cache_supplies_image_even_without_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            category = SimpleNamespace(clean_dir=Path(tmp))
            path = category.clean_dir / "gratis_pages.json"
            cache = {LINK: {"name": "Krem", "barcode": "", "image_url": PHOTO}}
            path.write_text(json.dumps(cache), encoding="utf-8")
            self.assertEqual(specs.page_data(category, "Gratis", ["Krem"]), ({}, {"Krem": (LINK, PHOTO)}))
            cache[LINK + "2"] = {"name": "Krem", "barcode": "4006381333931"}
            path.write_text(json.dumps(cache), encoding="utf-8")
            codes, photos = specs.page_data(category, "Gratis", ["Krem"])
            self.assertEqual(codes["Krem"][0], "4006381333931")
            self.assertFalse(photos)

    def test_backfill_is_idempotent_and_survives_spec_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            category = SimpleNamespace(clean_dir=folder, raw_dir=folder, stores={"Gratis": ("", "gratis")})
            raw = folder / "gratis_2026-12-01.csv"
            raw.write_text("product_name,product_id,price\nKrem,001,90\n", encoding="utf-8")
            def rebuild():
                rows = specs.build("Gratis", [("2026-12-01", raw)], lambda _: "", {})
                return specs.save(category, "Gratis", rows, specs.read_rows(raw))[0]
            path = rebuild()
            (folder / "Gratis.xml").write_text(sitemap(LINK), encoding="utf-8")
            args = SimpleNamespace(offline=True, pages=False, catalogs=False, history_dir=None,
                                   sitemap_dir=folder, dry_run=False)
            with patch.object(store_barcodes, "category_of", return_value=category):
                store_images.collect("Gratis", args)
                first = path.read_bytes()
                store_images.collect("Gratis", args)
                self.assertEqual(path.read_bytes(), first)
            with rebuild().open(encoding="utf-8-sig") as f:
                row = next(csv.DictReader(f))
            self.assertEqual(row["image_url"], PHOTO + "?x=1&y=2")
            self.assertEqual(row["url"], LINK)
            self.assertEqual(row["barcode"], "")
            self.assertEqual(row["retailer_product_id"], "00-001")

    def test_category_prefixed_product_ids(self):
        self.assertEqual(clean.category_prefix("8", "81301"), "881301")
        self.assertEqual(clean.category_prefix("08", "081301"), "881301")
        self.assertEqual(clean.category_prefix("13", "1312022"), "131312022")
        self.assertEqual(clean.category_prefix("8", "0"), "80")
        self.assertEqual(clean.category_prefix("", "0431108"), "4431108")
        self.assertEqual(clean.category_prefix("", "", default_cat="13"), "130")
        pid = clean.prefixed_product_id("0-5kg-tas-ve-malc", "04", "0431101")
        self.assertEqual(pid, "4431101-0-5kg-tas-ve-malc")
        self.assertEqual(clean.base_product_id(pid), "0-5kg-tas-ve-malc")
        self.assertEqual(clean.listing_id("Bauhaus", pid), "BAUHAUS-4431101-0-5kg-tas-ve-malc")

    def test_url_and_akinon_barcode_extraction(self):
        row = {"image_url": "https://cdn.beymen.com/productimages/3k1fw2tq.gxi_IMG_01_5061015162508.jpg"}
        self.assertEqual(
            catalog_barcodes.extract_from_row(row, catalog_barcodes.URL_PATTERNS[("cosmetics", "beymenbeauty")]),
            "5061015162508",
        )
        # Karaca both -110 and _0 patterns
        for img, expected in [
            ("https://cdn.karaca.com/image/cdndata/103/202403/555/8003299459605-110.jpg", "8003299459605"),
            ("https://cdn.karaca.com/image/cdndata/1/202311/00001/8683650239611_0.jpg", "8683650239611"),
        ]:
            self.assertEqual(
                catalog_barcodes.extract_from_row({"image_url": img}, catalog_barcodes.URL_PATTERNS[("homegoods", "karaca")]),
                expected,
            )
        # Akinon variant conflict with same name must be skipped
        with tempfile.TemporaryDirectory() as tmp:
            clean_dir = Path(tmp) / "homegoods" / "clean"
            clean_dir.mkdir(parents=True)
            spec = clean_dir / "madamecoco_specs.csv"
            spec.write_text(
                "listing_id,retailer,retailer_product_id,barcode,name,url,image_url,quality_status\n"
                "MADAMECOCO-50-havlu,MadameCoco,50-havlu,,Havlu,,,ok\n"
                "MADAMECOCO-50-kupa,MadameCoco,50-kupa,,Kupa,,,ok\n",
                encoding="utf-8-sig",
            )
            records = {
                "https://www.madamecoco.com/havlu-1/": ("Havlu", "8684427384312", PHOTO),
                "https://www.madamecoco.com/kupa-1/": ("Kupa", "8684427384312", PHOTO),
                "https://www.madamecoco.com/kupa-2/": ("Kupa", "8682313364523", PHOTO),
            }
            added_bc, added_img = catalog_barcodes.apply_akinon("MadameCoco", records, data_dir=tmp)
            self.assertEqual((added_bc, added_img), (1, 1))
            with spec.open(encoding="utf-8-sig") as f:
                rows = {r["name"]: r for r in csv.DictReader(f)}
            self.assertEqual(rows["Havlu"]["barcode"], "8684427384312")
            self.assertEqual(rows["Kupa"]["barcode"], "")

    def test_tech_family_normalization(self):
        import clean_tech
        self.assertEqual(clean_tech.standard_family("XIAOMI Pad 7", "Xiaomi", ""), "Pad 7")
        self.assertEqual(clean_tech.standard_family("Xaomi Redmi Pad 2 Pro", "Xiaomi", ""), "Redmi Pad 2 Pro")
        self.assertEqual(clean_tech.standard_family("Redmi Pad 2 2Ghz", "Xiaomi", ""), "Redmi Pad 2")
        self.assertEqual(clean_tech.standard_family("HONOR PAD X8B/ 2.4GHZ/", "Honor", ""), "PAD X8B")
        self.assertEqual(clean_tech.standard_family("ASUS", "Asus", ""), "")
        # Idempotent
        self.assertEqual(clean_tech.standard_family("Pad 7", "Xiaomi", ""), "Pad 7")
        # 0-padded 13-digit UPC-A normalizes to 12-digit canonical form
        self.assertEqual(clean.barcode("0195950627404"), "195950627404")
        self.assertEqual(clean.barcode("195950627404"), "195950627404")
        self.assertEqual(clean.barcode("0212345678903"), "")


if __name__ == "__main__":
    unittest.main()

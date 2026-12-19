# Spec scrapers

Each scraper collects what a store's products **are** (model code, brand, colour,
storage, link, image) and saves them to `data/tech/clean/<store>_specs.csv`, keyed by the
store's own product id, the same id the inflation study's daily price files carry.
Columns: [DATA_DICTIONARY.md](../DATA_DICTIONARY.md).

| Store | Script | Source | Requests | Join column in the daily file |
|---|---|---|---|---|
| Pozitif (pt.com.tr) | `pozitif_specs.py` | Store's public WooCommerce API | ~15, ~1 min | `product_id` |
| Samsung (samsung.com/tr) | `samsung_specs.py` | Samsung's public product finder API | 21, ~1 min | `id` |
| Beymen (beymen.com) | `beymen_specs.py` | Names and links from the daily files | none | `UrunID` |
| Vatan (vatanbilgisayar.com) | `vatan_specs.py` | Daily names, codes and images + product pages (barcode and gallery) | one per new product (first run ~7,200, ~2 h) | `product_url` (path without `.html`) |
| Xiaomi (mi.com/tr) | `xiaomi_specs.py` | Names in the inflation study's daily files | none | `Commodity ID` |
| Huawei (consumer.huawei.com/tr) | `huawei_specs.py` | Daily files + catalogue API + public spec pages | ~125 the first time, ~7 after | `Product ID` |
| D&R (dr.com.tr) | `dr_specs.py` | Daily files + category pages + product pages (barcode) | ~2,500 the first time (~1 h), ~70 + new products after | `Product ID` |
| MediaMarkt | `mediamarkt_tech_specs.py` | Category pages, including prices | Up to 30 pages per category | `product_id` |
| [Teknosa](#teknosa) | `teknosa_tech_specs.py` | Category pages, including prices | Up to 30 pages per category by default | `product_id` |

Grocery stores save to `data/grocery/clean/<store>_specs.csv` with their own columns
(`grocery.py`). Their daily files have no id, so the join is by name:

| Store | Script | Source | Requests | Join column in the daily file |
|---|---|---|---|---|
| Marketzade (marketzade.com) | `marketzade_specs.py` | Store's public WooCommerce API | ~29, ~1 min | `product_name` |
| Hakmar (hakmarexpress.com.tr) | `hakmar_specs.py` | Sitemap and product pages (schema.org data + page payload) | 1 + one per new product | `product_name` |
| Sarıyer (sariyermarket.com) | `sariyer_specs.py` | Category listings + product pages (GTIN) | ~350 + one per new product (first run ~6,300, ~2.5 h) | `product_name` |
| HappyCenter (happycenter.com.tr) | `happycenter_specs.py` | Aisle pages + product pages (brand) | ~900 + one per new product (first run ~5,900, ~1 h) | `product_name` |
| A101 (a101.com.tr) | `a101_specs.py` | Product API (whole catalogue, barcodes) | ~17, ~1 min | `product_name` |
| Migros (migros.com.tr) | `migros_specs.py` | Product API + product detail API (barcode) | ~150–300 + one per new product (first run ~7,200, ~2.3 h) | `product_name` |
| Macrocenter (macrocenter.com.tr) | `macrocenter_specs.py` | Same API as Migros | ~170–340 + one per new product (first run ~7,400, ~2.3 h) | `product_name` |
| Mopaş (mopas.com.tr) | `mopas_specs.py` | Category pages + product pages (schema.org: barcode, brand) | ~440 + one per new product (first run ~5,350, ~2 h) | `product_name` |
| Şehzade (sehzadeonline.com) | `sehzade_specs.py` | Category pages + product pages (barcode, full name) | ~500 + one per new product (first run ~9,100, ~3.5 h) | `product_name` |
| Başdaş (basdasonline.com) | `basdas_specs.py` | Sitemap + product pages (Next.js record: barcode, brand) | ~3 + one per new product (first run ~6,100, ~2.4 h) | `product_name` |
| Gürmar (gurmar.com.tr) | `gurmar_specs.py` | Same as Hakmar: sitemap + product pages | 1 + one per new product (first run ~3,300, ~1.2 h) | `product_name` |
| Çağrı (cagri.com) | `cagri_specs.py` | Product API: catalogue, each category, each brand | ~1,100, ~20 min | `product_name` |

## Teknosa

Install the root requirements and Google Chrome. Run from the repository root
in a desktop session. Playwright opens a separate Chrome window with one tab by default
and reads the HTML of public [Teknosa categories](https://www.teknosa.com/cep-telefonu-c-100001).
The browser skips images and scripts. No sign-in or product detail requests are needed.

```bash
python scrapers/teknosa_tech_specs.py --cache-dir /tmp/teknosa-pages
python price_match/build_price_sample.py
python price_match/build_price_history.py
```

The first command creates `data/tech/raw/teknosa_YYYY-MM-DD.csv` for the Istanbul
date and merges the specs into `data/tech/clean/teknosa_specs.csv`. The second
builds daily prices, including `data/tech/prices/teknosa_prices_YYYY-MM-DD.csv`.
The third rebuilds **all categories** and needs the study's `Datas` folder for
the other retailers. Keep local raw files for the history window. An optional
`--datas-out PATH` on the scraper also writes a copy to the specified directory.
History uses the study copy when both sources contain the same day.

- The 61 categories span the seven TÜİK 08 groups used by MediaMarkt.
  `--max-pages` defaults to 30 per category. Larger categories are sampled in
  the site's default order. Sponsored placements are skipped.
- The raw file records the displayed offer after discounts. Availability comes
  from the add-to-cart control for that SKU and seller. Repeated SKUs are
  ranked by availability with a price, direct retail, then lowest price.
  `--own-only` restricts output to Teknosa. A successful rerun replaces the
  same day's raw file, including when using a smaller page limit or this filter.
- `--cache-dir` is optional. Repeat the command to resume using the same day's
  successful pages. Add `--offline` to require a complete cache. Omit the cache
  for fresh prices. Failed pages prevent CSV publication. If the site returns
  HTTP 429, wait for the rate limit to clear before resuming from the cache.
- The spec file uses the card's part number when available and otherwise
  parses the title. The original barcode field, seller and category are kept
  in `attributes`. Condition and bundle detection use title keywords. Daily
  prices include only new, in-stock, non-bundle products passing quality checks.

## Pozitif

`pozitif_specs.py` reads `https://www.pt.com.tr/wp-json/wc/store/v1/products`, the API
the store's own website uses. It returns JSON, 100 products per request; the script
waits 1 second between pages and stops at the last page (at most 100 pages). Every
colour and storage version is its own product with its own id.

The store's attributes become columns:

| Pozitif attribute | Column | Example |
|---|---|---|
| `Renk` | `color` | `Yıldız Işığı` |
| `Depolama` / `Kapasite` | `storage_gb` | `128GB` → `128`, `1 TB` → `1024` |
| `Bellek` | `ram_gb` | |
| `Ekran Boyutu` | `screen_size_in` | |
| `İşlemci` | `processor` | `M5` |
| `Bağlantı Türü` / `Bağlantı Özellikleri` | `connectivity` | `Wi-Fi + Cell` |
| `Ürün Durumu` | `condition` | `Yeni` → `new`, `Teşhir` → `display`, `İkinci El` → `used` |

`model_code` is the store's SKU with any condition suffix removed: `MLPG3TU/A-Teşhir`
becomes `MLPG3TU/A`, `MC7W4TU/A-KutuHasarlı` becomes `MC7W4TU/A`. So a display unit
has the same model code as the new product; `condition` tells them apart. A name that
contains "Teşhir" is a display unit even when `Ürün Durumu` is missing. The raw SKU
stays in `attributes`. Product type `bundle` sets `is_bundle`.

The product's HTML description (a spec table, then paragraphs) is saved as `description`, one
line of plain text: `Mac mini M5 Pro ... | Çip: M5 Pro çip, 18 çekirdekli CPU ... | 2026 yılında ...`.

`barcode` comes from that description, so it needs no extra requests: its "Üretici Bilgileri"
table has an `EAN veya UPC Kodu` row (the product page's schema.org `gtin` is the same number).
A row with two or more codes (one table for several colours or sizes) gives none, because it
cannot tell which one the product is. Without the row, an SKU that is itself a barcode
(`6930813431460`) is used. Products no longer listed get theirs from the saved description.

## Samsung

`samsung_specs.py` reads the product finder API that samsung.com/tr's category pages
call, for 21 top-level categories (phones, tablets, watches, TVs, monitors, appliances,
...). Each category returns product **families** (`Galaxy A18`), and each family has a
`modelList` with one entry per sellable version, so the script writes one row per
version:

```
Galaxy A18
  ├── Açık Mavi, 128 GB → SM-A185FLBDTUR
  └── Gümüş, 128 GB     → SM-A185FZSDTUR
```

A version's options come as "chips": `COLOR` → `color`, `MOBILE MEMORY` → `storage_gb`,
`TV SIZE` / `MONITOR SCREEN SIZE` → `screen_size_in`, capacity chips (washers, fridges,
air conditioners) → `capacity`. Samsung's id is its model code, so `retailer_product_id`
and `model_code` are the same. A version listed in two categories is written once. The API
has no RAM or processor, so those stay empty; empty means unknown, not zero.

## Beymen

The script reads the product names the inflation study's daily scraper
already collected and extracts the specs from them with `name_parser.py`.

1. It reads every `beymen_YYYY-MM-DD.csv` in `<INFLATION_DATAS>/08_Communication/Beymen/`,
   oldest first (not the `beymen_tech_` or `beymen_enflasyon_` files).
2. It keeps one row per `UrunID`, with the latest name.
3. `first_seen` and `last_seen` are the dates of the first and last file that listed it.

For accessories (TÜİK item `0819201`), sizes in the name describe what the accessory fits
("15" Laptop Kılıfı"), so storage, RAM, screen size and family are left empty. The daily scraper
saves the product URL and the primary photo alongside `UrunID`. Older exports use the
ID-based product redirect. Reading an older file preserves a saved photo for the same ID.

Example: `iPhone 17 Pro 256GB Kozmik Turuncu Akıllı Cep Telefonu MG8H4TU/A` gives
`model_code MG8H4TU/A`, `brand Apple`, `family iPhone 17 Pro`, `storage_gb 256`,
`color Kozmik Turuncu`.

## Vatan

Like `beymen_specs.py`, `vatan_specs.py` reads the inflation study's daily files
(`<INFLATION_DATAS>/08_Communication/VatanComputer/vatan_computer_YYYY-MM-DD.csv`). The only
requests are for the product pages in step 6.

1. Only files from 2026-11-01 on are read: older ones have no `product_code` or `product_url`.
2. Vatan has no product id in the daily data, so `retailer_product_id` is the link's path
   without `.html` (`iphone-15-128-gb-akilli-telefon-mavi`), the same key the inflation study uses.
3. `model_code` is the card's `product_code`, not guessed from the name. The 2026-11-01 file
   adds `outlet <number>` to outlet codes; that is cut off and `attributes` gets `"outlet": true`.
   Codes with spaces (`PRIME X870-P`) are model names, not part numbers, so `clean_tech.py` empties them.
4. `brand` comes from the part number or a known product line, as for Beymen. Otherwise it is
   the name's first word, because Vatan names start with the brand (`THERMALTAKE CT120 ...` →
   `Thermaltake`; two-word brands are listed in `TWO_WORD_BRANDS`). Vatan's own PC bundles
   (codes starting `VTN`) get none.
5. Specs, categories and `first_seen` / `last_seen` work as for Beymen. Read `image_url`
   from the daily card, then the cached product gallery. During an offline rebuild keep
   the existing photo for the same product URL when both sources lack an image.
   A saved cross-store photo also requires the same valid manufacturer barcode. The
   2026-12-19 backfill records sources in `data/reports/vatan_decathlon_images_2026-12-19.csv`.
6. `barcode`: every product page has a hidden `<input class="flixinpage" ean="..." brand="...">`.
   Each page is opened once, one a second, products in the newest daily file first, and its
   ean is kept in `data/tech/clean/vatan_pages.json`; later runs open only new products' pages.
   Progress is saved every 100 pages and a run stops after 5 failures in a row, so a stopped
   run continues where it left off. The raw ean is also kept in `attributes["ean"]`.
   `--offline` opens no pages, `--limit N` opens at most N (a test), `--refresh` opens all again.

## Xiaomi

Xiaomi scraper reads from (`<INFLATION_DATAS>/08_Communication/Xiaomi/xiaomi_urunler_YYYY-MM-DD.csv`).

1. Only files from 2026-11-02 on are read: older ones have no ids.
2. One row per variant (colour / memory): `retailer_product_id` is `Commodity ID`. `Product ID`,
   which groups the variants of one product, is kept in `attributes` as `product_id`.
3. `brand` is always `Xiaomi` (mi.com sells only Xiaomi, Redmi, POCO and Mijia). The names carry
   no part numbers, so `model_code` is empty: match Xiaomi on family, storage, RAM and colour.
4. Phone names put the colour before the memory (`POCO F9 Pro Kutup Yeşili 12 GB + 256 GB`).
   The two words before the RAM are the colour when `clean.color_group` knows the last one,
   and `family` is cut where the colour starts.
5. `(Paket) ...` names are product sets: `is_bundle` is `True`.
6. No link or image in the daily data.

## Huawei

`huawei_specs.py` is built on the inflation study's Huawei scraper
(`Codes/08_Communication/Huawei/huawei_scraper.py`): the same catalogue API and listing pages.
That scraper keeps a name, category and link per product and drops the rest of the catalogue
entry. This one keeps all of it and reads each product's public spec page once.

1. **Daily files** (no requests): every `huawei_YYYY-MM-DD.csv` from 2026-09-28 on (older ones have
   no ids; not the `huawei_repair_` files). They say which products are sold, so the price API is
   not needed. `retailer_product_id` is `Product ID`; the TÜİK item, `category` (`Telefon`,
   `Akıllı Saat`, `Aksesuar`, ...), `url` and `first_seen` / `last_seen` come from here.
2. **Catalogue API** (1 request, `/.rest/service/ecommerce/v1/products/tr`): each product's
   colours, selling points and the links to its page and spec page, kept whole in
   `attributes["catalog"]`.
3. **Listing pages** (6 requests): the names the site shows. A product no listing page shows
   (mostly accessories) gets its name from the link (`HUAWEI nova13 pro`) and `listed_on_site`
   False in `attributes`.
4. **Spec pages** (one per product, only products not read before; `--refresh` reads all again):
   the schema.org Product block gives `image_url` and `description`, and the spec table is kept
   whole in `attributes["page"]["specs"]` as `{section: {label: value}}`. From it:

| Spec page | Column | Example |
|---|---|---|
| `Şebeke` > `Çift SIM modeli` (phones only) | `model_code` | `SCA-LX9 (Tek SIM modeli)` → `SCA-LX9` |
| `Ekran` > `Ekran Boyutu` / `Boyut` | `screen_size_in` | `6,9 inç` → `6.9` |
| `İşlemci` / `Çipset` | `processor` | `Kirin 9030S, Sekiz Çekirdek` → `Kirin 9030S` |
| `Hafıza` > `RAM + ROM`, `RAM`, `ROM`; `Bellek`, `Depolama` | `ram_gb`, `storage_gb` | `12 GB RAM + 512 GB ROM` → 12, 512 |
| `Şebeke` section or a SIM label / `WLAN` (phones, tablets, watches) | `connectivity` | `Wi-Fi + Cellular` / `Wi-Fi` |

Huawei's price is per product, not per variant: the site's "Başlangıç" (from) price, the lowest
across colours and memory sizes. So `color`, `storage_gb` and `ram_gb` are filled only when the
product comes in **one** colour or size; otherwise they stay empty and every option is kept in
`attributes["colors"]` and `attributes["memory_options"]` (`MatePad 11.5`: RAM 8, storage 128 or 256
→ `ram_gb 8`, `storage_gb` empty). `brand` is always `Huawei`; for devices `family` is the name
without "HUAWEI" (`Pura 80 Ultra`).

Gaps: spec pages give a model number only for phones. Most accessories have no page of their own
(their link redirects to the accessories page; recorded as `missing`, not asked for again), and
some watch and band pages lay out their specs per case size instead of in the table, so those
stay empty. `--offline` rebuilds the columns from the saved raw data without requests.

## D&R

`dr_specs.py` is built on the inflation study's D&R scraper
(`Codes/08_Communication/DR/dr_scraper.py`): the same technology categories (its allowlist),
found the same way on `/kategori/elektronik`, plus office technology. That scraper keeps a
card's name, price, brand, category and one image. This one keeps everything that says what a
product is and opens each product's page once, since only the page has the barcode and colour.

1. **Daily files** (no requests): every `dr_YYYY-MM-DD.csv` from 2026-05-31 on (older ones have no
   ids). The TÜİK item, `first_seen` / `last_seen`, and the products that have left the site, so
   their old prices still join. `retailer_product_id` is `Product ID`.
2. **Category pages** (~70 requests): each card's `data-gtm` payload is kept in
   `attributes["card"]`, without the values that change daily (price, stock, favourites; prices
   are in the daily files). It adds the fourth category level (`... > Kulaklıklar > Kulak İçi
   Kulaklıklar`), `item_group_id` (`attributes["group_id"]`: every colour of one product shares
   it) and all images.
3. **Product pages** (one per product, only products not fetched before; `--refresh` fetches all
   again). Kept in `attributes["page"]`:
   - schema.org Product: `gtin13` → `barcode` (kept only with a valid check digit), `color`,
     brand, sku, images
   - "Tüm Formatlar": the product's other colours with their ids (`variants`), so a sibling's
     colour is known before its own page is read
   - "Ürün Açıklaması": the store's spec list → `description` (one line) and
     `attributes["page"]["specs"]` (`{"Güç": "24W", "Bağlantı": "Bluetooth 5.3", ...}`)

   A page that no longer exists is recorded as `missing` and not asked for again.

`model_code`, storage, RAM and screen size come from the name with `name_parser`, and the spec
list fills what the name lacks (`Dahili Hafıza`, `RAM`, `Ekran Boyutu`, `Model`). `capacity`
is the battery or tank size from the spec list (`3000mAh`), `processor` and `connectivity` come
from it too. `brand` is D&R's own, spelled the shared way (`İnstax` → `Fujifilm`).

The first run reads ~2,500 product pages at one a second (about an hour); after that only new
products are fetched. Progress is saved every 100 pages and the run stops after 5 failures in a
row, so a stopped run continues where it left off. `--limit N` fetches at most N pages,
`--no-pages` only crawls the categories, `--offline` rebuilds the columns from the saved file.

## Groceries

Since 2026-10-26 the inflation study's grocery files have only `product_name`, `price` and the
two TÜİK codes. A price is joined to its product through the name, so each grocery scraper
writes `name` exactly as the store's daily file does. Each one has `--check`, which makes no
requests and reports how many names in the latest daily file link to exactly one id.
A name listed under two ids is never linked: the price could belong to either.

`grocery.py` holds what they share: the grocery columns, `barcode()` (from `clean.py`: 8, 12,
13 or 14 digits with a valid GS1 check digit, outside GS1's in-store ranges; stores' own codes,
produce codes and weighed-goods labels such as `2910259000004` are rejected), `pack_size()`
(from `clean_grocery.py`), `brand_as_named()`, cleaning on save (`clean_grocery.clean_row()`),
`reclean()`, the name-join report, and the product-page loop
(`fetch_pages()`: one page at a time, saved every 100 pages, stops after 5 failures in a row)
with `saved_attributes()`, which lets a run reuse the pages earlier runs fetched.

The scrapers that read product pages keep everything the page says about the product in
`attributes` (only prices, stock and ratings are left out), and fetch a page only for products
in the latest daily file that have none yet. `--limit N` fetches at most N pages, `--refresh`
fetches known products' pages again, and Sarıyer, HappyCenter, Migros, Macrocenter,
Mopaş and Şehzade have `--no-pages`.

### Marketzade

WooCommerce, like Pozitif: the public Store API (`/wp-json/wc/store/v1/products`, allowed by
`robots.txt`) returns the whole catalogue. The name is cleaned like the daily scraper does it
(HTML entities and tags removed, spaces collapsed). `barcode` is the SKU when it is a valid
barcode, else the barcode the image file is named after. On 2026-12-02, 2,724 of 2,733 daily
names (99.7%) linked to one product.

### Hakmar

Hakmar's `robots.txt` disallows `/api/`, so this does not use the JSON API the earlier version
called. Instead:

1. `sitemap.xml` lists every product link, built from the name and the id
   (`/uno-kruvasan-cikolata-kremali-30-gr-1012345-p`).
2. Each name in the latest daily file is written in that link form (`slug()`; apostrophes are
   dropped: `Kellogg's` → `kelloggs`), which finds its product.
3. The product page's schema.org `Product` data gives the barcode (`gtin13`), brand, image and
   id (`sku`); its breadcrumb gives the category. The page's Next.js payload adds the store's
   product record (`productInfo`: unit, package weight, the store's own barcode field, ...),
   the info card and the "Ürün Özellikleri" table. When `gtin13` is missing, the store's barcode
   field is used if it is a real barcode (for produce it is an in-store code and is dropped).

Only products not yet in the spec file are fetched, one page every 3 seconds. Progress is saved
every 50 pages, and the run stops after 5 failed pages in a row, so a stopped run continues where
it left off. The site stops answering after ~500 pages whatever the pace (on 2026-12-04 at 2 and
at 3 seconds a page) and answers again within an hour, so the first full run takes three runs
an hour apart. On 2026-12-04: 1,154 of 1,164 daily names (99.1%) linked to one product, 1,079
with a barcode (26 of them from the store's own barcode field); most without one are produce
and butcher items.
`--limit N` fetches at most N pages.

### Sarıyer

nopCommerce. The cards come from `POST /Catalog/OBAjaxFilterProducts`, as in the study's daily
scraper, but `robots.txt` disallows `/search?`, which is where category links redirect. So the
category id is read from the redirect header without following it, and the form's anti-forgery
token comes from `/contactus`. Only the 14 top-level categories are read; the listing includes
their subcategories. A card gives the id, name, link, the store's code (`sku`), image and sale
unit (kg / adet). The product page adds the barcode (GTIN), the manufacturer (`brand`), the full
category path and the description lines (nutrition values, ingredients, net amount, origin).
Product pages are fetched one every 1.5 seconds: at one a second the site answers 429.
On 2026-12-04: 6,357 products, 6,315 of 6,369 daily names (99.2%) linked to one product, a
page for 6,295 (23 gone; two links are broken on the site itself and give 400/404), a barcode
for 5,850 and a brand for 6,172 (737 brands; produce labelled `Manav` or `Reyondan` has none). 445 GTIN fields are left out of `barcode`: 260 are
the store's in-store numbers (produce and weighed goods, `2…`), 68 say "Belirtilmemiş", and the
rest (mostly toys and barbecue goods) are UPCs with the leading zero dropped or have a wrong
check digit.

### HappyCenter

No API: the cards are read from the aisle pages, walked like the study's daily scraper (food
groups only, down the "Reyon Seçiniz" lists, a parent aisle read only when its children do not
hold all of its products). The name is cleaned with the daily scraper's own `clean()`. Many
images are named after the barcode (`.../Uploads/8690504107453-F6DB8.png`), which gives
`barcode` when it passes the check digit; a reused picture can give a wrong one, so check brand
and size too. The product page adds the brand (the store writes it in upper-case ASCII,
`CAYKUR`; `brand_as_named()` writes it as the name does, `Çaykur`, and every product of one
store brand then takes the spelling most of its names use, so `ALGIDA`'s Magnum is `Algida`
too), the breadcrumb, the description (usually empty) and the search tags. The site has no
barcode field. `--offline` rebuilds the columns from the saved attributes without requests.
On 2026-12-04: 5,966 products, 5,864 of 5,894 daily names (99.5%) linked to one product, a
barcode for 1,561, a brand for 4,109 (the rest of the pages show none, or a supplier code that the cleaning removes).

### A101

The site reads its products from a JSON API (`rio.a101.com.tr`), as the study's daily scraper
does. One request per main category (16) returns every product of its subcategories with
its id, name, brand, barcodes, net and gross weight, storage condition, image, link and
category path, so no product pages are needed. Some products list several barcodes (one per
supplier; produce lists in-store numbers): `barcode` is the first manufacturer barcode, and
all of them are in `attributes`. A101 writes every brand in capitals (`ÜLKER`); the cleaning
writes it as the other stores do (`Ülker`). `robots.txt` disallows only the search pages.
On 2026-12-04: 8,708 products, 8,497 of 8,642 daily names (98.3%) linked to one product
(95 names are listed under two ids), a barcode for 8,451 and a brand for 8,561.

### Migros and Macrocenter

Both run the Migros group's shop software with the same JSON API, so `migros_platform.py`
serves both and `migros_specs.py` / `macrocenter_specs.py` only name the store. The cards come
from `/rest/products/search` one main category at a time (60 per page; the study's sections:
Migros's food sections, all of Macrocenter's). A card gives the product code (sku, the id
here), name, brand, category path, image, link and sale unit. The detail API
(`/rest/products/screens/<id>`) adds the barcode (`productSafetyInfo.barcodes`), the
description, ingredients, allergens, nutrition values and the supplier; it is read once per
product in the latest daily file, one a second. `robots.txt` disallows only `/arama` (search
pages) and account pages. Migros labels unbranded produce `Reyondan`; the cleaning leaves
`brand` empty for it.

The listing pages are numbered from 1 to `pageCount`; page 0 returns the same products as
page 1, so starting at 0 reads the first page twice and never the last. They are read newest
first (`sirala=son-eklenenler`), an order that stays put while the pages are read. A section
that comes back short of the API's `hitCount` is read once more; about 3% never come back (the
API counts products it does not show), so the run logs a warning for most sections. Products
are never removed from the spec file, so later runs fill in what one run misses.

On 2026-12-04:
- **Migros:** 8,064 products (7,756 listed that day), 7,234 of 7,931 daily names (91.2%)
  linked to one product, a barcode for 6,675 and a brand for 7,760. The study's latest Migros
  file is from 2026-11-27, and most of the 690 names not found have left the listing since (the
  750 g Nutella, for one, is no longer sold; the 400 g is linked).
- **Macrocenter:** 9,131 products (8,824 listed that day), 7,414 of 7,637 daily names (97.1%)
  linked, a barcode for 6,818 and a brand for 8,951.

A product's detail page, and so its barcode, is fetched only when it is in the daily file.

### Mopaş

SAP Commerce (Hybris). The cards come from the category pages linked on the home page
(`/<slug>/c/<code>?q=:relevance&page=N`, 24 a page, from page 0), as in the study's daily
scraper; past the last page the site repeats it, which ends the category. A card gives the
product code (the id), title, pack quantity (`1 Adet`), brand, link and image. The daily file
writes the title and the quantity together (`Cappy Vişne 1 L 1 Adet`), and so does `name`.
The product page's schema.org `Product` data adds the barcode (`gtin13`), brand, images and
description; its breadcrumb (without the product itself) gives the category. Loose fruit and
vegetables are listed under the store's own name (`Mopaş`); for those `brand` is left empty.
Nearly every card's quantity is the sale unit `1 Adet`, which would hide the pack count
(`Molfix … 38'li 1 Adet`), so the size is read from the title alone then
(`attributes["size_name"]`); a weight (`500 gr` on meat and dried fruit) is kept. The brand
field writes a dotless ı for i (`Molfıx`); the cleaning takes the name's spelling.
`robots.txt` disallows only the cart, checkout and account pages.
On 2026-12-04: 5,476 products, 5,356 of 5,461 daily names (98.1%) linked to one product, a
barcode for 5,087 (most without one are produce), a brand for 5,391 and a size for 5,188.

### Şehzade

A Next.js shop. The cards come from the 138 category pages listed on `/sitemap`
(`/<slug>-c-<id>`, `?sayfa=2..N`), found the way the study's daily scraper finds them (the
box around a product link that holds "Sepete Ekle"). A card gives the id (the end of
`/<slug>-<code>-p-<id>`), the name as the listing shows it and the link; the page's Next.js
data adds the full title and image. The listing **cuts long names short** (`... Kedi Maması
1,4..`), and the daily file has them that way too, so `name` stays the short form (it is the
join key) and the whole name is in `attributes["full_name"]`, which the cleaning reads the
size from. The product page gives the barcode (in the box under the store's code), the full
name and the breadcrumb. **The site shows no brand**, so `brand` is empty; match on barcode.
`robots.txt` disallows only the cart, account and search pages.
On 2026-12-04: 9,202 products, 9,092 of 9,178 daily names (99.1%) linked to one product
(14 names are listed under two ids), a page for 9,104 (17 gone), a barcode for 8,785 and a
size for 6,379 (most without one are household goods, toys and clothes). 119 names are cut
short.

### Başdaş

A Next.js shop (kommerz.io). The category pages show no barcode, so `sitemaps/products-*.xml`
gives every product link and each product page is read once: its Next.js data holds the
store's product record, whose `stockCode` is the barcode for packaged goods, with the name
(`stockName`, what the listing and the daily file show), brand, category path, images, sale
unit, description and feature table. Later runs read only links not seen before (`--refresh`
reads all again). `robots.txt` allows everything but two search filters.
On 2026-12-04: 6,136 products, 2,777 of 2,780 daily names (99.9%) linked to one product, a
barcode for 5,806 and a brand for 6,012.

### Gürmar

Gürmar runs the same shop software as Hakmar (`/<slug>-<id>-p` links, `/api/` disallowed),
so `gurmar_specs.py` reuses `hakmar_specs.py`: the sitemap's links (~13,800) find each daily
name's product, and the product page's schema.org data and Next.js payload give the barcode,
brand, category and the store's product record. Unlike Hakmar's, the site answers one page a
second. Loose produce is listed under the store's name (`GÜRMAR`); for it `brand` is left
empty. The study's Gürmar daily files for 2026-12-02 and 12-03 have only the header, so
the latest file with rows is used (`grocery.latest_daily()` skips empty ones): 2026-11-30.
On 2026-12-05: 3,265 of the 3,298 daily names (99.0%) linked to one product (20 names map to
two links, 12 Red Bull names are not in the sitemap), a barcode for 3,012 (most without one
are produce) and a brand for 3,159.

### Çağrı

The API the study's daily scraper reads (`POST api.cagri.com/product/product/all/WEB`)
gives each product's id, the store's code, name, sale unit, link and images, but no brand,
category or barcode field. So, without product pages (robots.txt disallows ~22,000 of
them by name):
- the whole catalogue is read once, **sorted by name**: the API ignores `sort=id,asc`, and
  its own order has ties that put some products on two pages and never show others (5,408 of
  7,191 in one pass);
- the first page also lists every category with its parent and every brand with its id;
  each category is read once (a product takes the deepest that lists it, as a path) and
  each brand once (the brand filter);
- the image files are named after the barcode (`product/25770/<time>-<n>-8697548420715.jpg`);
  the last number is used when it passes the check digit. Of the 5,048 that other stores also
  sell, a sample matched the same product there.
Produce is labelled `Çağrı Manav`, which the cleaning treats as "no brand".
On 2026-12-05: 7,191 products, 6,914 of 6,996 daily names (98.8%) linked to one product, a
barcode for 6,847, a brand for 7,106 and a category for all.

## Cosmetics

**`cosmetics_specs.py` makes no requests.** It builds the spec files of thirteen cosmetics stores from
the inflation study's daily files (`<INFLATION_DATAS>/13_Personal_Care/Cosmetics/<Store>/`), which,
like the grocery files, have only `product_name`, `price` and the two TÜİK codes (Flormar: a link instead
of the codes). So the files use
the grocery columns and cleaning (`grocery.GROCERY_FIELDS`, `clean_grocery.clean_row()`), go to
`data/cosmetics/clean/<store>_specs.csv`, and a price joins through the name.

| Store | Daily files | Join column in the daily file |
|---|---|---|
| Gratis | `Gratis/gratis_YYYY-MM-DD.csv` | `product_name` |
| Watsons | `Watsons/watsons_YYYY-MM-DD.csv` | `product_name` |
| Rossmann | `Rossmann/rossmann_YYYY-MM-DD.csv` | `product_name` |
| Eveshop | `Eveshop/eveshop_YYYY-MM-DD.csv` | `product_name` |
| Dermomarket | `Dermomarket/dermomarket_YYYY-MM-DD.csv` | `product_name` |
| Dermoeczanem | `Dermoeczanem/dermoeczanem_YYYY-MM-DD.csv` | `product_name` |
| Kozmela | `Kozmela/kozmela_YYYY-MM-DD.csv` | `product_name` |
| BeymenBeauty | `BeymenBeauty/beymen_beauty_YYYY-MM-DD.csv` | `product_name` |
| GoldenRose | `GoldenRose/goldenrose_YYYY-MM-DD.csv` | `product_name` |
| Flormar | `Flormar/flormar_YYYY-MM-DD.csv` | `product_name` |
| LOccitane | `LOccitane/LOccitane_YYYY-MM-DD.csv` | `product_name` |
| Pazarium | `Pazarium/pazarium_YYYY-MM-DD.csv` | `product_name` |
| Avon | `Avon/avon_YYYY-MM-DD.csv` | `product_name` |

Watsons and BeymenBeauty daily exports include `sku`, `product_url` and `image_url`
after the four price and TÜİK fields. The SKU identifies conflicting offers while the name
remains the join key. Watsons exports both cached and newly retrieved links.

1. Every daily file of the store is read, oldest first, with HTML codes in names decoded (Watsons
   writes `Arm&amp;Hammer`; the name becomes `Arm&Hammer`, and the price builder reads the daily
   file the same way so it still joins). Each name seen once is a product;
   `first_seen` / `last_seen` are the first and last file that listed it, and `tuik_code` is the
   latest file's `sub_category_number`. Avon's files of 2026-10-01 to 10-03 put the lira part of the
   price inside the quoted name (`Saç Serumu 30ml,"219`, price `99`); that part is cut off the name.
   Names whose Turkish letters were saved in a wrong code page are repaired (`repair_mojibake()`:
   `KÄ±lÄ±f` → `Kılıf`, `DÄąÅŸ` → `Dış`), so they join the same product's correct name: TasciYapi's
   files of 2026-03 to 06 and Chakra's of 2026-10-07 have such names. A name cut into unreadable
   bytes (Hausmart's `Akfix FA013 Köpük 805 300mlLS…` of 2026-10-26) is excluded
   (`not_a_product: unreadable name`).
2. There is no id, so `retailer_product_id` is the name as a link-style slug
   (`Nivea Krem 100 ml` → `nivea-krem-100-ml`). One name gives one id, so every name links.
   Where the daily file has the store's own id, that id is used instead. Two names with the same
   slug (`Ruj 01`, `RUJ 01`) get `-2`, `-3`, ...; a number that is already another name's id is
   skipped (Toyzz Shop's `... (Sarı-2)` is `...-sari-2`, so `... - Sarı` becomes `...-sari-3`).
3. `brand` is read from the start of the name, learned from the latest names of all 15 cosmetics
   stores in the study: the shortest start (one to three words) that begins names at two or more
   stores and is followed by at least four different words, none of them in 90% of its names
   (`Golden` is nearly always followed by `Rose`, so the brand is `Golden Rose`). Starts that are
   everyday words (`Duş`, `El`, `Saç`) or short words such as `La` and `The` are not brands. Best
   effort: some brands are found in two spellings (`L'Oréal` and `L'Oréal Paris`), and a brand
   that only one store sells is not found. Kozmela ends every name with ` - <brand>`
   (`... Nemlendirici Krem 50ml - Nivea`), so its brand is taken from there. Golden Rose, Flormar,
   L'Occitane and Avon sell only their own brand and leave it out of the name
   (`Dream Eyes Eyeliner - 416`), so their brand is the store's (`store_brand` in `COSMETICS`).
4. `size`, `pack_count`, `amount` and `base_unit` come from the name (`clean_grocery.pack_size`).
   `url` is the daily file's link where it has one (Flormar). `barcode` (and its page as `url`)
   comes from the store's product page where `store_barcodes.py` fetched it (see Barcodes from
   product pages below). The `category` field stays empty. See Product images below for `image_url`.
   Page text and campaign banners in Avon's list (`FİYAT`, `Paylaş:`, `%30'A VARAN İNDİRİM`) are
   excluded (`not_a_product`), so they get no price.
5. The latest daily file of each store is copied to `data/cosmetics/raw/`, where
   `price_match/build_price_sample.py` (`cosmetics_match()`) reads it. Watsons writes prices as
   `1.234,90 ₺`; the price builder reads that too. When a name is listed twice in one day with two prices
   (Eveshop), the lower price is kept.

On 2026-12-05 (latest daily file → spec file):

| Store | Products in the spec file | Names in the latest file | With a brand | With a size |
|---|---:|---:|---:|---:|
| Gratis | 16,541 | 13,680 | 8,729 | 7,995 |
| Watsons | 12,039 | 8,118 | 7,876 | 5,805 |
| Rossmann | 11,923 | 9,011 | 7,928 | 9,029 |
| Eveshop | 8,394 | 8,210 | 772 | 4,053 |
| Dermomarket | 16,456 | 12,681 | 12,773 | 12,812 |
| Dermoeczanem | 11,686 | 11,282 | 10,281 | 9,923 |
| Kozmela | 9,545 | 8,341 | 9,543 | 6,672 |
| BeymenBeauty | 28,858 | 19,213 | 15,769 | 19,681 |
| GoldenRose | 4,506 | 1,934 | 4,506 | 27 |
| Flormar | 399 | 357 | 399 | 127 |
| LOccitane | 795 | 369 | 795 | 9 |
| Pazarium | 781 | 442 | 337 | 424 |
| Avon | 1,255 | 488 | 1,255 | 769 |

Eveshop names often leave the brand out (`Color Protect Saç Kremi 290 ml`), so few of them have
one. Watsons' daily file has not changed since 2026-10-30, and 1,425 of its rows have no name.
Golden Rose and L'Occitane names rarely give a size (`Longstay Liquid Matte Lipstick - 23`). Golden Rose
renames many products, so its spec file keeps 4,506 names for 1,934 listed now.

## Hardware and DIY stores (yapı market)

**`construction_specs.py` makes no requests.** It runs the same code as `cosmetics_specs.py` (the
`Category` class and `run()`) on fifteen hardware and DIY stores in the inflation study
(`<INFLATION_DATAS>/05_Furnishings/ConstructionSuppliesMarkets/<Store>/`). The first four daily fields are
`product_name`, `price` and two TÜİK codes. Bauhaus and Koctas also save `sku`, `product_url`
and `image_url` from the product card. The SKU distinguishes variants with the same name.
PriceMatch keeps one product per name, a slug for its ID, size from the name and grocery columns.
The daily price still joins by name. Files go to `data/construction/clean/<store>_specs.csv`.

| Store | Daily files | Copy in `data/construction/raw/` |
|---|---|---|
| Bauhaus | `Bauhaus/bauhaus_YYYY-MM-DD.csv` | same name |
| Koctas | `Koctas/koctas_YYYY-MM-DD.csv` | same name |
| Nalburcuk | `Nalburcuk/nalburcuk_YYYY-MM-DD.csv` | same name |
| Afeks | `AfeksYapiMarket/afeks_YYYY-MM-DD.csv` | same name |
| Yapimaks | `yapimaks/YYYY-MM-DD.csv` | `yapimaks_YYYY-MM-DD.csv` |
| Nalburtek | `Nalburtek/Nalburtek_Products_YYYY-MM-DD.csv` | same name |
| Nalburadam | `Nalburadam/nalburadam_YYYY-MM-DD.csv` | same name |
| SanatYapi | `SanatYapiOnline/sanatyapionline_YYYY-MM-DD.csv` | same name |
| LoyaMakina | `LoyaMakina/loya_urunler_YYYY-MM-DD.csv` | same name |
| TasciYapi | `TasciYapiMarket/tasciyapi_products_YYYY-MM-DD.csv` | same name |
| Ereyon | `Ereyon/YYYY-MM-DD_Ereyonprices.csv` | `ereyon_YYYY-MM-DD.csv` |
| HanCivata | `HanCivata/han_civata_YYYY-MM-DD.csv` | same name |
| Yapiyoz | `Yapıyoz/yapiyoz_YYYY-MM-DD.csv` | same name |
| FiltasYapi | `FiltasYapi/FiltaşYapı_YYYY-MM-DD.csv` | `filtasyapi_YYYY-MM-DD.csv` |
| Hausmart | `Hausmart/hausmart_YYYY-MM-DD.csv` | same name |

Nalburdayim is in the same folder but left out: its daily files stop in March 2026.

What differs from cosmetics:

- `brand` is learned from the latest names of these fifteen stores only (a start that begins names at
  two or more of them). Product words that do that too are not brands (`not_brands` in
  `construction_specs.py`: `Yapay` çiçek, `Karabina`, `Trifonlu Kelepçe`, `Bi Metal Panç`, ...).
  Koçtaş and Yapimaks names often leave the brand out, so few of them have one.
- Prices: Nalburcuk and Ereyon write `1.130,10`, HanCivata `2.200,00TL`, SanatYapi `255,00 TL`;
  `cosmetics_price()` reads all of them. A price of `0,00 TL` or `N/A` (Nalburtek) gets no price row.
- Sizes are best effort: a model code that looks like a size (`Stanley FB533L`, `Scheppach SM 150L`)
  or a load capacity (`Max. 130kg`) can be read as one.

On 2026-12-04 (Bauhaus and Koçtaş 2026-12-05):

| Store | Products in the spec file | Names in the latest file | With a brand | With a size |
|---|---:|---:|---:|---:|
| Bauhaus | 33,123 | 29,976 | 14,608 | 6,886 |
| Koctas | 12,066 | 3,316 | 2,070 | 2,147 |
| Nalburcuk | 19,376 | 19,040 | 13,999 | 2,053 |
| Afeks | 13,165 | 12,222 | 5,434 | 2,346 |
| Yapimaks | 10,734 | 8,330 | 995 | 1,744 |
| Nalburtek | 6,747 | 5,164 | 2,333 | 827 |
| Nalburadam | 2,840 | 2,297 | 2,288 | 805 |
| SanatYapi | 7,243 | 1,526 | 5,386 | 823 |
| LoyaMakina | 1,639 | 1,605 | 1,009 | 182 |
| TasciYapi | 1,739 | 1,457 | 743 | 373 |
| Ereyon | 3,566 | 1,328 | 354 | 494 |
| HanCivata | 1,142 | 1,068 | 279 | 255 |
| Yapiyoz | 972 | 673 | 708 | 135 |
| FiltasYapi | 303 | 291 | 87 | 37 |
| Hausmart | 485 | 237 | 382 | 66 |

## Home goods stores (ev eşyası)

**`homegoods_specs.py` makes no requests.** Same code as the cosmetics and hardware stores
(`cosmetics_specs.Category`), on fourteen home goods stores in the inflation study
(`<INFLATION_DATAS>/05_Furnishings/HomeGoods/<Store>/`): furniture, textiles, kitchenware and home
appliances. One product per name, the name as a slug for the id, size from the name, grocery columns,
a price that joins through the name. Files go to `data/homegoods/clean/<store>_specs.csv`.
The Vivense collector also saves `sku`, `product_url` and `image_url`. As for Bauhaus, conflicting
cards with the same name leave both links empty. Older four-column files remain supported.

| Store | Daily files | Copy in `data/homegoods/raw/` |
|---|---|---|
| Bellona | `Bellona/Bellona_YYYY-MM-DD.csv` | `bellona_YYYY-MM-DD.csv` |
| Chakra | `Chakra/chakra_all_categories_YYYY-MM-DD.csv` | `chakra_YYYY-MM-DD.csv` |
| EnglishHome | `EnglishHome/englishhome_YYYY-MM-DD.csv` | same name |
| Ikea | `Ikea/ikea_YYYY-MM-DD.csv` | same name |
| Istikbal | `Istikbal/istikbal_YYYY-MM-DD.csv` | same name |
| Karaca | `Karaca/karaca_YYYY-MM-DD.csv` | same name |
| LCWHome | `LCW Home/lcw_home - YYYY-MM-DD.csv` | `lcwhome_YYYY-MM-DD.csv` |
| MadameCoco | `MadameCoco/madamecoco_YYYY-MM-DD.csv` | same name |
| MediaMarkt | `MediaMarkt/mediamarkt_YYYY-MM-DD.csv` | same name |
| OnlineKombi | `OnlineKombi/onlinekombi_YYYY-MM-DD.csv` | same name |
| Tchibo | `Tchibo/tchibo_ev_yasam_YYYY-MM-DD.csv` | `tchibo_YYYY-MM-DD.csv` |
| Vestel | `Vestel/vestel_YYYY-MM-DD.csv` | same name |
| Vivense | `Vivense/vivense_YYYY-MM-DD.csv` | same name |
| Jysk | `jysk/jysk_prices_YYYY-MM-DD.csv` | `jysk_YYYY-MM-DD.csv` |

Armut, in the same folder, is left out: it lists service offers (`Çamaşır makinesi tamiri | İstanbul`),
not products. LCW Home's first eleven files (`lcwhome_<date>.csv`, 2026-05-11 to 05-24) are not read.

What differs from cosmetics and hardware:

- **Brand.** Home goods names often start with a series name that several stores share (`Luna Baza`,
  `Pure Pamuk Nevresim`, IKEA's `SPRUTTIG giysi askısı`), so the brand is not learned from the names.
  - Stores that sell only their own brand get it (`store_brand`: Bellona, Chakra, IKEA, İstikbal,
    LCW Home, Madame Coco, Tchibo, Vestel, Jysk).
  - At the others the brand is a known brand at the start of the name (`known_brands()`): the brands of
    the tech and hardware spec files with three or more products, plus `HOME_BRANDS` (Karaca, Mudo Home,
    Emsan, Bella Maison, ...), minus `NOT_HOME_BRANDS`, brand names home goods names use as plain words
    (`Golden`, `Kale`, `Deluxe`). Grocery and cosmetics brands are not used (`Eti`, `Fresh`).
  - So a brand found is nearly always right, but many products have none: English Home's own products
    and most of Vivense's makers.
- Madame Coco's gift cards (`HEDİYE KARTI - Ev 1.000 TL`) are excluded (`not_a_product: gift card`).
- Istikbal writes prices as `68.876,00 TL`, Jysk as `450,00`; `cosmetics_price()` reads both.

On 2026-12-04:

| Store | Products in the spec file | Names in the latest file | With a brand | With a size |
|---|---:|---:|---:|---:|
| Bellona | 1,518 | 1,339 | 1,518 | 79 |
| Chakra | 3,738 | 1,081 | 3,738 | 201 |
| EnglishHome | 11,533 | 4,748 | 427 | 3,052 |
| Ikea | 10,438 | 9,210 | 10,438 | 630 |
| Istikbal | 1,350 | 1,293 | 1,350 | 85 |
| Karaca | 36,506 | 19,564 | 22,513 | 10,337 |
| LCWHome | 4,366 | 1,674 | 4,366 | 1,175 |
| MadameCoco | 7,572 | 3,692 | 7,572 | 1,314 |
| MediaMarkt | 655 | 493 | 501 | 355 |
| OnlineKombi | 85 | 85 | 50 | 0 |
| Tchibo | 948 | 440 | 948 | 232 |
| Vestel | 309 | 306 | 309 | 181 |
| Vivense | 48,074 | 26,782 | 2,360 | 586 |
| Jysk | 4,823 | 3,422 | 4,823 | 134 |

## Hobby stores (books, stationery, toys, music, sports)

**`hobby_specs.py` makes no requests.** Same code as the cosmetics, hardware and home goods stores
(`cosmetics_specs.Category`), on eight stores of the inflation study's recreation folder
(`<INFLATION_DATAS>/09_Recreation/<Store>/`). Files go to `data/hobby/clean/<store>_specs.csv`; a price
joins through the name.

| Store | Daily files | Store's id in the daily file |
|---|---|---|
| DR | `DR/dr_YYYY-MM-DD.csv` | `product_id` (`0002190575001`, the same ids as D&R's tech file) |
| ToyzzShop | `ToyzzShop/toyzzshop_YYYY-MM-DD.csv` | none: the name as a slug |
| ZuhalMuzik | `Zuhal_Muzik/zuhal_muzik_YYYY-MM-DD.csv` | none |
| Decathlon | `Decathlon/decathlon_YYYY-MM-DD.csv` | `product_id` (a link path), `product_url` and the card’s `image_url` when available |
| Kitapyurdu | `Kitapyurdu/kitapyurdu_YYYY-MM-DD.csv` | none |
| Sportive | `Sportive/sportive_YYYY-MM-DD.csv` | none |
| Avansas | `Avansas/avansas_YYYY-MM-DD.csv` | none |
| Korayspor | `Korayspor/korayspor_YYYY-MM-DD.csv` | none |

D&R's recreation files hold its books, stationery and toys; its electronics are the tech file
(`08_Communication/DR/`, `data/tech/`). Both use `DR` as `retailer`.

What differs from the other daily-file stores:

- **Brand.** Book titles start with everyday words many stores share (`Küçük Prens`, `Osmanlı Tarihi`,
  `TYT Matematik`), so the brand is not learned from the names. It is a known brand at the start of the
  name (`known_brands()`): `HOBBY_BRANDS` (toys: Lego, Barbie, Hot Wheels; stationery: Faber-Castell,
  Lamy, Edding; Decathlon's own brands: Quechua, Domyos, Kiprun; music: Fender, Yamaha) and the tech
  files' brands with ten or more products, minus `NOT_HOBBY_BRANDS`. Books have no brand (the daily
  files do not give the publisher); Sportive's names leave out the brand (`Dri-Fit Erkek Siyah Antrenman Tayt`).
- Some D&R files took product-card text for a name (`1 kişi favoriledi! Karl Marx Ast 699,00 TL`); those
  rows are excluded (`not_a_product`). Short D&R names (`1984`, `Av`) are real book titles.

On 2026-12-04:

| Store | Products in the spec file | Names in the latest file | With a brand | With a size |
|---|---:|---:|---:|---:|
| DR | 139,417 | 110,745 | 1,892 | 858 |
| ToyzzShop | 16,006 | 10,060 | 5,490 | 749 |
| ZuhalMuzik | 4,734 | 4,681 | 1,167 | 79 |
| Decathlon | 3,495 | 2,997 | 3,476 | 644 |
| Kitapyurdu | 1,615 | 1,169 | 1 | 19 |
| Sportive | 1,503 | 1,219 | 0 | 2 |
| Avansas | 525 | 502 | 388 | 162 |
| Korayspor | 8 | 8 | 0 | 3 |

## Health product stores (lenses, medicines, medical aids, glasses)

**`health_specs.py` makes no requests.** Same code as the other daily-file stores
(`cosmetics_specs.Category`), on nine stores of the inflation study's health folder
(`<INFLATION_DATAS>/06_Health/<Store>/`). The daily files have only the name, price and TÜİK codes:
one product per name, the name as a slug for the id, a price that joins through the name. Files go to
`data/health/clean/<store>_specs.csv`. The other folders under `06_Health` are services (hospital,
laboratory and therapy fees), not products, and are left out.

| Store | Daily files | Sells |
|---|---|---|
| LensMarket | `LensMarket/lensmarket_YYYY-MM-DD.csv` | contact lenses, solutions |
| LensOptik | `LensOptik/lensoptik_YYYY-MM-DD.csv` | contact lenses, solutions |
| LensOptikal | `LensOptikal/lensoptikal_YYYY-MM-DD.csv` | contact lenses, solutions |
| Lensci | `Lensci/lensci_YYYY-MM-DD.csv` | contact lenses, solutions |
| SelcukEcza | `Selcukecza/selcuk_ecza_YYYY-MM-DD.csv` | medicines, medical nutrition |
| Medikalcim | `Medikalcim/medikalcim_YYYY-MM-DD.csv` | wheelchairs, walkers, canes |
| Baymedikal | `Baymedikal/baymedikal_YYYY-MM-DD.csv` | wheelchairs, patient beds |
| Poylin | `Poylin/poylin_YYYY-MM-DD.csv` | wheelchairs, canes (Poylin's own) |
| GozumOptik | `GozumOptik/gozumoptik_YYYY-MM-DD.csv` | glasses frames |

The lens stores' first files (`<Store>-YYYY-MM-DD.csv`, 2026-10-16 to 10-24) are not read.

What differs from the other daily-file stores:

- **Brand.** A known brand (`HEALTH_BRANDS`) at the start of the name. Lens names often put the brand
  after a word (`1 Day Acuvue Moist`), so lens brands (`LENS_BRANDS`: Acuvue, Air Optix,
  Biofinity, Dailies, Labella, ...) are also found later in the name (`brands_anywhere`). The four lens stores
  sell the same lenses, so these products can be compared across them. Selçuk Ecza's medicines get no brand:
  the name is the medicine (`AMOKLAVIN BID 400 MG 70 ML SUS`). Gözüm Optik's frames are model codes
  (`RXO0RX8422`) and get no brand either.
- **Size.** For a medicine the size is read from the dose (`INSOVEF 2 MG 30 TB.` -> `0.002 g`), not the pack.
  A model code ending in `L` can be read as litres (`Baston Asa KY910L` -> `910 L`), as at the hardware stores.

On 2026-12-04:

| Store | Products in the spec file | Names in the latest file | With a brand | With a size |
|---|---:|---:|---:|---:|
| LensMarket | 137 | 136 | 110 | 15 |
| LensOptik | 179 | 176 | 146 | 32 |
| LensOptikal | 103 | 103 | 82 | 14 |
| Lensci | 63 | 63 | 44 | 12 |
| SelcukEcza | 5,880 | 5,679 | 133 | 4,906 |
| Medikalcim | 675 | 662 | 239 | 33 |
| Baymedikal | 574 | 568 | 501 | 72 |
| Poylin | 155 | 155 | 141 | 1 |
| GozumOptik | 32 | 30 | 0 | 0 |

## Product images (`store_images.py`)

Run after building the specs and before building prices. This covers the 59 stores in
cosmetics, construction, homegoods, hobby and health. A missing or ambiguous barcode
does not prevent a photo match. The collector fills blank `image_url` fields on clean
rows marked `ok`. It leaves raw files and every other field alone.

```bash
python scrapers/store_images.py --all --offline                 # local raw files and page caches
python scrapers/store_images.py --all --catalogs                # add public sitemaps and supported feeds
python scrapers/store_images.py BeymenBeauty Afeks --pages --limit 100
python scrapers/store_images.py Karaca --offline --history-dir "/path/to/Datas/05_Furnishings/HomeGoods/Karaca"
python price_match/build_price_sample.py
```

- Match within a store by product link or a unique name, title or URL slug. D&R uses
  the exact daily product ID including leading zeros. Older Karaca files must agree
  on the product ID and link. Conflicting matches are skipped.
- `--catalogs` reads product cards for supported stores, including Bauhaus and Vivense.
  Use `python scrapers/store_images.py Bauhaus Vivense --catalogs` for older files without photos.
  The daily spec build reads the new image and product URL columns directly. `--sitemap-dir DIR` replaces live sitemap requests with `Store.xml`
  and `Store_*.xml` files. It can also read `Store.catalog.json` containing product
  URLs mapped to `[name, image_url]`. Use `--offline` to prevent all network requests.
- `--pages` visits matched product links still missing a photo in the current daily
  file, including older barcode-only cache entries. It checks product JSON-LD, social
  metadata and product image tags, resolves relative paths and filters known placeholders.
  Use `--limit N` to cap detail requests per store. Zero means all eligible pages.
  `--dry-run` skips detail requests and writes. It can still fetch sitemaps and catalogs.
- Successful matches persist in the spec CSV. Subsequent spec builds retain them for
  the same product ID and name. Detail requests pause between pages and stop for a
  store on HTTP 403 or 429. Same-day misses are recorded in `<store>_image_misses.json`.
  A later run skips saved photos. Avoid running two writers on the same store.
- [Archived media](../data/reports/archived_media_2026-12-19.csv) lists the Watsons and Koctas
  additions to the 13 December snapshot by listing ID, SKU, source and date. Match the URL
  as well as the listing ID when checking provenance. These addresses came from historical
  exports or archived retailer pages and indexes. Live availability remains unverified.
- [Koçtaş ID matches](../data/reports/koctas_id_matches_2026-12-19.csv) records a second pass
  over 3,352 priced listings that still lacked both links. For each one, the historical
  exports identified a unique SKU for the name. Only blank fields were eligible.
  `store_images.koctas_sitemap_entries(xml, skus)` reads Koçtaş product sitemaps and
  prefers the first numbered gallery photo with the SKU in both parts of its path.
  The import also checked the title against the priced name, allowing a brand prefix.
  Archived category cards provide a second source. Indexed Koçtaş results with the
  exact product code and matching title supply product URLs only. The audit distinguishes
  capture dates from the lookup date. Live product availability remains unverified.
- [Coverage by store](../image_coverage.csv) counts populated URL fields, including
  rows with blank barcodes. The image files themselves are not downloaded by the collector.

Run offline tests with `python -m unittest discover -s tests -v`.

## Barcodes from product pages (`store_barcodes.py`)

The daily files of the cosmetics, hardware, home goods, hobby and health stores have no barcode, so a
product could only be matched across stores by its name. Twenty-six of these stores show the barcode on
their product pages, and `store_barcodes.py` reads it from there:

| Category | Stores |
|---|---|
| Cosmetics | Dermoeczanem, Dermomarket, Eveshop, GoldenRose, Kozmela, LOccitane, Gratis, Pazarium |
| Hardware and DIY | Ereyon, Hausmart, Yapimaks, Nalburcuk, Nalburadam, SanatYapi, Yapiyoz, LoyaMakina |
| Home goods | Karaca, MediaMarkt |
| Hobby | ZuhalMuzik, Kitapyurdu |
| Health | LensMarket, LensOptik, LensOptikal, Lensci, Baymedikal, GozumOptik |

1. **Links.** The store's sitemap gives the product links (`data/<category>/clean/<store>_urls.json`).
   For big stores only the links whose slug equals a spec name's slug are kept (`--discover` reads
   the sitemap again).
2. **Pages.** Each product page is opened once, one page a second (Eveshop: one every two seconds,
   it stopped answering at one a second), and saved in `data/<category>/clean/<store>_pages.json`:
   the page's image, barcode, name (JSON-LD `Product`) and heading. The barcode is the JSON-LD
   `gtin`/`gtin13`, a microdata `itemprop="gtin"`, Shopify's `barcode`, Gratis' `eanUpc`, a `Barkod` line,
   `ean` or `isbn`. A page with two or more
   different valid barcodes (colour or strength variants) gives none. A barcode must pass
   `clean.barcode()` (check digit, no in-store range). The script is resumable: it saves every 100
   pages, skips saved pages on the next run and stops a store after five failed pages in a row.
3. **Matching** (`cosmetics_specs.page_barcodes()`, run when the spec file is written). A page goes to
   the spec name whose slug equals the page's link slug, its name or its heading; only if none fits,
   the link without the store's id at its end (`-p12345`, `-p-12345`). Kozmela names also match without their
   ` - <brand>` end. A slug two names share, a page that fits two names, and a name two pages give
   different barcodes are left out: no guessing. A barcode that ends up on more than ten names of a store
   is dropped too: it is the store's placeholder, not the product's (Sanat Yapı shows one code on all 76
   colours of a paint). The matched page also fills `url`.

```
python scrapers/store_barcodes.py --all              # links (first time), pages, then the spec files
python scrapers/store_barcodes.py Karaca Eveshop     # some stores only
python scrapers/store_barcodes.py --all --apply-only # no requests: only write the spec files again
python scrapers/store_barcodes.py Kozmela --limit 20 # a test on 20 pages
```

After it, run `price_match/build_price_sample.py` so the price files carry the barcodes.

On 2026-12-09 (Yapimaks was still being fetched; it is in the next table):

| Store | Pages | With a barcode | Priced products | With a barcode |
|---|---:|---:|---:|---:|
| Dermoeczanem | 9,749 | 9,500 | 11,282 | 9,440 |
| Dermomarket | 11,155 | 10,888 | 12,681 | 10,514 |
| Eveshop | 7,654 | 5,317 | 8,210 | 5,221 |
| GoldenRose | 1,936 | 1,932 | 1,934 | 1,776 |
| Kozmela | 15,556 | 15,332 | 8,341 | 8,072 |
| LOccitane | 461 | 396 | 369 | 247 |
| Ereyon | 3,658 | 6 | 1,328 | 2 |
| Hausmart | 287 | 216 | 237 | 181 |
| Karaca | 23,226 | 20,920 | 19,564 | 10,503 |
| MediaMarkt | 325 | 204 | 493 | 181 |
| Kitapyurdu | 2,316 | 2,226 | 1,169 | 806 |
| ZuhalMuzik | 4,031 | 723 | 4,681 | 707 |
| Baymedikal | 805 | 481 | 568 | 382 |
| GozumOptik | 74 | 64 | 30 | 7 |
| Lensci | 110 | 49 | 63 | 48 |
| LensMarket | 199 | 121 | 136 | 111 |
| LensOptik | 398 | 17 | 176 | 17 |
| LensOptikal | 232 | 62 | 103 | 58 |

48,273 of these stores' 71,365 priced products have a barcode. Ereyon's pages rarely show one, and lens
pages show one barcode for many strengths, so they give few. A few barcodes belong to two spec names: mostly
one product renamed (`Bialetti Moka Express 4 Cup`, `Bialetti Moka Pot Express 4 Cup`), sometimes a page
shared by colours (Hausmart's sinks), so check the name before accepting a cross-store match.

Added on 2026-12-10:

| Store | Pages | With a barcode | Priced products | With a barcode |
|---|---:|---:|---:|---:|
| Gratis | 9,928 | 8,771 | 13,680 | 8,643 |
| Pazarium | 515 | 515 | 442 | 353 |
| Yapimaks | 8,282 | 7,279 | 8,330 | 7,208 |
| Nalburcuk | 16,962 | 13,795 | 19,040 | 13,716 |
| Nalburadam | 1,880 | 1,813 | 2,297 | 1,525 |
| SanatYapi | 1,500 | 706 | 1,502 | 587 |
| Yapiyoz | 784 | 615 | 673 | 483 |
| LoyaMakina | 1,181 | 317 | 1,605 | 316 |

The other stores of these categories were checked on 2026-12-08: Flormar, Rossmann, Afeks, HanCivata,
Nalburtek, Chakra, EnglishHome, Ikea, Istikbal, MadameCoco, Tchibo, Vivense, Avansas, Medikalcim and Poylin
show no barcode on their pages. On 2026-12-10 the rest were checked: BeymenBeauty, Avon, FiltasYapi,
TasciYapi, Bellona, LCWHome, OnlineKombi, Vestel and Jysk show none either; Watsons, Koctas, Decathlon and
Bauhaus refuse plain requests; ToyzzShop and DR build their pages with JavaScript. Sportive shows barcodes,
but its pages also carry fifty other products' barcodes, so it is left out. Korayspor shows barcodes but its eight
names match no page.

**Selçuk Ecza** (`selcukecza_barcodes.py`). The store's medicine list ("İlaç fiyat ve barkod arama",
207 pages of 30 rows) has the barcode next to each name; the inflation study's scraper reads that list but
keeps only the name and the price. The script reads every list page (one a second, about four minutes),
skips the rows the study leaves out too (a barcode with letters, makers named "... URETILMEYEN"), saves
the rows in `data/health/clean/selcukecza_pages.json` and writes the spec file again; a name gets the
barcode when the list has exactly one for it. `url` stays empty: a list page is not the product's page.
On 2026-12-10: 6,159 rows, and 5,676 of the 5,880 names have a barcode.

```
python scrapers/selcukecza_barcodes.py              # read the list, then write the spec file
python scrapers/selcukecza_barcodes.py --apply-only # no requests: only write the spec file
```

## Shared code

### `common.py`: columns and saving

`SPEC_FIELDS` is the column list every store writes. `merge_and_save()` merges a run's
rows into the existing file:

```
existing file: A, B      this run: B, C      saved: A, B, C
```

A stays, so old prices still join. B gets the new values; `first_seen` keeps the earliest
date and `last_seen` the latest. C is added. Every other field of B is replaced by the new
run, so a value the store stops giving becomes empty. The file is written to a `.part` file
first and then moved into place, so a crash never leaves half a CSV.

`common.py` also finds the inflation study's `Datas` folder (`INFLATION_DATAS`) and has the
storage and screen-size converters the scrapers share.

### Cleaning rules: `clean.py`, `clean_tech.py`, `clean_grocery.py`

Every save runs the cleaning rules on **every row of the file**, including products that have
left the store: `common.save_specs()` calls `clean_tech.clean_row()`, and
`grocery.merge_and_save()` calls `clean_grocery.clean_row()`. The rules only use the row
itself, so running them twice gives the same result. A rule that drops a value keeps it in
`quality_reason` (`model_code_removed (...)`, `brand_removed (...)`), so a re-clean with
changed rules still finds it.

`clean.py`, shared by both:

| Rule | Example |
|---|---|
| `listing_id` = store + the store's id | `POZITIF-17870` |
| Barcode: 8, 12, 13 or 14 digits, valid check digit, outside GS1's in-store ranges | `2910259000004` (weighed goods) → empty |
| Not a product → `quality_status = exclude` | Shipping fees (`Kargo Bedeli`), payment tokens (`Ödeme Jetonu`), warranty or service packages (`Garanti Paketi`, `Hizmet Paketi`) |

`clean_tech.py`:

| Rule | Example |
|---|---|
| Text fields: HTML codes decoded, HTML tags removed, spaces collapsed | `iPad &#8211; Kılıf` → `iPad – Kılıf`, `G&#252;m&#252;ş` → `Gümüş`, Samsung's `990 EVO Plus ... SSD <br>` → `990 EVO Plus ... SSD` |
| Brand: one spelling (`brands.py`) | `Beats Electronics` → `Beats` |
| Colour: not-a-colour values emptied, family in `color_group` | `XL`, `Playstation 5` → empty; `Gece Mavisi`, `Lacivert`, `Füme` → `Mavi`, `Mavi`, `Gri` |
| Family: Samsung's placeholder filled, a repeat of the brand emptied | `{size}" QLED` → `65" QLED`; Vatan `ASUS` → empty |
| Same thing written one way | `Wi-Fi + Cell` → `Wi-Fi + Cellular`, `24.000 Btu/Saat` → `24000 BTU`, `10.000mAh` → `10000 mAh`, `530L` → `530 L` |
| Model code must look like a part number: capital letters, digits, `.` `/` `-` | `Kargo-Bedeli-2`, `_Z536`, `BeatsSesPaketi...` are removed; the removed code is kept in `quality_reason` |

`clean_grocery.py`:

| Rule | Example |
|---|---|
| Pack size from the name, written one way (`size`, `pack_count`, `amount`, `base_unit`) | `1000 Gr` → `1 kg` / 1000 g; `0,5 Lt` → `500 ml`; `6X200 ml` → `6 x 200 ml` / 6 / 1200 ml; `800 Gr 4'lü` → `800 g` / 4; `12'li` → `12 adet` |
| A weight class is not a pack size: the end of a range is not read | Migros `Levrek 300/400 Kg` (one fish's weight) and `Meysu 1/5 lt` → no size, instead of `400 kg` and `5 L` |
| Size read from the product's own name where `name` is not it | Şehzade's shortened `... Kedi Maması 1,4..` → the whole name in `attributes["full_name"]`; Mopaş's `Molfix … 38'li 1 Adet` → `attributes["size_name"]`, without the sale unit `1 Adet` → `38 adet` |
| Brand: one spelling across stores (`brands.py`) | `Dr.Oetker`, `Dr Oetker` → `Dr. Oetker`; `Caykur` → `Çaykur`; `KOMILI YAG` → `Komili` |
| Brand in capitals: the name's spelling, else title case | A101 `SOFFİO` on "Soffio Pure Touch …" → `Soffio`; `ÜLKER` → `Ülker`; `KIWI` → `Kiwi` |
| Brand with a dotless ı at Mopaş: the name's spelling | `Molfıx` → `Molfix`; `Tchıbo` → `Tchibo` (elsewhere ı stays: Sarıyer's `Falım`) |
| Brand: "no brand" and supplier codes emptied | `MARKASIZ`, `Reyondan`, `Manav`, `Çağrı Manav`; HappyCenter's `DANDY` on Falım gum (a capitalised brand none of whose words is in the name; HappyCenter only) |

`python scrapers/brands.py` lists the brands the spec files still write in more than one way
(ignoring case, spaces, punctuation and Turkish letters), with the stores that use each
spelling. Add the right one to `brand_spelling.json` and re-clean.

To re-clean every tech and grocery file without scraping (after changing a rule):
`python scrapers/clean.py`.

### `name_parser.py`: specs from a name

Used for the stores whose data has only names (Beymen, Vatan, Xiaomi), and for what D&R and Huawei names add to their pages. It uses regular expressions:

| Text in the name | Becomes |
|---|---|
| `24GB Bellek` | `ram_gb 24` (a size followed by RAM / Bellek) |
| `12/256GB`, `8+128 GB`, `8G+256G`, `12 GB + 1 TB` | `ram_gb` then `storage_gb` (a memory pair); `family` ends where the pair starts |
| `1TB SSD` | `storage_gb 1024` |
| `13"` | `screen_size_in 13` |
| `Gümüş` | `color` |
| `MDH94TU/A` | `model_code` (Apple and Samsung patterns first, then codes with a dot, then a code-like word) |
| `RH80T2AP6RM.ABWPLTK`, `Ecam 220.31.SB` | `model_code` with a dot (Samsung, LG, De'Longhi appliances). A code written in two words is joined: `ECAM220.31.SB` |
| `MacBook` | `brand Apple` (a product line that names its maker) |

Graphics memory (`RTX 5060 8GB`) is skipped. Of the remaining sizes the largest is storage
and a smaller one may be RAM. These are best-effort rules, not manufacturer data. Words that
look like codes but are specs are rejected as model codes: processors (`275HX`), resolutions
(`1080P`, `4K/60FPS`), fabric types (`1500D`), `HDR10`, Wi-Fi speeds (`AX1800`) and Lenovo
laptop lines (`15AHP10`).

For an accessory, a product line names what it fits ("iPhone 17 Kılıfı"), so only the maker's
name at the start of the name counts as the brand, and none when the name says "Uyumlu".

### `brands.py`: one spelling per brand

Different stores write one brand differently. `canonical()` looks the brand up in
`brand_spelling.json` (keys are lower case, Turkish letters folded; spaces and punctuation are
ignored when looking up, so one line `dr. oetker` covers `Dr.Oetker` and `Dr Oetker`); brands
not in the list are kept as written. When two stores spell a brand differently, add a line there and run
`python scrapers/clean.py`.

## Adding a store

1. Copy the closest scraper. Its `to_spec()` returns the store's own product id (which
   `clean.prefixed_product_id()` prefixes with `<category_number><sub_category_number>-`, leading zeros
   stripped, e.g. `8` + `81301` → `881301-<base_id>`).
2. Save with `common.merge_and_save("<Store>", rows)`. The category prefix, `listing_id` and cleaning are added for you.
3. In `price_match/build_price_sample.py`, copy `samsung_match()` to `<store>_match()`, change
   the file prefix and the id column, call it from `main()`, and copy a daily file into `data/tech/raw/`.

## Pet products (Petlebi, Petzzshop, Petchef, TemizMama)

Four stores of the inflation study's recreation folder (`<INFLATION_DATAS>/09_Recreation/<Store>/`, TÜİK
`0932xxx`). The spec scrapers make no requests; `pet.py` holds the shared code (brand list, animal, pack size).
Files: `data/pet/clean/<store>_specs.csv`, prices in `data/pet/prices/` (`pet_match()` in `build_price_sample.py`),
the latest daily file copied to `data/pet/raw/`.

| Store | Join between price and spec | Barcode |
|---|---|---|
| Petlebi | `product_id` (daily files from 2026-11-06 have `product_id` and `product_url`) | `pet_barcodes.py`: product page (JSON-LD `gtin`, else the "Barkod" line); 8,505 of 8,856 priced products |
| Petzzshop | the name (md5 of the whitespace-collapsed name) | `petzzshop_barcodes.py`: its sitemap, then the product pages; 1,372 of 2,901 priced products |
| Petchef, TemizMama | the name | none: own-brand products, a barcode would not match another store |

- **Petzzshop barcodes.** A Petzzshop page is a product family and its spec names add a size
  (`... 35 Gr Small`), so a page is matched to the spec names that equal its heading or start with it. A page is
  used only when exactly one spec name fits. Families with several sizes are skipped, because the page shows the
  barcode of one size and the script cannot tell which. Those products have an empty `barcode`.
- **Cross-store matching.** Normalise a 12-digit UPC to EAN-13 by adding a leading `0` before comparing. On
  2026-12-04 Petlebi and Petzzshop share 739 barcodes among their priced products. 116 Petlebi barcodes belong to
  more than one Petlebi product (bundles, sizes), so check the name and `amount` before accepting a match.
- Both barcode scrapers are resumable (their page cache is `data/pet/clean/*_pages.json`), wait one second
  between pages and stop after five failed pages in a row. `--limit N` tests on N pages; `--apply-only` makes no
  request and only copies the cache into the spec file.

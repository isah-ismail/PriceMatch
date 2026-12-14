# Data dictionary

All files are UTF-8 CSV with a header row. Files written by this repo start with a byte
order mark (open them in Python with `encoding="utf-8-sig"`). An empty cell means the
source did not give the value, or the field does not apply (storage on a cable). Read ids
and codes as text: `0812002` must keep its leading zero.

Files are grouped by store category under `data/<category>/`. All current stores are in `data/tech/`.

| File | One row per | Key |
|---|---|---|
| `data/tech/clean/<store>_specs.csv` | Product the store has listed (including ones no longer listed) | `listing_id` |
| `data/tech/prices/<store>_prices_<date>.csv` | Product with a valid price that day | `listing_id` + `date` |
| `data/tech/raw/<file>_<date>.csv` | Daily record from the study or a local catalog scraper | the store's id column |

## Spec files: `data/tech/clean/<store>_specs.csv`

`beymen_specs.csv`, `pozitif_specs.csv`, `samsung_specs.csv`, `vatan_specs.csv`, `xiaomi_specs.csv`, `huawei_specs.csv`, `dr_specs.csv`, `pazarama_specs.csv`, `mediamarkt_specs.csv`, `teknosa_specs.csv`. Written by the scrapers and
cleaned by `scrapers/clean_tech.py` on every save. No prices.

| Column | Type | Meaning |
|---|---|---|
| `listing_id` | text | `<STORE>-<retailer_product_id>`, e.g. `BEYMEN-8812002-1865279`. One per store listing; never empty, never repeated |
| `retailer` | text | `Beymen`, `Pozitif`, `Samsung`, `Vatan`, `Xiaomi`, `Huawei`, `DR`, `Pazarama`, `MediaMarkt` or `Teknosa` |
| `retailer_product_id` | text | `<category_number><sub_category_number>-<base_id>` (leading zeros stripped from each code, e.g. `8` + `0812002` → `8812002-1865279`; `0` when missing). `<base_id>` is the store's own product id (Beymen `UrunID`, Pozitif `product_id`, Samsung `id`, Xiaomi `Commodity ID`, Huawei and D&R `Product ID`; Vatan: path of `product_url` without `.html`) |
| `model_code` | text | Manufacturer part number, e.g. `MG8H4TU/A`, `SM-A185FLBDTUR`. The key for matching across stores. Empty when the store gives none or gives its own code (see `quality_reason`). Huawei: the device model from the spec page (`SCA-LX9`), phones only |
| `barcode` | text | EAN-13 / EAN-8 / UPC with a valid check digit (`8683789039212`). The strongest key for matching across stores when both have one. D&R and Vatan: from the product page (Vatan's hidden `flixinpage` tag); Pozitif: the description's `EAN veya UPC Kodu` row, else an SKU that is a barcode. Empty for Beymen, Samsung, Huawei and Xiaomi, whose sites give none. A store code that fails the check digit, or lies in GS1's in-store ranges (D&R's own `2789...` labels), is dropped here and kept in `attributes` |
| `name` | text | Product name as the store writes it, with HTML codes decoded and spaces collapsed |
| `brand` | text | One spelling per brand (`scrapers/brand_spelling.json`). Pozitif, Samsung and D&R: from the store. Beymen: from the name, only when it is clear. Vatan: from the model code or the name, else the name's first word. Xiaomi and Huawei: always the store's own brand |
| `category` | text | The store's own category. Pozitif and Samsung: a path (`Outlet > iPhone Outlet > iPhone 15 Outlet`). D&R: a path down to the fourth level (`Elektronik > Ev Elektroniği > Kulaklıklar > Kulak İçi Kulaklıklar`). Huawei: the site's section (`Telefon`, `Akıllı Saat`). Beymen, Vatan and Xiaomi: the inflation study's group (`Cep telefonu`, `Bilgi ve iletişim aksesuarları`, ...) |
| `family` | text | Product line, e.g. `iPhone 17 Pro`, `Galaxy A18`. Never filled for Pozitif. Empty when the store's value only repeats the brand (Vatan: `ASUS`); Samsung's unfilled `{size}"` is replaced by the screen size (`65" QLED Q7F ...`) |
| `color` | text | Colour as the store writes it, in Turkish. D&R: from the product page. Huawei: only when the product comes in one colour (its price is a "from" price across colours); all colours are in `attributes["colors"]`. Values that are not colours (clothing sizes `S`/`XL`, consoles `Playstation 5`, `NS2`) are left empty |
| `color_group` | text | Colour family from `color`: `Gece Mavisi`, `Lacivert`, `Blue` → `Mavi`. Empty when the colour is unknown |
| `storage_gb` | number | Storage in GB; 1 TB = 1024. Huawei: only when the product comes in one size; all sizes are in `attributes["memory_options"]` |
| `ram_gb` | number | Memory in GB. Never filled for Samsung |
| `screen_size_in` | number | Screen size in inches |
| `capacity` | text | Non-storage capacity: `9 kg`, `508 L`, `12000 BTU` (Samsung), `3000 mAh` (D&R, from the spec list; `10.000mAh` → `10000 mAh`). The store's original text is in `attributes` |
| `processor` | text | e.g. `M5` (Pozitif), `Kirin 9030S` (Huawei, from the spec page), D&R when its spec list names one |
| `connectivity` | text | `Wi-Fi`, `Wi-Fi + Cellular`, `GPS` or `GPS + Cellular` (Pozitif; Huawei phones, tablets and watches). D&R: the spec list's `Bağlantı` as written (`Bluetooth 5.3`) |
| `condition` | text | `new`, `display` (teşhir) or `used` (ikinci el). Only compare new with new |
| `is_bundle` | text | `True` for product sets, else `False` |
| `quality_status` | text | `exclude` for things that are not products (shipping fees, payment tokens, warranty or service packages), else `ok` |
| `quality_reason` | text | Reasons separated by `; `: `not_a_product: shipping fee`, `not_a_product: payment token`, `not_a_product: warranty or service package`, `model_code_removed (<code>)` (the store's own code, e.g. `Kargo-Bedeli-2`, kept here so nothing is lost) |
| `url` | text | Product page. Beymen's is built from the id (`beymen.com/tr/p_x_<id>` redirects to the product) |
| `image_url` | text | Main image. Never filled for Beymen, Vatan or Xiaomi; Huawei only for products with a page |
| `description` | text | The store's product description as one line of plain text: spec table rows as `Çip: M5 Pro çip`, rows and paragraphs separated by ` \| `. Pozitif, D&R (its spec list: `Güç: 24W \| Batarya: 7.4V 3000mAh`) and Huawei (the page's summary). Empty for products that left the store before their page was read |
| `attributes` | JSON | Every raw attribute the store gave. Pozitif includes its raw `sku`; Beymen has `source` and `tuik_item`; Vatan also has the raw `ean` from its product page. D&R: `card` (the listing's data), `group_id` (shared by every colour of one product), `images`, and `page` (barcode, colour, `variants` = sibling ids and colours, `specs` = the spec list as a dict). Huawei: `catalog` (colours, selling points, links), `colors`, `memory_options`, `model_numbers` and `page` (`specs` = the whole spec table as `{section: {label: value}}`). From these the columns can be rebuilt without new requests (`--offline`) |
| `first_seen`, `last_seen` | date | First and last date the store listed the product (`YYYY-MM-DD`, Istanbul time). Beymen: dates of the daily files that listed it. A product with an old `last_seen` has left the store; don't show a current price for it |

## Price files: `data/tech/prices/<store>_prices_<date>.csv`

Written by `price_match/build_price_sample.py`, which prints the row count after each step.
Only rows that pass every step are saved: price above 0, in stock where reported
(Pozitif, D&R, MediaMarkt and Teknosa), id found in the spec file, `condition = new`, not a bundle,
`quality_status = ok`.

| Column | Type | Meaning |
|---|---|---|
| `listing_id` | text | As in the spec file |
| `retailer` | text | As in the spec file |
| `retailer_product_id` | text | As in the spec file |
| `date` | date | Date in the daily file's name. There is no time of day |
| `price` | number | Price above 0, as the daily file gives it |
| `currency` | text | Always `TRY` |
| `name` | text | From the spec file |
| `brand` | text | From the spec file |
| `model_code` | text | From the spec file |
| `barcode` | text | From the spec file when available |
| `url` | text | From the spec file |
| `image_url` | text | Main image URL copied from the spec file. Empty when the spec has no image. |

## Raw daily files: `data/tech/raw/`

Prices are in TL with a dot as the decimal separator. MediaMarkt and Teknosa
produce local snapshots keyed by `product_id`. Both record `product_name`, `price`,
`currency`, `category_number`, `sub_category_number`, `ean`, `brand`, `url`, `image_url`,
`in_stock`, `is_marketplace`, `is_bundle` and `category_slug`. Teknosa also records
`mpn`, `shop_id`, `shop_name` and `category_path`. Its raw `ean` may contain multiple
values separated by pipes. Only an unambiguous, valid manufacturer barcode reaches
the clean and price files.

The following columns come from the inflation study (`InflationItems/Datas/08_Communication/<Store>/`).

| Column | Beymen | Pozitif | Samsung | Vatan | Xiaomi | Huawei | D&R | Meaning |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|---|
| `product_name` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | Name as the store shows it |
| `price` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | Price that day |
| `category_number` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | TÜİK CPI main group (`8` = communication) |
| `sub_category_number` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | TÜİK CPI item code, e.g. `0812002` (mobile phones). `0` = not in the CPI basket |
| `UrunID` | ✓ | | | | | | | Store's product id |
| `product_id` | | ✓ | | | | | | Store's product id |
| `id` | | | ✓ | | | | | Store's product id (Samsung's model code) |
| `category` | | ✓ | ✓ | | | | | Store's own category |
| `categories` | | ✓ | | | | | | All of the product's categories |
| `regular_price` | | ✓ | | | | | | Price before discount |
| `sku` | | ✓ | | | | | | Store's stock code |
| `in_stock` | | ✓ | | | | | | `True` / `False` |
| `is_outlet` | | ✓ | | | | | | `True` / `False` |
| `url` | | ✓ | | | | | | Product page |
| `product_code` | | | | ✓ | | | | Manufacturer part number from the product card (since 2026-11-01) |
| `product_url` | | | | ✓ | | | | Product page; the store's product id (since 2026-11-01) |
| `Product ID` | | | | | ✓ | ✓ | ✓ | Xiaomi: groups the variants of one product (since 2026-11-02). Huawei and D&R: the store's product id (Huawei since 2026-09-28, D&R since 2026-05-31) |
| `Commodity ID` | | | | | ✓ | | | Store's id of one variant (colour / memory) (since 2026-11-02) |
| `Category` | | | | | | ✓ | | Store's own category (`Telefon`, `Akıllı Saat`, `Aksesuar`, ...) |
| `listed_on_site` | | | | | | ✓ | | `False` when no listing page shows the product; its name is then built from the link |
| `Product URL` | | | | | | ✓ | ✓ | Product page |
| `Variation ID` | | | | | | | ✓ | D&R's variant id (kept in `attributes`) |
| `Brand` | | | | | | | ✓ | Brand as D&R writes it |
| `In Stock` | | | | | | | ✓ | `True` / `False` |
| `Product Original Cost` | | | | | | | ✓ | Price before discount |
| `Category Path` | | | | | | | ✓ | Store's own category (`Elektronik > Ev Elektroniği > Kulaklıklar`) |
| `Image URL` | | | | | | | ✓ | Product image |

# Grocery files: `data/grocery/`

Grocery stores (Marketzade, Hakmar, Sarıyer, HappyCenter, A101, Migros, Macrocenter, Mopaş, Şehzade, Başdaş, Gürmar, Çağrı) have their own columns: colour, storage or RAM would always
be empty, and products are matched across stores by barcode. The inflation study's grocery daily
files have no product id, so prices are joined to products by **name**.

## Grocery spec files: `data/grocery/clean/<store>_specs.csv`

Written by the grocery scrapers and cleaned by `scrapers/grocery.py` on every save.

| Column | Type | Meaning |
|---|---|---|
| `listing_id` | text | `<STORE>-<retailer_product_id>`, e.g. `MARKETZADE-10000`. One per store listing |
| `retailer` | text | `Marketzade`, `Hakmar`, `Sariyer`, `HappyCenter`, `A101`, `Migros`, `Macrocenter`, `Mopas`, `Sehzade`, `Basdas`, `Gurmar` or `Cagri` |
| `retailer_product_id` | text | The store's own product id. Migros and Macrocenter: the product code (sku), which also names its images |
| `barcode` | text | EAN-13 / EAN-8 / UPC with a valid check digit, the key for matching across stores. Empty when the store gives none, or only its own code: produce PLUs and weighed-goods labels in GS1's in-store ranges (`2910259000004`) mean another product at another store. Marketzade: SKU or image file name; Hakmar, Sarıyer: product page; HappyCenter: image file name only (a reused picture can give a wrong one); A101: the product list's barcodes (the first manufacturer one; some products list several suppliers' barcodes, all in `attributes["barcodes"]`); Migros, Macrocenter: the product detail API (`attributes["page"]["barcodes"]`); Mopaş: the product page's `gtin13`; Şehzade: the product page; Başdaş: the store's product code (`stockCode`); Gürmar: product page, as Hakmar; Çağrı: the image file name (the last number) |
| `name` | text | Exactly as the store's daily file writes it: the join key to the daily prices. Şehzade's listing (and daily file) cuts long names short (`... Kedi Maması 1,4..`); its whole name is in `attributes["full_name"]`, and `size` is read from that |
| `brand` | text | The store's brand, one spelling per brand across stores (`scrapers/brand_spelling.json`: `Dr.Oetker`, `Dr Oetker` → `Dr. Oetker`; `Caykur` → `Çaykur`; `Heınz` → `Heinz`). Sarıyer: the page's "Üretici"; HappyCenter: the store's upper-case brand written as the product name writes it (`CAYKUR` → `Çaykur`; abbreviations such as `KOMILI YAG` → `Komili`); A101 writes every brand in capitals: the name's spelling, else title case (`ÜLKER` → `Ülker`). Empty for products whose page has not been fetched, for the stores' words for "no brand" (`MARKASIZ`; Migros's `Reyondan`, Sarıyer's `Manav` and Çağrı's `Çağrı Manav` on unbranded produce), and for HappyCenter's supplier codes (`DANDY` on Falım gum); always empty at Şehzade, whose site shows no brand, and for Mopaş's and Gürmar's loose produce (listed under the store's name); the store's value is then in `quality_reason` |
| `category` | text | The store's category path |
| `tuik_code` | text | TÜİK CPI item code from the daily file, e.g. `0111101`. Empty for products not in the latest daily file |
| `size` | text | Pack size from the name, written one way: `500 g`, `1.5 kg`, `250 ml`, `1.5 L`, `6 x 200 ml`, `12 adet`, `100 yaprak` (`1000 Gr` → `1 kg`, `0,5 Lt` → `500 ml`). When the name gives several, the first (`Tat 1210 G (Ketçap 650 G-Mayonez 560 G)` → `1.21 kg`). Empty when the name gives none (fresh produce sold per kg) |
| `pack_count` | number | Pieces in the pack when the name says: `6` for `6x200 ml`, `4` for `800 Gr 4'lü`. Empty otherwise |
| `amount` | number | The pack's total in `base_unit`: `6x200 ml` → `1200`, `1 kg` → `1000`. A weight next to a piece count is taken as the total (`800 Gr 4'lü` → `800`); a few names give one piece's weight instead (`Nescafe Gold 2 Gr 14 Lü` → `2`), so check small amounts that have a `pack_count` |
| `base_unit` | text | `g`, `ml`, `adet` or `yaprak`. With `amount`, gives the price per kg or litre |
| `url` | text | Product page |
| `image_url` | text | Product image |
| `quality_status` | text | `ok`, or `exclude` for fees and services (same rules as the tech files) |
| `quality_reason` | text | Why a row is excluded, and `brand_removed (<brand>)` when the store's brand was left out (`MARKASIZ`, `Reyondan`, a supplier code), kept here so nothing is lost |
| `attributes` | JSON | Raw data from the store, without prices. Marketzade: attributes and SKU. Hakmar: `product` (schema.org data), `breadcrumb`, `info` (the store's product record: unit, package weight, its barcode field), `card`, `features`, `page_name`, `fetched`. Sarıyer, HappyCenter, İdeal: `card` (the listing card: link, image, store code or aisle) and `page` (everything parsed from the product page: barcode, manufacturer or brand, breadcrumb, description lines, tags, `fetched` date; `{"missing": true}` when the page is gone). A101: `product` (the API's product record without price, stock and campaigns: brand, net and gross weight, storage condition, sale unit, images, categories), `barcodes` and `listed_in` (the store's category pages that list it). Migros, Macrocenter: `card` (the API's listing record without prices and badges) and `page` (the detail API: `barcodes`, `description` lines, `properties` by group — `MAIN` ingredients and allergens, `NUTRITIONAL` values, `LEGAL`, `OTHER` —, `supplier`, `images`, `category`). Mopaş: `size_name` (the title without the sale unit `1 Adet`, which `size` is read from), `card`, `listed_in` and `page` (`product`: schema.org data without offers, `breadcrumb`, `images`). Şehzade: `full_name`, `card` (with the listing's Next.js `record`), `listed_in` and `page` (`name`, `barcode_text`, `breadcrumb`, `images`). Gürmar: as Hakmar. Çağrı: `record` (the API's product record without prices, stock and campaigns: code, sale unit, seo, images), `category` (the path) and `brand` (id, name, slug). Başdaş: `url`, `fetched`, `record` (the store's product record without price, stock and campaign fields) and `schema_org` |
| `first_seen` / `last_seen` | date | First and last day the scraper saw the product |

## Grocery price files: `data/grocery/prices/<store>_prices_<date>.csv`

Written by `price_match/build_price_sample.py`. Steps: price above 0, name linked to exactly one
product in the spec file (a name listed under two ids is skipped: the price could be either one),
`quality_status = ok`.

| Column | Type | Meaning |
|---|---|---|
| `listing_id`, `retailer`, `retailer_product_id` | text | As in the spec file |
| `date` | date | Date in the daily file's name |
| `price` | number | Price above 0, as the daily file gives it |
| `currency` | text | Always `TRY` |
| `name`, `brand`, `barcode`, `size`, `url`, `image_url` | text | From the spec file |
| `amount`, `base_unit` | number, text | From the spec file: price ÷ `amount` × 1000 is the price per kg or litre when `base_unit` is `g` or `ml` |

## Grocery raw daily files: `data/grocery/raw/`

Copied unchanged from the inflation study (`InflationItems/Datas/01_Food/<Store>/`). Columns:
`product_name`, `price`, `category_number` (`1` = food), `sub_category_number` (TÜİK item code).

# Cosmetics files: `data/cosmetics/`

Cosmetics stores (Gratis, Watsons, Rossmann, Eveshop, Dermomarket, Dermoeczanem, Kozmela, BeymenBeauty, GoldenRose, Flormar, LOccitane, Pazarium, Avon) use the grocery columns above,
in the same three folders. Written by `scrapers/cosmetics_specs.py` from the inflation study's daily
files only (no requests); prices by `price_match/build_price_sample.py` (`cosmetics_match()`).
Where they differ from the grocery files:

| Column | Cosmetics |
|---|---|
| `retailer` | `Gratis`, `Watsons`, `Rossmann`, `Eveshop`, `Dermomarket`, `Dermoeczanem`, `Kozmela`, `BeymenBeauty`, `GoldenRose`, `Flormar`, `LOccitane`, `Pazarium` or `Avon` |
| `retailer_product_id` | `<category_number><sub_category_number>-<slug>` (leading zeros stripped, e.g. `131312022-nivea-krem-100-ml`). One per name |
| `brand` | Read from the start of the name (the first words that begin names at two or more cosmetics stores, see `scrapers/README.md`). Empty when no brand is found; Eveshop names often leave it out. Kozmela: the brand its names end with (`... 50ml - Nivea`). Golden Rose, Flormar, L'Occitane, Avon: the store's own brand |
| `url` | Flormar: the daily file's link. Dermoeczanem, Dermomarket, Eveshop, GoldenRose, Kozmela, LOccitane: the product page a barcode came from. Empty otherwise |
| `barcode` | Dermoeczanem, Dermomarket, Eveshop, GoldenRose, Kozmela, LOccitane, Gratis, Pazarium: from the store's product page, fetched by `scrapers/store_barcodes.py`, where its name matches one spec name (see `scrapers/README.md`, Barcodes from product pages). Empty at the other stores, and for names no page matched |
| `category` | Empty in these daily files |
| `image_url` | Main product photo from daily files, retailer sitemaps, catalogs or product pages. Matched independently of the barcode and copied into prices. Empty if no photo was matched. |
| `attributes` | `{"source": "inflation study daily files"}` |
| `first_seen` / `last_seen` | First and last daily file that listed the name |
| `price` (price files) | Watsons' `1.234,90 ₺` is read as `1234.9`. A name listed twice in one day keeps the lower price |

Raw daily files (`data/cosmetics/raw/`): copied unchanged from `InflationItems/Datas/13_Personal_Care/Cosmetics/<Store>/`
by `cosmetics_specs.py`. Same columns as the grocery ones (`category_number` `13` = personal care);
Flormar's have `product_name`, `price` and `url` only.

# Hardware and DIY store files: `data/construction/`

Hardware and DIY stores (Bauhaus, Koctas, Nalburcuk, Afeks, Yapimaks, Nalburtek, Nalburadam, SanatYapi,
LoyaMakina, TasciYapi, Ereyon, HanCivata, Yapiyoz, FiltasYapi, Hausmart) use the grocery columns, in the
same three folders, the same way as the cosmetics files above. Written by `scrapers/construction_specs.py`
from the inflation study's daily files only (no requests); prices by `price_match/build_price_sample.py`
(`cosmetics_match()` with the `data/construction` folder).

| Column | Hardware and DIY stores |
|---|---|
| `retailer` | One of the fifteen store names above |
| `retailer_product_id` | `<category_number><sub_category_number>-<slug>` (leading zeros stripped). One per name |
| `brand` | Read from the start of the name, learned from these fifteen stores (see `scrapers/README.md`). Empty when no brand is found |
| `name` | TasciYapi's names with broken Turkish letters (files of 2026-03 to 06: `KÄ±rmÄ±zÄ±`) are repaired (`Kırmızı`) |
| `quality_status` | `exclude` for a name cut into unreadable bytes (`not_a_product: unreadable name`, one Hausmart name) |
| `barcode`, `url` | Ereyon, Hausmart, Yapimaks, Nalburcuk, Nalburadam, SanatYapi, Yapiyoz, LoyaMakina: from the store's product page, fetched by `scrapers/store_barcodes.py`, where its name matches one spec name (see `scrapers/README.md`, Barcodes from product pages); `url` is that page. Empty at the other stores |
| `category` | Empty in these daily files |
| `image_url` | Main product photo from daily files, retailer sitemaps, catalogs or product pages. Matched independently of the barcode and copied into prices. Empty if no photo was matched. |
| `price` (price files) | `1.130,10`, `2.200,00TL` and `255,00 TL` are read as `1130.1`, `2200.0`, `255.0`. `0,00 TL` and `N/A` get no row |

Raw daily files (`data/construction/raw/`): copied unchanged from
`InflationItems/Datas/05_Furnishings/ConstructionSuppliesMarkets/<Store>/` by `construction_specs.py`,
renamed `<store>_<date>.csv` where the study names them otherwise (Yapimaks, Ereyon, FiltasYapi).
Columns `product_name`, `price`, `category_number`, `sub_category_number` (`0` where the study gave none).

# Home goods store files: `data/homegoods/`

Home goods stores (Bellona, Chakra, EnglishHome, Ikea, Istikbal, Karaca, LCWHome, MadameCoco, MediaMarkt,
OnlineKombi, Tchibo, Vestel, Vivense, Jysk) use the grocery columns, in the same three folders, the same
way as the cosmetics and hardware store files. Written by `scrapers/homegoods_specs.py` from the inflation
study's daily files only (no requests); prices by `price_match/build_price_sample.py`
(`cosmetics_match()` with the `data/homegoods` folder).

| Column | Home goods stores |
|---|---|
| `retailer` | One of the fourteen store names above |
| `retailer_product_id` | `<category_number><sub_category_number>-<slug>` (leading zeros stripped). One per name |
| `brand` | The store's own brand at one-brand stores (IKEA, Jysk, Bellona, ...); elsewhere a known brand at the start of the name (see `scrapers/README.md`). Empty when none is found (most English Home and Vivense products) |
| `name` | Chakra's names with broken Turkish letters (file of 2026-10-07: `KÄ±lÄ±f`) are repaired (`Kılıf`) |
| `barcode`, `url` | Karaca, MediaMarkt: from the store's product page, fetched by `scrapers/store_barcodes.py`, where its name matches one spec name (see `scrapers/README.md`, Barcodes from product pages); `url` is that page. Empty at the other stores |
| `category` | Empty in these daily files |
| `image_url` | Main product photo from daily files, retailer sitemaps, catalogs or product pages. Matched independently of the barcode and copied into prices. Empty if no photo was matched. |
| `quality_status` | `exclude` for Madame Coco's gift cards (`not_a_product: gift card`) |
| `price` (price files) | `68.876,00 TL` (Istikbal) and `450,00` (Jysk) are read as `68876.0` and `450.0` |

Raw daily files (`data/homegoods/raw/`): copied unchanged from `InflationItems/Datas/05_Furnishings/HomeGoods/<Store>/`
by `homegoods_specs.py`, renamed `<store>_<date>.csv` where the study names them otherwise (Bellona, Chakra,
LCW Home, Tchibo, Jysk). Columns `product_name`, `price`, `category_number`, `sub_category_number`.

# Hobby store files: `data/hobby/`

Hobby stores (DR, ToyzzShop, ZuhalMuzik, Decathlon, Kitapyurdu, Sportive, Avansas, Korayspor) use the
grocery columns, in the same three folders, the same way as the cosmetics, hardware and home goods files.
Written by `scrapers/hobby_specs.py` from the inflation study's daily files only (no requests); prices by
`price_match/build_price_sample.py` (`cosmetics_match()` with the `data/hobby` folder).

| Column | Hobby stores |
|---|---|
| `retailer` | One of the eight store names above (`DR` is D&R, as in the tech files) |
| `retailer_product_id` | `<category_number><sub_category_number>-<base_id>` (leading zeros stripped). `<base_id>` is `product_id` for D&R (`0002190575001`) and Decathlon (link path); elsewhere the name as a link-style slug |
| `brand` | A known toy, stationery, sports or music brand at the start of the name (see `scrapers/README.md`). Empty for books |
| `url` | Decathlon: the daily file's `product_url`. Kitapyurdu, ZuhalMuzik: the product page a barcode came from |
| `barcode` | Kitapyurdu, ZuhalMuzik: from the store's product page, fetched by `scrapers/store_barcodes.py`, where its name matches one spec name (see `scrapers/README.md`, Barcodes from product pages) (Kitapyurdu: the ISBN) |
| `category` | Empty in these daily files |
| `image_url` | Main product photo from daily files, retailer sitemaps, catalogs or product pages. Matched independently of the barcode and copied into prices. Empty if no photo was matched. |
| `quality_status` | `exclude` for D&R's product-card text rows (`not_a_product`) |

Raw daily files (`data/hobby/raw/`): copied unchanged from `InflationItems/Datas/09_Recreation/<Store>/` by
`hobby_specs.py`. Columns `product_name`, `price`, `category_number`, `sub_category_number`; D&R adds
`product_id`, Decathlon `product_id` and `product_url`.

# Health product store files: `data/health/`

Health product stores (LensMarket, LensOptik, LensOptikal, Lensci, SelcukEcza, Medikalcim, Baymedikal, Poylin,
GozumOptik) use the grocery columns, in the same three folders, the same way as the other daily-file stores.
Written by `scrapers/health_specs.py` from the inflation study's daily files only (no requests); prices by
`price_match/build_price_sample.py` (`cosmetics_match()` with the `data/health` folder).

| Column | Health product stores |
|---|---|
| `retailer` | One of the nine store names above |
| `retailer_product_id` | `<category_number><sub_category_number>-<slug>` (leading zeros stripped). One per name |
| `brand` | A known lens, medical aid or pharmacy brand; lens brands also later in the name (`1 Day Acuvue Moist` -> `Acuvue`). Empty for medicines and glasses frames |
| `size`, `amount`, `base_unit` | From the name. For medicines this is the dose (`2 MG` -> `0.002 g`), not the pack |
| `barcode`, `url` | LensMarket, LensOptik, LensOptikal, Lensci, Baymedikal, GozumOptik: from the store's product page, fetched by `scrapers/store_barcodes.py`, where its name matches one spec name (see `scrapers/README.md`, Barcodes from product pages); `url` is that page. Few lens names get one: a lens page has many strengths and one barcode. SelcukEcza: the barcode from the store's medicine list, read by `scrapers/selcukecza_barcodes.py` (`url` stays empty). Empty at the other stores |
| `category` | Empty in these daily files |
| `image_url` | Main product photo from daily files, retailer sitemaps, catalogs or product pages. Matched independently of the barcode and copied into prices. Empty if no photo was matched. |

Raw daily files (`data/health/raw/`): copied unchanged from `InflationItems/Datas/06_Health/<Store>/` by
`health_specs.py`. Columns `product_name`, `price`, `category_number` (`06` = health), `sub_category_number`.

# Pet product store files: `data/pet/`

Pet stores (Petlebi, Petzzshop, Petchef, TemizMama, Getir) use the grocery columns plus `animal`, in
the same three folders. Written by `scrapers/petlebi_specs.py`, `petzzshop_specs.py`, `petchef_specs.py` and
`temizmama_specs.py` from the inflation study's daily files; prices by `price_match/build_price_sample.py`
(`pet_match()`).

| Column | Pet stores |
|---|---|
| `retailer_product_id` | `<category_number><sub_category_number>-<base_id>` (leading zeros stripped). `<base_id>` is `product_id` for Petlebi; md5 of the name (first 10 characters) for others |
| `brand` | A known pet brand at the start of the name (`pet.BRANDS`). Empty when none is found |
| `animal` | `kedi`, `köpek`, `kuş`, `balık`, `kemirgen`, ... from the name (Petzzshop also from its link); empty when unclear |
| `barcode` | EAN-13 (a UPC-12 keeps its 12 digits: add a leading `0` to compare). Petlebi 8,505 of 8,856 priced, Petzzshop 1,372 of 2,901, empty at Petchef and TemizMama |
| `url`, `image_url` | The product page and its main image. Petlebi: the price files carry both for every product; Petzzshop: only where a barcode page was matched |
| `size`, `amount`, `base_unit` | Pack size as written, its total in `g`, `ml` or pieces, and the unit |

Raw daily files (`data/pet/raw/`): copied unchanged from `InflationItems/Datas/09_Recreation/<Store>/`. Columns
`product_name`, `price`, `category_number`, `sub_category_number`; Petlebi adds `product_id` and `product_url`.

# 30-day price history: `data/<category>/prices/price_history_30d.csv.gz`

Written by `price_match/build_price_history.py` directly from the inflation study's last 30 days of daily files (`2026-11-10` to `2026-12-09`) without copying raw files into this repository. Gzip-compressed UTF-8 CSV (readable directly by `pandas.read_csv()` or Python `gzip`) containing only the three columns needed for 1-month price-change charts:

| Column | Type | Meaning |
|---|---|---|
| `listing_id` | text | Exact `listing_id` from `data/<category>/clean/<store>_specs.csv` (join here for `name`, `retailer`, `brand`, `barcode`, `url`, `image_url`) |
| `date` | date | Daily price date (`YYYY-MM-DD`) |
| `price` | number | Valid TRY price (> 0) for that listing on that date |

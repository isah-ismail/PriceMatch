# PriceMatch: data collection and processing

Team 1's part of PriceMatch, a price comparison site like Cimri or Akakçe. This repo
collects product details for the MVP stores, cleans them, and joins them to the daily
prices so the other teams get one file per store and day: what the product is, where to
buy it and what it costs.

Tech stores include **Beymen**, **Pozitif**, **Samsung**, **Vatan**, **Xiaomi**, **Huawei**, **D&R**, **Pazarama**, **MediaMarkt** and **Teknosa**.
Grocery stores: **Marketzade**, **Hakmar**, **Sarıyer**, **HappyCenter**, **A101**, **Migros**,
**Macrocenter**, **Mopaş**, **Şehzade**, **Başdaş**, **Gürmar**, **Çağrı** and **İdeal** (in `data/grocery/`).
Cosmetics stores: **Gratis**, **Watsons**, **Rossmann**, **Eveshop**, **Dermomarket**, **Dermoeczanem**, **Kozmela**,
**BeymenBeauty**, **Golden Rose**, **Flormar**, **L'Occitane**, **Pazarium** and **Avon** (in `data/cosmetics/`).
Hardware and DIY stores (yapı market): **Bauhaus**, **Koçtaş**, **Nalburcuk**, **Afeks**, **Yapimaks**, **Nalburtek**,
**Nalburadam**, **SanatYapi**, **LoyaMakina**, **TasciYapi**, **Ereyon**, **HanCivata**, **Yapıyoz**, **FiltaşYapı** and
**Hausmart** (in `data/construction/`).
Home goods stores (ev eşyası): **Bellona**, **Chakra**, **English Home**, **IKEA**, **İstikbal**, **Karaca**, **LCW Home**,
**Madame Coco**, **MediaMarkt**, **OnlineKombi**, **Tchibo**, **Vestel**, **Vivense** and **Jysk** (in `data/homegoods/`).
Hobby stores (books, stationery, toys, music, sports): **D&R**, **Toyzz Shop**, **Zuhal Müzik**, **Decathlon**,
**Kitapyurdu**, **Sportive**, **Avansas** and **Korayspor** (in `data/hobby/`).
Health product stores (lenses, medicines, medical aids, glasses): **LensMarket**, **LensOptik**, **LensOptikal**,
**Lensci**, **Selçuk Ecza**, **Medikalcim**, **Baymedikal**, **Poylin** and **Gözüm Optik** (in `data/health/`).
Pet product stores: **Petlebi**, **Petzzshop**, **Petchef** and **TemizMama** (in `data/pet/`). Petlebi and Petzzshop sell the
same brands, so their products are matched by `barcode`.
Alcohol and tobacco price lists: 15 newspapers, price trackers and shop lists, e.g. **BirGün**, **TekelList**,
**KarekodMigros** (in `data/alcohol/`). Bank card fees and insurance premiums: **Akbank**, **DenizBank**,
**Garanti BBVA**, **DASK**, **Enuygun Sigorta**, **TamamlayiciSaglik** and **Türkiye Finans** (in `data/finance/`).
Services from the study's daily files: school and university fees (`data/education/`), restaurant and canteen menus
(`data/restaurants/`), hotels and dormitories (`data/accommodation/`), new cars and motorcycles (`data/vehicles/`),
hospital, clinic and laboratory prices (`data/health_services/`) and Hepsiemlak rent ads (`data/rent/`).

## How the data flows

```
 inflation study's daily price files             our spec scrapers
 (one file per store and day)                    (what each product is)
          │                                                │
          ▼                                                ▼
   data/tech/raw/                                  data/tech/clean/
 beymen_2026-11-06.csv                           beymen_specs.csv
   UrunID 1865279, 109277.32 TL                    listing_id BEYMEN-1865279
          │                                         model_code MG8H4TU/A, 256 GB, ...
          │                                                │
          └──────────────► price_match/ ◄──────────────────┘
                     joins on the store's product id
                                  │
                                  ▼
                          data/tech/prices/
                  beymen_prices_2026-11-06.csv
          listing_id, price, currency, name, brand, model_code, url
```

Most daily prices come from `InflationResearchStudy/InflationItems/Datas`.
For MediaMarkt and [Teknosa](scrapers/README.md#teknosa), the tech scrapers
collect prices and specs together from public category pages. The price builder
joins each day's offers to the clean catalog using the store's product id.

Every new price CSV includes `image_url` after `url`. The builder copies the value from
the matching clean spec and leaves it blank when the spec has no image. Each run
rebuilds only the latest daily file for each store. Across cosmetics, construction, home goods,
hobby and health, an image can be matched even when the barcode is blank or ambiguous.
See [image collection](scrapers/README.md#product-images-store_imagespy),
[image coverage](image_coverage.csv) (priced listings across the five daily-file categories),
and [barcode coverage](barcode_coverage.csv) for current totals.

For the 1-month price-change chart, each category also includes a compact gzipped history file
`data/<category>/prices/price_history_30d.csv.gz` (`listing_id`, `date`, `price`).
`price_match/build_price_history.py` uses the study files and local daily tech snapshots.

## Layout

```
scrapers/            spec scrapers and their shared code (see scrapers/README.md)
  pozitif_specs.py   Pozitif's public product API
  samsung_specs.py   Samsung's public product API
  vatan_specs.py     no requests: reads the names and codes in the inflation study's daily files
  xiaomi_specs.py    no requests: reads the names in the inflation study's daily files
  huawei_specs.py    the study's daily files + Huawei's catalogue API and public spec pages (model, screen, RAM, storage)
  dr_specs.py        the study's daily files + D&R's category and product pages (barcode, colour, spec list)
  mediamarkt_tech_specs.py  tech prices and specs from MediaMarkt category pages
  teknosa_tech_specs.py     tech prices and specs from Teknosa category pages
  marketzade_specs.py  grocery: Marketzade's public WooCommerce API
  hakmar_specs.py    grocery: Hakmar's sitemap and product pages
  sariyer_specs.py   grocery: Sarıyer's category listings and product pages (GTIN, manufacturer)
  happycenter_specs.py  grocery: HappyCenter's aisle pages and product pages (brand)
  a101_specs.py      grocery: A101's product API (barcodes in the listing)
  migros_specs.py    grocery: Migros's product API + product details (barcode, ingredients)
  macrocenter_specs.py  grocery: Macrocenter, same API as Migros
  migros_platform.py the Migros group's API, shared by migros_specs.py and macrocenter_specs.py
  mopas_specs.py     grocery: Mopaş's category pages and product pages (barcode, brand)
  sehzade_specs.py   grocery: Şehzade's category pages and product pages (barcode, full name)
  basdas_specs.py    grocery: Başdaş's sitemap and product pages (barcode, brand)
  gurmar_specs.py    grocery: Gürmar, same shop software as Hakmar (sitemap and product pages)
  cagri_specs.py     grocery: Çağrı's product API (category, brand, barcode from image names)
  ideal_specs.py     grocery: İdeal's category pages and product pages (barcode, brand)
  grocery.py         grocery columns, product-page loop, merge-and-save
  cosmetics_specs.py cosmetics: no requests; the 13 cosmetics stores from the study's daily files
  construction_specs.py hardware/DIY: no requests; the 15 yapı market stores, same way as cosmetics
  homegoods_specs.py home goods: no requests; the 14 ev eşyası stores, same way as cosmetics
  hobby_specs.py     hobby: no requests; the 8 book, stationery, toy and sports stores, same way
  health_specs.py    health: no requests; the 9 lens, pharmacy, medical aid and optician stores, same way
  alcohol_specs.py   alcohol and tobacco: no requests; 15 price lists from the study's daily files, specs and prices
  finance_specs.py   bank card fees and insurance: no requests; the study's daily files, specs and prices
  services_specs.py  education, restaurants, hotels and dorms, cars and motorcycles, outpatient care, rent: same way
  pet.py             pet: shared code (brand, animal, size, spec file) of the four pet store scrapers
  petlebi_specs.py, petzzshop_specs.py, petchef_specs.py, temizmama_specs.py   pet: no requests; the study's daily files
  pet_barcodes.py, petzzshop_barcodes.py   pet: barcode and image from the product pages of Petlebi and Petzzshop (requests)
  beymen_specs.py    no requests: reads the names in the inflation study's daily files
  common.py          columns, merge-and-save, paths
  clean.py           shared cleaning rules (barcode, listing_id, not-a-product); re-cleans every file
  clean_tech.py      tech cleaning rules, applied every time a tech spec file is saved
  clean_grocery.py   grocery cleaning rules (pack size, brand), applied on every grocery save
  name_parser.py     storage, RAM, screen, colour, model code and brand from a name
  brands.py          one spelling per brand (brand_spelling.json)
  store_images.py, image_catalogs.py, product_images.py   product image URL collection (sitemaps, catalogs, pages)
  catalog_barcodes.py   barcode collection (URL/filename EAN-13s, Akinon/Ticimax APIs, targeted priced pages)
price_match/
  build_price_sample.py   data/<category>/raw + data/<category>/clean -> data/<category>/prices
  build_price_history.py  last 30 days of available prices -> data/<category>/prices/price_history_30d.csv.gz
tests/
  test_store_images.py    offline unit tests for image, barcode, and prefixed ID pipelines
data/                one folder per store category
  tech/              Beymen, Pozitif, Samsung, Vatan, Xiaomi, Huawei, D&R, Pazarama, MediaMarkt, Teknosa
    raw/             daily price files from the inflation study and local scrapers
    clean/           cleaned spec files, one per store
    prices/          price files: one per store and day, plus `price_history_30d.csv.gz`
  grocery/           Marketzade, Hakmar, Sarıyer, HappyCenter, A101, Migros, Macrocenter, Mopaş, Şehzade, Başdaş, Gürmar, Çağrı, İdeal (same three folders)
  cosmetics/         Gratis, Watsons, Rossmann, Eveshop, Dermomarket, Dermoeczanem, Kozmela, BeymenBeauty, Golden Rose, Flormar, L'Occitane, Pazarium, Avon (same three folders, grocery columns)
  construction/      Bauhaus, Koçtaş, Nalburcuk, Afeks, Yapimaks, Nalburtek, Nalburadam, SanatYapi, LoyaMakina, TasciYapi, Ereyon, HanCivata, Yapıyoz, FiltaşYapı, Hausmart (same three folders, grocery columns)
  homegoods/         Bellona, Chakra, English Home, IKEA, İstikbal, Karaca, LCW Home, Madame Coco, MediaMarkt, OnlineKombi, Tchibo, Vestel, Vivense, Jysk (same three folders, grocery columns)
  hobby/             D&R, Toyzz Shop, Zuhal Müzik, Decathlon, Kitapyurdu, Sportive, Avansas, Korayspor (same three folders, grocery columns)
  health/            LensMarket, LensOptik, LensOptikal, Lensci, Selçuk Ecza, Medikalcim, Baymedikal, Poylin, Gözüm Optik (same three folders, grocery columns)
  pet/               Petlebi, Petzzshop, Petchef, TemizMama, Getir (same three folders, grocery columns plus `animal`)
data/reports/        missing_urls.py and format_check.py output (missing_urls.csv is not in git: 65 MB)
missing_urls.py      every clean listing without a URL, and a per-store summary
format_check.py      every store's clean and price files checked against the shared columns
docs/                weekly reports, scraper notes and week 1 audits (history)
Archive/ideal/       İdeal, taken out of the data (not in data/ any more)
DATA_DICTIONARY.md   every column of every file
image_coverage.csv   image URL coverage across the 59 daily-file stores
barcode_coverage.csv barcode coverage and cross-store overlap by store
```

## Setup

Python 3.9 or later.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

`beymen_specs.py` reads the inflation study's `Datas` folder. It looks for
`InflationResearchStudy`. If yours is elsewhere, set `INFLATION_DATAS`:

```bash
export INFLATION_DATAS="$HOME/Desktop/AI 201/DataScraping/InflationResearchStudy/InflationItems/Datas"
```

## Running it

From the repository root:

```bash
python scrapers/pozitif_specs.py            # ~15 requests, ~1 min
python scrapers/samsung_specs.py            # 21 requests, ~1 min
python scrapers/beymen_specs.py             # no requests; reads every Beymen daily file
python scrapers/vatan_specs.py              # no requests; reads every Vatan daily file since 2026-11-01
python scrapers/xiaomi_specs.py             # no requests; reads every Xiaomi daily file since 2026-11-02
python scrapers/huawei_specs.py             # ~125 requests the first time (~3 min), ~7 after; reads Huawei daily files since 2026-09-28
python scrapers/dr_specs.py                 # ~2,500 product pages the first time (~1 h), then ~70 + new products; reads D&R daily files since 2026-05-31
python scrapers/mediamarkt_tech_specs.py   # daily prices and specs
python scrapers/teknosa_tech_specs.py      # daily prices and specs, requires Google Chrome
python scrapers/marketzade_specs.py         # grocery; ~29 requests, ~1 min
python scrapers/hakmar_specs.py             # grocery; 1 request + one per new product (first run ~1,200, ~40 min)
python scrapers/sariyer_specs.py            # grocery; ~350 requests + one per new product (first run ~6,300, ~2.5 h)
python scrapers/happycenter_specs.py        # grocery; ~900 requests + one per new product (first run ~5,900, ~1 h)
python scrapers/a101_specs.py               # grocery; ~17 requests, ~1 min
python scrapers/migros_specs.py             # grocery; ~130 requests + one per new product (first run ~6,500, ~2 h)
python scrapers/macrocenter_specs.py        # grocery; ~130 requests + one per new product (first run ~5,900, ~2 h)
python scrapers/mopas_specs.py              # grocery; ~440 requests + one per new product (first run ~5,350, ~2 h)
python scrapers/sehzade_specs.py            # grocery; ~500 requests + one per new product (first run ~9,100, ~3.5 h)
python scrapers/basdas_specs.py             # grocery; ~3 requests + one per new product (first run ~6,100, ~2.4 h)
python scrapers/gurmar_specs.py             # grocery; 1 request + one per new product (first run ~3,300, ~1.2 h)
python scrapers/cagri_specs.py              # grocery; ~1,100 requests, ~20 min
python scrapers/ideal_specs.py              # grocery; ~70 requests + one per new product (first run ~2,650, ~1 h)
python scrapers/cosmetics_specs.py          # cosmetics; no requests; reads every daily file of the 13 stores, copies the latest to data/cosmetics/raw/
python scrapers/construction_specs.py       # hardware/DIY; no requests; the 15 stores' daily files, copies the latest to data/construction/raw/
python scrapers/homegoods_specs.py          # home goods; no requests; the 14 stores' daily files, copies the latest to data/homegoods/raw/
python scrapers/hobby_specs.py              # hobby; no requests; the 8 stores' daily files, copies the latest to data/hobby/raw/
python scrapers/health_specs.py             # health; no requests; the 9 stores' daily files, copies the latest to data/health/raw/
python scrapers/petlebi_specs.py --datas <Datas folder>   # pet; no requests; also petzzshop_specs.py, petchef_specs.py, temizmama_specs.py
python scrapers/pet_barcodes.py             # pet; one request per Petlebi product without a barcode (~1.5 s each, resumable)
python scrapers/petzzshop_barcodes.py --discover   # pet; Petzzshop's sitemap, then without --discover its ~7,600 pages (~2 h, resumable)
python scrapers/store_images.py --all --catalogs   # photos for the 59 stores in the five daily-file categories
python price_match/build_price_sample.py    # seconds
```

The scrapers **update** their file in `data/tech/clean/` instead of replacing it: new products
are added, products that left the store are kept (old prices still join), and
`first_seen` / `last_seen` record when each was listed. They are safe to run any number of
times. Every save re-cleans the whole file, so a file is never older than the cleaning rules.

After changing a rule in `clean.py`, `clean_tech.py`, `clean_grocery.py` or
`brand_spelling.json`, re-clean every tech and grocery file without scraping:

```bash
python scrapers/clean.py
```

### Adding a newer price day

Copy that day's daily files from the inflation study into `data/tech/raw/` without changing
them (`08_Communication/Beymen/beymen_<date>.csv`, `PozitifTeknoloji/pozitifTeknoloji_<date>.csv`,
`Samsung/samsung_<date>.csv`, `VatanComputer/vatan_computer_<date>.csv`, `Xiaomi/xiaomi_urunler_<date>.csv`, `Huawei/huawei_<date>.csv`, `DR/dr_<date>.csv`). Run the scrapers first so new products are in the spec files,
then run the price builder: it always uses the newest file in `data/tech/raw/` for each store.
Grocery files go to `data/grocery/raw/` the same way (`01_Food/Marketzade/marketzade_<date>.csv`,
`Hakmar/hakmar_<date>.csv`, `Sariyer/sariyer_<date>.csv`, `HappyCenter/happycenter_<date>.csv`,
`A101/a101_<date>.csv`, `Migros/migros_<date>.csv`,
`Macrocenter/macrocenter_<date>.csv`, `Mopas/mopas_<date>.csv`, `sehzade/sehzade_<date>.csv`,
`Basdas/basdas_<date>.csv`, `Gurmar/gurmar_prices_<date>.csv`, `Cagri/cagri_<date>.csv`, `Ideal/ideal_<date>.csv`; the older `sariyermarket_`,
`a101_kapida_` and `macrocenter_prices_` files stop at 2026-11-02).
Cosmetics files need no copying: `cosmetics_specs.py` copies each store's latest daily file
(`13_Personal_Care/Cosmetics/<Store>/<store>_<date>.csv`) to `data/cosmetics/raw/`.
Hardware store files need no copying either: `construction_specs.py` copies each store's latest daily
file (`05_Furnishings/ConstructionSuppliesMarkets/<Store>/`) to `data/construction/raw/<store>_<date>.csv`, and
`homegoods_specs.py` those of `05_Furnishings/HomeGoods/<Store>/` to `data/homegoods/raw/<store>_<date>.csv`,
`hobby_specs.py` those of `09_Recreation/<Store>/` to `data/hobby/raw/`, and `health_specs.py` those of
`06_Health/<Store>/` to `data/health/raw/`.

Copy only the days you need. The whole inflation study's data is about 4 GB.

## IDs

**Grocery daily files have no id.** Since 2026-10-26 the inflation study's grocery files hold only
the name, price and TÜİK codes, so a grocery price is joined to its product through the name.
The grocery scrapers write `name` exactly as the daily file does, and the price builder links a
name only when it belongs to exactly one product id. Across stores, grocery products are matched
by `barcode` (EAN-13), not `model_code`.

Every spec and price file has these three columns:

| Column | Example | Made by | Means |
|---|---|---|---|
| `retailer_product_id` | `8812002-1865279` | This repo | `<category_number><sub_category_number>-<base_id>` (leading zeros stripped from each code, e.g. `8` + `81301` → `881301-<base_id>`), keeping every listing unique within a store |
| `listing_id` | `BEYMEN-8812002-1865279` | This repo | One store listing: `<STORE>-<retailer_product_id>`. Unique across all stores and the key joining `*/clean/` and `*/prices/` |
| `model_code` | `MG8H4TU/A` | The manufacturer | Manufacturer part number, the same at every store. Not unique: empty when the store gives none, and one code can be several listings (see below) |

`listing_id` is the key for offers and prices (`clean.prefixed_product_id()` / `clean.listing_id()`).
The id that groups listings of the same product across stores (`product_id`) is made by
Team 2 (matching), not here.
Samsung's base ids are its model codes, so its `listing_id` contains a `/`
(`SAMSUNG-8812002-SM-A185FLBDTUR`, `SAMSUNG-80-AC071RN4DKG/EU`); encode it in URLs.
Vatan has no store product id, so its base id is the link's path (`VATAN-8812002-iphone-15-128-gb-akilli-telefon-mavi`).

### For the matching team

`listing_id` says **which listing** a row is, never which product. Two stores' ids for the
same iPhone have nothing in common. Matching compares what the product is instead: above all `model_code`, the manufacturer's part number, which is the same at every store, then `brand`, `family`, `color`, `storage_gb`, `ram_gb`, `screen_size_in` and `capacity`:

| model_code | Beymen | Pozitif |
|---|---|---|
| `MG8H4TU/A` (iPhone 17 Pro 256 GB Kozmik Turuncu) | `BEYMEN-1865279`, 109,277.32 TL | `POZITIF-479386`, 111,499.00 TL |

The matching output is a table that gives each listing a `product_id`
(`BEYMEN-1865279 → P1`, `POZITIF-479386 → P1`). The website then shows every offer of `P1`,
cheapest first. Things to watch:

- **Skip empty model codes.** pandas `merge` joins empty (NaN) keys with each other, which
  pairs unrelated products. Drop rows without a `model_code` before joining on it.
- **One code can be several listings.** On 2026-11-06, 102 shared codes give 105 Beymen–Pozitif
  pairs. At Beymen one code is often sold in several colours, so also compare `color` and `storage_gb`.
- **Compare new with new.** The price files already contain only new, non-bundle products.
- **Most Beymen listings have no model code** (28% do). About half of those (5,385 of 10,018) are accessories: phone cases, watch straps and chargers, mostly from small makers, and only 76 have a brand. Other stores are unlikely to sell the same item: Pozitif's accessories are branded (Beats, ZAGG, Apple, Satechi) and have model codes. Most of the rest are small appliances, game consoles and audio, which other stores may sell. For those, matching has to use the name, brand, colour and storage, and an uncertain match should stay unmatched.

## What is in the data now

Spec files: Beymen from its daily files up to 2026-11-08, Pozitif and Samsung scraped on
2026-11-11. Prices from 2026-11-06:

| | Beymen | Pozitif | Samsung |
|---|---:|---:|---:|
| Products in the spec file | 13,893 | 1,374 | 1,398 |
| With a model code | 3,875 (28%) | 1,233 (90%) | 1,398 (100%) |
| With a brand | 1,532 (11%) | 1,363 (99%) | 1,398 (100%) |
| With an image | 0 | 1,374 | 1,398 |
| With a description | 0 | 1,303 | 0 |
| Rows in the 2026-11-06 daily price file | 11,583 | 1,303 | 348 |
| Saved to `data/tech/prices/` | 11,583 | 633 | 341 |

The price builder prints the count after each step. Pozitif loses most rows
to its stock flag (468 out of stock), then display and used units (73), then bundles (123)
and non-products (6).

**Cross-store matches by model code:** Beymen and Pozitif share 212 model codes; 102 of
them have a price at both stores on 2026-11-06. Beymen and Samsung share 119 (32 priced at
both). Pozitif and Samsung share none: Pozitif sells mostly Apple, Samsung only Samsung.

## Known gaps

- **Beymen has no images**, and its brand and model code come only from the product name.
  Accessory names rarely say the maker, so most accessories have neither. Show the image of
  the same `model_code` from another store.
- **At Beymen a model code alone is not proof of a match.** One code is often sold in several
  colours (KitchenAid `5KSM175PS` in 11). Also compare `color` and `storage_gb`.
- **Compare new with new.** Pozitif's display and used units share the new product's model code.
- **Descriptions at Pozitif, D&R and Huawei.** Pozitif's `description` holds the store's spec
  table and text; D&R's (2,362 of 2,480) its spec list (`Güç: 24W | Batarya: 7.4V 3000mAh`);
  Huawei's (77 of 118) the page's summary. They can fill in what the columns miss. Samsung's
  product API gives none, and Beymen's, Vatan's and Xiaomi's daily files have only the name.
- **Barcodes (GTIN/EAN).** MediaMarkt and Teknosa expose codes on category pages.
  D&R's product pages give one for 2,379 of 2,480 products
  (1,536 of the 1,599 priced on 2026-11-29), in the `barcode` column of the spec and price files.
  The store's in-store numbers (Volkano's `2789…` codes) are left out, since other stores cannot
  share them. Pozitif uses the EAN-13 barcode as the
  SKU for 41 accessories (Zore, I-Pro, Lito), so for those `model_code` is the barcode.
- **Grocery prices join by name.** The grocery daily files have no id, so a price links to a
  product only when its name belongs to exactly one product: 99.1% (Hakmar), 99.2% (Sarıyer),
  99.5% (HappyCenter), 98.3% (A101), 97.1% (Macrocenter), 91.2% (Migros), 98.1% (Mopaş),
  99.1% (Şehzade), 99.9% (Başdaş), 99.0% (Gürmar) and 98.8% (Çağrı) of the latest
  files' names. The rest are new since the spec run, have left the store, or are listed under
  two ids.
- **Migros's daily file is old.** The study's latest Migros file is from 2026-11-27, and most of
  its names that do not link are products Migros no longer lists.
- **Migros and Macrocenter list about 97% of their products.** Their API counts some products
  it never shows. Products are never removed from a spec file, so running the two scrapers on
  more days fills in what one run misses.
- **Grocery barcodes differ by store.** Hakmar (1,079 of 1,154) and Sarıyer (5,850 of 6,357)
  give them on the product page, A101 (8,451 of 8,708) in its product list, and Migros (6,675
  of 8,064) and Macrocenter (6,818 of 9,131) in their product detail API, which is read only
  for products in the daily file. Mopaş (5,087 of 5,476), Şehzade (8,785 of 9,202) and Başdaş
  (5,806 of 6,136) give them on the product page, and Gürmar (3,012 of 3,265) like Hakmar.
  Çağrı (6,847 of 7,191) and HappyCenter (1,561 of 5,966) have no barcode field; theirs come
  from image file names, which can be wrong when a picture is reused, so check brand and size too.
  Produce and weighed goods have in-store numbers only, and those are left empty.
  On 2026-12-05, 10,934 barcodes are sold by two or more grocery stores, 5,810 by three or more
  and 2,142 by five or more.
- **Gürmar's prices are from 2026-11-30.** The study's Gürmar files for 2026-12-02 and 12-03
  have only a header, so the latest one with prices is used.
- **No brand at Şehzade.** Its site shows none, so match its products on barcode. Its listing
  (and daily file) also cuts long names short; the whole name is in `attributes`.
- **İdeal is left out.** ideal.com.tr's TLS certificate expired on 2026-12-03, so its spec scraper
  was never run, and the study's İdeal daily files stop that day. The scraper and the last daily
  file are in `archive/ideal/`, with how to bring the store back.
- **Huawei prices are "from" prices.** One price per product, the lowest across its colours and
  memory sizes, so `color`, `storage_gb` and `ram_gb` are filled only for products that come in
  one; the options are in `attributes`. Huawei's spec pages give a model number (`SCA-LX9`) for
  phones only; match the rest on `family`.
- **Software licences** (Microsoft 365, Office) stay in Pozitif's data as products. Shipping fees, payment tokens and warranty or service packages are marked `exclude`.

## Rules
- **Don't save the CSVs from Excel.** Excel rewrites dates and long numbers and breaks the next
  run. If it happens, `git checkout -- data/` restores the committed files.

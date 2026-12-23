from pathlib import Path
import html
import hashlib
import logging
import re
import pandas as pd


TEAM_ROOT = Path(__file__).resolve().parents[1]
TECH = TEAM_ROOT / "data/tech"
RAW = TECH / "raw"
SPECS = TECH / "clean"
OUT = TECH / "prices"
GROCERY = TEAM_ROOT / "data/grocery"
COSMETICS = TEAM_ROOT / "data/cosmetics"
CONSTRUCTION = TEAM_ROOT / "data/construction"
HOMEGOODS = TEAM_ROOT / "data/homegoods"
HOBBY = TEAM_ROOT / "data/hobby"
HEALTH = TEAM_ROOT / "data/health"
PET = TEAM_ROOT / "data/pet"
LOGS = TEAM_ROOT / "logs"

log = logging.getLogger("build_price_sample")
BEYMEN_NO_PRICE = 99999

SPEC_COLUMNS = ["listing_id", "retailer_product_id", "name", "brand", "model_code", "barcode", "url",
                "image_url", "condition", "is_bundle", "quality_status"]

OUTPUT_COLUMNS = ["listing_id", "retailer", "retailer_product_id", "date", "price", "currency",
                  "name", "brand", "model_code", "barcode", "url", "image_url"]

GROCERY_SPEC_COLUMNS = ["listing_id", "retailer_product_id", "name", "brand", "barcode", "size",
                        "amount", "base_unit", "url", "image_url", "quality_status"]

# amount and base_unit (the pack's total in g, ml or pieces) give the price per kg or litre.
GROCERY_OUTPUT_COLUMNS = ["listing_id", "retailer", "retailer_product_id", "date", "price", "currency",
                          "name", "brand", "barcode", "size", "amount", "base_unit", "url", "image_url"]


PET_SPEC_COLUMNS = ["listing_id", "retailer_product_id", "name", "brand", "barcode", "animal", "size",
                    "amount", "base_unit", "url", "image_url", "quality_status"]

PET_OUTPUT_COLUMNS = ["listing_id", "retailer", "retailer_product_id", "date", "price", "currency",
                      "name", "brand", "barcode", "animal", "size", "amount", "base_unit", "url", "image_url"]


_PREFIXED_ID_RE = re.compile(r"^(\d+)-(.+)$")


def base_product_id(pid):
    """Strip the '<cat><subcat>-' prefix from specs retailer_product_id for daily-file joins."""
    text = str(pid or "")
    match = _PREFIXED_ID_RE.match(text)
    return match.group(2) if match else text


def merge_by_base_id(day, specs, id_col="retailer_product_id"):
    """Join a daily DataFrame (unprefixed store id) to specs (prefixed retailer_product_id)."""
    left = day.rename(columns={id_col: "_base_id"})
    right = specs.copy()
    right["_base_id"] = right["retailer_product_id"].map(base_product_id)
    return left.merge(right, on="_base_id", how="inner").drop(columns="_base_id")


def latest_raw_file(file_prefix, raw= RAW):
    pattern = "^" + re.escape(file_prefix) + r"_(\d{4}-\d{2}-\d{2})\.csv$"

    name_files = []
    for path in raw.glob("*.csv"):
        match = re.match(pattern, path.name)
        if match:
            date = match.group(1)
            name_files.append((date, path))

    if not name_files:
        log.error("No %s_YYYY-MM-DD.csv file in %s", file_prefix, raw)
        raise SystemExit(1)

    name_files.sort()
    return name_files[-1]


def keep_new_products(day):
    is_new = day["condition"] == "new"
    not_bundle = day["is_bundle"] == "False"
    is_product = day["quality_status"] == "ok"

    return day[is_new & not_bundle & is_product]


def save(day, retailer, date, out= OUT, columns= OUTPUT_COLUMNS):
    day["retailer"] = retailer
    day["date"] = date
    day["currency"] = "TRY"
    day = day[columns].sort_values("listing_id")

    out.mkdir(parents= True, exist_ok= True)

    out_file = out / f"{retailer.lower()}_prices_{date}.csv"
    day.to_csv(out_file, index= False, encoding= "utf-8-sig")

    log.info("Saved %s (%d rows)", out_file.name, len(day))


def beymen_match():
    date, path = latest_raw_file("beymen")
    log.info("Beymen %s %s", date, path.name)

    beymen_day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["UrunID", "price"])
    beymen_day = beymen_day.rename(columns={"UrunID": "retailer_product_id"})
    beymen_day["price"] = pd.to_numeric(beymen_day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(beymen_day))

    beymen_day = beymen_day[beymen_day["price"] > 0]
    # 99,999 TL is Beymen's "no price" marker, not a price: products priced 89,999 and 167,999 both jumped
    # to exactly 99,999 on later days (an iPhone 17 went up to it, an espresso machine down to it).
    beymen_day = beymen_day[beymen_day["price"] != BEYMEN_NO_PRICE]
    log.info("Valid priced items: %s", len(beymen_day))

    beymen_specs = pd.read_csv(SPECS / "beymen_specs.csv", dtype= str, encoding= "utf-8-sig")
    beymen_specs = beymen_specs[SPEC_COLUMNS]

    beymen_day = merge_by_base_id(beymen_day, beymen_specs)
    log.info("Items found in the spec file: %s", len(beymen_day))

    beymen_day = keep_new_products(beymen_day)
    log.info("New, non-bundle products: %s", len(beymen_day))

    save(beymen_day, "Beymen", date)


def pozitif_match():
    date, path = latest_raw_file("pozitifTeknoloji")
    log.info("Pozitif %s %s", date, path.name)

    pozitif_day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["product_id", "price", "in_stock"])
    pozitif_day = pozitif_day.rename(columns={"product_id": "retailer_product_id"})
    pozitif_day["price"] = pd.to_numeric(pozitif_day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(pozitif_day))

    pozitif_day = pozitif_day[pozitif_day["price"] > 0]
    log.info("Valid priced items: %s", len(pozitif_day))

    pozitif_day = pozitif_day[pozitif_day["in_stock"] == "True"]
    log.info("In stock items: %s", len(pozitif_day))

    pozitif_specs = pd.read_csv(SPECS / "pozitif_specs.csv", dtype= str, encoding= "utf-8-sig")
    pozitif_specs = pozitif_specs[SPEC_COLUMNS]

    pozitif_day = merge_by_base_id(pozitif_day, pozitif_specs)
    log.info("Items found in the spec file: %s", len(pozitif_day))

    pozitif_day = keep_new_products(pozitif_day)
    log.info("New, non-bundle products: %s", len(pozitif_day))

    save(pozitif_day, "Pozitif", date)


def samsung_match():
    date, path = latest_raw_file("samsung")
    log.info("Samsung %s %s", date, path.name)

    samsung_day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["id", "price"])
    samsung_day = samsung_day.rename(columns={"id": "retailer_product_id"})
    samsung_day["price"] = pd.to_numeric(samsung_day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(samsung_day))

    samsung_day = samsung_day[samsung_day["price"] > 0]
    log.info("Valid priced items: %s", len(samsung_day))

    samsung_specs = pd.read_csv(SPECS / "samsung_specs.csv", dtype= str, encoding= "utf-8-sig")
    samsung_specs = samsung_specs[SPEC_COLUMNS]

    samsung_day = merge_by_base_id(samsung_day, samsung_specs)
    log.info("Items found in the spec file: %s", len(samsung_day))

    samsung_day = keep_new_products(samsung_day)
    log.info("New, non-bundle products: %s", len(samsung_day))

    save(samsung_day, "Samsung", date)


def setup_logging():
    LOGS.mkdir(parents= True, exist_ok= True)
    logging.basicConfig(
        level= logging.INFO,
        format= "%(asctime)s [%(levelname)s] %(message)s",
        datefmt= "%Y-%m-%d %H:%M:%S",
        handlers= [logging.StreamHandler(), logging.FileHandler(LOGS / "build_price_sample.log", encoding= "utf-8")],
    )


def vatan_id(url):
    # Same id as scrapers/vatan_specs.py: the link's path without ".html"
    path = url.split("vatanbilgisayar.com", 1)[-1].strip("/")
    return path.removesuffix(".html")


def vatan_match():
    date, path = latest_raw_file("vatan_computer")
    log.info("Vatan %s %s", date, path.name)

    vatan_day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["product_url", "price"])
    vatan_day["retailer_product_id"] = vatan_day["product_url"].map(vatan_id)
    vatan_day = vatan_day.drop(columns= "product_url")
    vatan_day["price"] = pd.to_numeric(vatan_day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(vatan_day))

    vatan_day = vatan_day[vatan_day["price"] > 0]
    log.info("Valid priced items: %s", len(vatan_day))

    vatan_specs = pd.read_csv(SPECS / "vatan_specs.csv", dtype= str, encoding= "utf-8-sig")
    vatan_specs = vatan_specs[SPEC_COLUMNS]

    vatan_day = merge_by_base_id(vatan_day, vatan_specs)
    log.info("Items found in the spec file: %s", len(vatan_day))

    vatan_day = keep_new_products(vatan_day)
    log.info("New, non-bundle products: %s", len(vatan_day))

    save(vatan_day, "Vatan", date)


def xiaomi_match():
    date, path = latest_raw_file("xiaomi_urunler")
    log.info("Xiaomi %s %s", date, path.name)

    xiaomi_day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["Commodity ID", "price"])
    xiaomi_day = xiaomi_day.rename(columns={"Commodity ID": "retailer_product_id"})
    xiaomi_day["price"] = pd.to_numeric(xiaomi_day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(xiaomi_day))

    xiaomi_day = xiaomi_day[xiaomi_day["price"] > 0]
    log.info("Valid priced items: %s", len(xiaomi_day))

    xiaomi_specs = pd.read_csv(SPECS / "xiaomi_specs.csv", dtype= str, encoding= "utf-8-sig")
    xiaomi_specs = xiaomi_specs[SPEC_COLUMNS]

    xiaomi_day = merge_by_base_id(xiaomi_day, xiaomi_specs)
    log.info("Items found in the spec file: %s", len(xiaomi_day))

    xiaomi_day = keep_new_products(xiaomi_day)
    log.info("New, non-bundle products: %s", len(xiaomi_day))

    save(xiaomi_day, "Xiaomi", date)


def huawei_match():
    date, path = latest_raw_file("huawei")
    log.info("Huawei %s %s", date, path.name)

    huawei_day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["Product ID", "price"])
    huawei_day = huawei_day.rename(columns={"Product ID": "retailer_product_id"})
    huawei_day["price"] = pd.to_numeric(huawei_day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(huawei_day))

    huawei_day = huawei_day[huawei_day["price"] > 0]
    log.info("Valid priced items: %s", len(huawei_day))

    huawei_specs = pd.read_csv(SPECS / "huawei_specs.csv", dtype= str, encoding= "utf-8-sig")
    huawei_specs = huawei_specs[SPEC_COLUMNS]

    huawei_day = merge_by_base_id(huawei_day, huawei_specs)
    log.info("Items found in the spec file: %s", len(huawei_day))

    huawei_day = keep_new_products(huawei_day)
    log.info("New, non-bundle products: %s", len(huawei_day))

    save(huawei_day, "Huawei", date)


def dr_match():
    date, path = latest_raw_file("dr")
    log.info("DR %s %s", date, path.name)

    dr_day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["Product ID", "price", "In Stock"])
    dr_day = dr_day.rename(columns={"Product ID": "retailer_product_id"})
    dr_day["price"] = pd.to_numeric(dr_day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(dr_day))

    dr_day = dr_day[dr_day["price"] > 0]
    log.info("Valid priced items: %s", len(dr_day))

    dr_day = dr_day[dr_day["In Stock"] == "True"]
    log.info("In stock items: %s", len(dr_day))

    dr_specs = pd.read_csv(SPECS / "dr_specs.csv", dtype= str, encoding= "utf-8-sig")
    dr_specs = dr_specs[SPEC_COLUMNS]

    dr_day = merge_by_base_id(dr_day, dr_specs)
    log.info("Items found in the spec file: %s", len(dr_day))

    dr_day = keep_new_products(dr_day)
    log.info("New, non-bundle products: %s", len(dr_day))

    save(dr_day, "DR", date)


def pazarama_match():
    specs_file = SPECS / "pazarama_specs.csv"
    if not specs_file.exists():
        log.warning("Pazarama: no %s yet (run scrapers/pazarama_specs.py first); skipped", specs_file.name)
        return
    date, path = latest_raw_file("pazarama")
    log.info("Pazarama %s %s", date, path.name)

    day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["product_name", "price"])
    day["retailer_product_id"] = day["product_name"].map(pet_name_id)
    day = day.drop(columns= "product_name")
    day["price"] = pd.to_numeric(day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(day))

    day = day[day["price"] > 0]
    log.info("Valid priced items: %s", len(day))

    day = day.sort_values("price").drop_duplicates("retailer_product_id")

    specs = pd.read_csv(specs_file, dtype= str, encoding= "utf-8-sig")
    specs = specs[SPEC_COLUMNS]

    day = merge_by_base_id(day, specs)
    log.info("Items found in the spec file: %s", len(day))

    day = keep_new_products(day)
    log.info("New, non-bundle products: %s", len(day))

    save(day, "Pazarama", date)


def catalog_tech_match(retailer):
    """Join a locally scraped tech snapshot by the store's product id."""
    prefix = retailer.lower()
    specs_file = SPECS / f"{prefix}_specs.csv"
    if not specs_file.exists():
        log.warning("%s (tech): no %s yet (run scrapers/%s_tech_specs.py first); skipped",
                    retailer, specs_file.name, prefix)
        return
    date, path = latest_raw_file(prefix, RAW)
    log.info("%s (tech) %s %s", retailer, date, path.name)

    day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["product_id", "price", "in_stock"])
    day = day.rename(columns={"product_id": "retailer_product_id"})
    day["price"] = pd.to_numeric(day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(day))

    day = day[day["price"] > 0]
    log.info("Valid priced items: %s", len(day))

    day = day[day["in_stock"] == "True"]
    log.info("In stock items: %s", len(day))

    day = day.sort_values("price").drop_duplicates("retailer_product_id")

    specs = pd.read_csv(specs_file, dtype= str, encoding= "utf-8-sig")
    specs = specs[SPEC_COLUMNS]

    day = merge_by_base_id(day, specs)
    log.info("Items found in the spec file: %s", len(day))

    day = keep_new_products(day)
    log.info("New, non-bundle products: %s", len(day))

    save(day, retailer, date, OUT)


def mediamarkt_tech_match():
    catalog_tech_match("MediaMarkt")


def teknosa_tech_match():
    catalog_tech_match("Teknosa")


def grocery_match(retailer, file_prefix):
    # Grocery daily files have no id: a price is linked through its name, and only
    # when that name belongs to exactly one product in the spec file
    specs_file = GROCERY / "clean" / f"{retailer.lower()}_specs.csv"
    if not specs_file.exists():
        log.warning("%s: no %s yet (run its spec scraper first); skipped", retailer, specs_file.name)
        return
    date, path = latest_raw_file(file_prefix, GROCERY / "raw")
    log.info("%s %s %s", retailer, date, path.name)

    day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["product_name", "price"])
    day["name"] = day["product_name"].str.split().str.join(" ")
    day = day.drop(columns= "product_name")
    day["price"] = pd.to_numeric(day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(day))

    day = day[day["price"] > 0]
    log.info("Valid priced items: %s", len(day))

    specs = pd.read_csv(specs_file, dtype= str, encoding= "utf-8-sig")
    specs = specs[GROCERY_SPEC_COLUMNS]
    one_id = specs.groupby("name")["retailer_product_id"].transform("nunique") == 1
    log.info("Names listed under two or more ids (not linked): %s", specs.loc[~one_id, "name"].nunique())
    specs = specs[one_id]

    day = day.merge(specs, on= "name", how= "inner")
    log.info("Items found in the spec file: %s", len(day))

    day = day[day["quality_status"] == "ok"]
    log.info("Products (not fees or services): %s", len(day))

    save(day, retailer, date, GROCERY / "prices", GROCERY_OUTPUT_COLUMNS)


def cosmetics_price(price):
    # Watsons writes "1.234,90 ₺", HanCivata "2.200,00TL", SanatYapi "255,00 TL", the other stores "1234.9"
    text = str(price).replace("₺", "").replace("TL", "").strip()
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    return pd.to_numeric(text, errors= "coerce")


def cosmetics_match(retailer, file_prefix, folder= COSMETICS):
    # Same as grocery_match: the cosmetics and hardware store daily files have no id either, so a
    # price is linked through its name (scrapers/cosmetics_specs.py makes one id per name)
    specs_file = folder / "clean" / f"{retailer.lower()}_specs.csv"
    if not specs_file.exists():
        log.warning("%s: no %s yet (run scrapers/%s_specs.py first); skipped", retailer, specs_file.name, folder.name)
        return
    date, path = latest_raw_file(file_prefix, folder / "raw")
    log.info("%s %s %s", retailer, date, path.name)

    day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig", usecols=["product_name", "price"])
    # HTML codes decoded as in scrapers/cosmetics_specs.py (Watsons: 'Arm&amp;Hammer' -> 'Arm&Hammer')
    day["name"] = day["product_name"].map(lambda n: html.unescape(n) if isinstance(n, str) else n)
    day["name"] = day["name"].str.split().str.join(" ")
    day = day.drop(columns= "product_name")
    day["price"] = day["price"].map(cosmetics_price)
    log.info("Beginning item count: %s", len(day))

    day = day[day["price"] > 0]
    log.info("Valid priced items: %s", len(day))

    specs = pd.read_csv(specs_file, dtype= str, encoding= "utf-8-sig", keep_default_na= False)
    specs = specs[GROCERY_SPEC_COLUMNS]

    day = day.merge(specs, on= "name", how= "inner")
    log.info("Items found in the spec file: %s", len(day))

    day = day[day["quality_status"] == "ok"]
    log.info("Products (not fees or services): %s", len(day))

    # A name listed twice in one day with two prices (Eveshop): the lower one is kept
    day = day.sort_values("price").drop_duplicates("listing_id")
    log.info("One price per product: %s", len(day))

    save(day, retailer, date, folder / "prices", GROCERY_OUTPUT_COLUMNS)


def pet_name_id(name):
    # Same id as scrapers/pet.py name_id(): 10 hex digits of the md5 of the name, whitespace collapsed
    return hashlib.md5(" ".join(name.split()).encode("utf-8")).hexdigest()[:10]


def pet_match(retailer, file_prefix):
    # Pet daily files: Petlebi has product_id (from 2026-11-06); the other stores have only
    # the name, so their id is the hash of the name (the same one the spec scraper uses)
    specs_file = PET / "clean" / f"{retailer.lower()}_specs.csv"
    if not specs_file.exists():
        log.warning("%s: no %s yet (run its spec scraper first); skipped", retailer, specs_file.name)
        return
    date, path = latest_raw_file(file_prefix, PET / "raw")
    log.info("%s %s %s", retailer, date, path.name)

    day = pd.read_csv(path, dtype= str, encoding= "utf-8-sig")
    if "product_id" in day.columns:
        day["retailer_product_id"] = day["product_id"].str.strip()
    else:
        day["retailer_product_id"] = day["product_name"].map(pet_name_id)
    day = day[["retailer_product_id", "price"]]
    day["price"] = pd.to_numeric(day["price"], errors= "coerce")
    log.info("Beginning item count: %s", len(day))

    day = day[day["price"] > 0]
    log.info("Valid priced items: %s", len(day))

    # one row per product: a name (or id) listed twice on the same day keeps its first price
    day = day.drop_duplicates("retailer_product_id")

    specs = pd.read_csv(specs_file, dtype= str, encoding= "utf-8-sig")
    specs = specs[PET_SPEC_COLUMNS]

    day = merge_by_base_id(day, specs)
    log.info("Items found in the spec file: %s", len(day))

    day = day[day["quality_status"] == "ok"]
    log.info("Products: %s", len(day))

    save(day, retailer, date, PET / "prices", PET_OUTPUT_COLUMNS)


def main():
    setup_logging()
    log.info("Run started")
    beymen_match()
    pozitif_match()
    samsung_match()
    vatan_match()
    xiaomi_match()
    huawei_match()
    dr_match()
    pazarama_match()
    mediamarkt_tech_match()
    teknosa_tech_match()
    grocery_match("Marketzade", "marketzade")
    grocery_match("Hakmar", "hakmar")
    grocery_match("Sariyer", "sariyer")
    grocery_match("HappyCenter", "happycenter")
    grocery_match("A101", "a101")
    grocery_match("Migros", "migros")
    grocery_match("Macrocenter", "macrocenter")
    grocery_match("Mopas", "mopas")
    grocery_match("Sehzade", "sehzade")
    grocery_match("Basdas", "basdas")
    grocery_match("Gurmar", "gurmar_prices")
    grocery_match("Cagri", "cagri")
    grocery_match("Ideal", "ideal")
    cosmetics_match("Gratis", "gratis")
    cosmetics_match("Watsons", "watsons")
    cosmetics_match("Rossmann", "rossmann")
    cosmetics_match("Eveshop", "eveshop")
    cosmetics_match("Dermomarket", "dermomarket")
    cosmetics_match("Dermoeczanem", "dermoeczanem")
    cosmetics_match("Kozmela", "kozmela")
    cosmetics_match("BeymenBeauty", "beymen_beauty")
    cosmetics_match("GoldenRose", "goldenrose")
    cosmetics_match("Flormar", "flormar")
    cosmetics_match("LOccitane", "LOccitane")
    cosmetics_match("Pazarium", "pazarium")
    cosmetics_match("Avon", "avon")
    pet_match("Petlebi", "petlebi")
    pet_match("Petzzshop", "petzzshop")
    pet_match("Petchef", "petchef")
    pet_match("TemizMama", "temizmama")
    pet_match("Getir", "getir")
    for retailer, file_prefix in [("Bauhaus", "bauhaus"), ("Koctas", "koctas"), ("Nalburcuk", "nalburcuk"),
                                  ("Afeks", "afeks"), ("Yapimaks", "yapimaks"),
                                  ("Nalburtek", "Nalburtek_Products"), ("Nalburadam", "nalburadam"),
                                  ("SanatYapi", "sanatyapionline"), ("LoyaMakina", "loya_urunler"),
                                  ("TasciYapi", "tasciyapi_products"), ("Ereyon", "ereyon"),
                                  ("HanCivata", "han_civata"), ("Yapiyoz", "yapiyoz"),
                                  ("FiltasYapi", "filtasyapi"), ("Hausmart", "hausmart")]:
        cosmetics_match(retailer, file_prefix, CONSTRUCTION)
    for retailer, file_prefix in [("Bellona", "bellona"), ("Chakra", "chakra"), ("EnglishHome", "englishhome"),
                                  ("Ikea", "ikea"), ("Istikbal", "istikbal"), ("Karaca", "karaca"),
                                  ("LCWHome", "lcwhome"), ("MadameCoco", "madamecoco"), ("MediaMarkt", "mediamarkt"),
                                  ("OnlineKombi", "onlinekombi"), ("Tchibo", "tchibo"), ("Vestel", "vestel"),
                                  ("Vivense", "vivense"), ("Jysk", "jysk")]:
        cosmetics_match(retailer, file_prefix, HOMEGOODS)
    for retailer, file_prefix in [("DR", "dr"), ("ToyzzShop", "toyzzshop"), ("ZuhalMuzik", "zuhal_muzik"),
                                  ("Decathlon", "decathlon"), ("Kitapyurdu", "kitapyurdu"), ("Sportive", "sportive"),
                                  ("Avansas", "avansas"), ("Korayspor", "korayspor")]:
        cosmetics_match(retailer, file_prefix, HOBBY)
    for retailer, file_prefix in [("LensMarket", "lensmarket"), ("LensOptik", "lensoptik"), ("LensOptikal", "lensoptikal"),
                                  ("Lensci", "lensci"), ("SelcukEcza", "selcuk_ecza"), ("Medikalcim", "medikalcim"),
                                  ("Baymedikal", "baymedikal"), ("Poylin", "poylin"), ("GozumOptik", "gozumoptik")]:
        cosmetics_match(retailer, file_prefix, HEALTH)
    log.info("Run finished")


if __name__ == '__main__':
    main()

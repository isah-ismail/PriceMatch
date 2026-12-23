"""
Spec and price files for services and big-ticket items the site had no data for: education, restaurants,
hotels and dormitories, cars and motorcycles, outpatient health care and rent. From the inflation study's
daily files only (no requests), the same way finance_specs.py does insurance and bank fees.

Every source here has the study's standard columns: product_name, price, category_number,
sub_category_number. Hepsiemlak (rent) also has the ad's id, link, city, district, rooms and m².

These are services: a Burger King Whopper and a Bilkent dorm room are each sold by one place only, so the
matcher does not join them across sources. compare_key says what may stand side by side on the site
(the same kind of service, by its TÜİK code; for rent the same city, district and number of rooms).

- For each source the newest complete file is used (at least 80% of the rows of its biggest recent file).
- A source whose newest file is more than 30 days older than the newest file of the study is skipped (stale).
- A price that is missing or not above 0 is excluded; a monthly rent under 1,000 TL is excluded.
- A name the source gives twice with two different prices is excluded: which price is right is unknown.
- Left out on purpose: bicycles and tyres, used-car ads (Arabam, last file in October), Armut's averages
  (not an offer) and official tariff lists (KSHFT, Kav_Ttb, the dentists' chamber's minimum fees in
  ido_org), which are not a provider's prices.

Run:    python scrapers/services_specs.py          (set INFLATION_DATAS to the study's Datas folder)
Output: data/<category>/clean/<source>_specs.csv and data/<category>/prices/<source>_prices_<date>.csv
"""

import csv
import re
from collections import Counter, defaultdict
from datetime import date as Date

import brands
import clean
import common

DATAS = common.INFLATION_DATAS
DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
COMPLETE = 0.8          # a file with fewer rows than this share of the biggest recent one is a broken run
RECENT = 14             # how many of the newest files the "biggest" is taken from
STALE_DAYS = 30
MIN_RENT = 1000

# category folder in data/ -> [(source name, folder under Datas, product type)]
# A folder whose files are split into subfolders (one per city) is read as one source.
SOURCES = {
    "education": [(name, f"10_Education/{name}", "school_fee") for name in (
        "Kolejo", "MajorChains_Primary", "OkulComTr_Lise", "OkulComTr_Ortaokul", "OkulComTr_Preschool",
        "Open_Education", "Preschool_Education", "Prestigious_HighSchools", "Primary_Education",
        "Private_Primary_School", "Private_University", "Top_Foundation_Universities")],
    "restaurants": [(name, f"11_Restaurants/Restaurants/{name}", "restaurant_meal") for name in (
        "Anzelha", "Aşkana Mantı", "Burger King", "Domino's", "Komagene", "Köfteci Yusuf", "Little Caesars",
        "McDonald's", "Oses Çiğ Köfte", "Pizza Bulls", "Publin", "Simit Sarayı", "Starbucks", "Tavuk Dünyası",
        "Terra Pizza")]
        + [(name, f"11_Restaurants/Canteens/{name}", "canteen_meal") for name in (
            "AkdenizUniversitesi", "BingolUniversitesi")],
    "accommodation": [("Enuygun Otel", "11_Restaurants/Accommodations/Hotels/Enuygun", "hotel_night")]
        + [(name, f"11_Restaurants/Accommodations/Dormitories/{name}", "dormitory") for name in (
            "Ankara Üniversitesi", "Başkent Üniversitesi", "Bilkent Üniversitesi", "Özyeğin Üniversitesi",
            "İstanbul Beykent Üniversitesi", "İstanbul Teknik Üniversitesi")],
    "vehicles": [(name, f"07_Transport/VehiclePrices/{name}", "vehicle") for name in (
        "Renault", "Toyota", "Hyundai", "Honda", "Mondial", "Akakce")],
    "health_services": [(name, f"06_Health/{name}", "outpatient") for name in (
        "AduHastanesi", "AntalyaDisKlinik", "Fizyoterapistimiz", "IstanbulLaboratuvarlari", "KasTipMerkezi")],
    "rent": [("Hepsiemlak", "04_Housing/Hepsiemlak", "rent")],
}

# Sources whose rows do not say who sells the service ('Aile Hekimliği'): this goes in front of the name.
PROVIDER = {"AduHastanesi": "ADÜ Hastanesi", "AntalyaDisKlinik": "Antalya Diş Klinik",
            "Fizyoterapistimiz": "Fizyoterapistimiz", "IstanbulLaboratuvarlari": "İstanbul Laboratuvarları",
            "KasTipMerkezi": "Kaş Tıp Merkezi"}

SPEC_FIELDS = ["listing_id", "retailer", "retailer_product_id", "name", "product_type", "compare_key",
               "city", "district", "rooms", "area_m2", "tuik_code", "url", "price_date", "quality_status",
               "quality_reason", "source_name"]
PRICE_FIELDS = ["listing_id", "retailer", "retailer_product_id", "date", "price", "currency", "name",
                "product_type", "compare_key", "url"]

# A part of a name that is the source's web address: 'enuygun.com/otel/detay/x-123/'.
WEB_ADDRESS = re.compile(r"^(?:https?://)?[\w-]+(?:\.[\w-]+)*\.(?:com|tr|org|net)(?:/\S*)?$")
NOT_A_NAME_PART = re.compile(r"\.com branch\b|^taxes included$")


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f) if (r.get("product_name") or "").strip()]


def newest_complete(folder):
    """{series: (date, path)}: the newest complete file of each file series in a folder and its subfolders.
    A series is the file name without its date: Kolejo has kolejo_lise_ and kolejo_ortaokul_ files."""
    series = defaultdict(list)
    by_city = any(p.is_dir() for p in folder.iterdir())     # then loose files at the top are old one-offs
    for path in folder.rglob("*.csv"):
        found = DATE_RE.search(path.name)
        if not found or (by_city and path.parent == folder):
            continue
        series[(path.parent, path.name[:found.start()])].append((found[1], path))
    chosen = {}
    for key, days in series.items():
        days.sort()
        sizes = {path: len(read(path)) for _, path in days[-RECENT:]}
        biggest = max(sizes.values())
        complete = [(d, p) for d, p in days[-RECENT:] if sizes[p] >= COMPLETE * biggest and sizes[p]]
        if complete:
            chosen[key] = complete[-1]
    return chosen


def tidy(product_name):
    """'Burger King | Whopper® | Burgerler | yemeksepeti.com branch r1m8' -> ('Burger King – Whopper® – Burgerler', '')
    The source's web address, when the name has one, becomes the url."""
    parts = [" ".join(p.split()) for p in product_name.split("|")]
    url = next((p for p in parts if WEB_ADDRESS.match(p)), "")
    kept = [p for p in parts if p and p != url and not NOT_A_NAME_PART.search(p)]
    if url and not url.startswith("http"):
        url = "https://" + url
    return " – ".join(kept), url


def price_of(text):
    try:
        return float(str(text).replace(",", "."))
    except ValueError:
        return 0.0


def service(source, product_type, row, day):
    name, url = tidy(row["product_name"])
    if source in PROVIDER:
        name = f"{PROVIDER[source]} – {name}"
    tuik = row.get("sub_category_number") or ""
    return {"name": name, "url": url, "product_type": product_type, "compare_key": f"{product_type}|{tuik}",
            "tuik_code": tuik, "base_id": re.sub(r"[^a-z0-9]+", "-", brands.fold(name)).strip("-")}


def rent(source, product_type, row, day):
    city, district, rooms = row["Province"], row["District"], row["Rooms"]
    kind = row.get("PropertyType") or "Daire"
    area = f", {row['AreaM2']} m²" if row.get("AreaM2") else ""
    return {"name": f"Kiralık {kind} – {city}, {row['product_name'].split(' - ')[0]} – {rooms}{area}",
            "url": row.get("ListingURL", ""), "product_type": product_type, "city": city, "district": district,
            "rooms": rooms, "area_m2": row.get("AreaM2", ""), "tuik_code": row.get("sub_category_number", ""),
            "compare_key": f"rent|{brands.fold(city)}|{brands.fold(district)}|{rooms}",
            "base_id": row["ilanId"], "currency": row.get("Currency") or "TRY"}


def write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, restval="", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    newest_overall = max(DATE_RE.search(p.name)[1] for p in (DATAS / "11_Restaurants").rglob("*.csv")
                         if DATE_RE.search(p.name))
    for category, sources in SOURCES.items():
        for source, folder, product_type in sources:
            files = newest_complete(DATAS / folder)
            dates = sorted(d for d, _ in files.values())
            if not files or (Date.fromisoformat(newest_overall) - Date.fromisoformat(dates[-1])).days > STALE_DAYS:
                print(f"{category}/{source}: skipped, newest file {dates[-1] if dates else 'none'} is stale")
                continue
            parse = rent if product_type == "rent" else service
            specs, prices, merged = {}, defaultdict(list), 0
            for day, path in sorted(files.values()):
                if (Date.fromisoformat(dates[-1]) - Date.fromisoformat(day)).days > STALE_DAYS:
                    continue                        # one city or series that stopped long ago
                for row in read(path):
                    item = parse(source, product_type, row, day)
                    price = price_of(row["price"])
                    if item["base_id"] in specs:
                        first = specs[item["base_id"]]
                        if first["price"] != price:   # which of the two prices is right is unknown
                            first.update(quality_status="exclude",
                                         quality_reason=f"the source gives two prices ({first['price']:g} / {price:g})")
                        merged += 1
                        continue
                    reason = ("no price" if price <= 0 else
                              f"monthly rent under {MIN_RENT} TL" if product_type == "rent" and price < MIN_RENT else
                              f"currency {item['currency']}" if item.get("currency", "TRY") != "TRY" else "")
                    pid = clean.prefixed_product_id(item["base_id"], row.get("category_number", ""),
                                                    item["tuik_code"])
                    item.update(listing_id=clean.listing_id(source, pid), retailer=source, retailer_product_id=pid,
                                price_date=day, price=price, quality_status="exclude" if reason else "ok",
                                quality_reason=reason, source_name=row["product_name"])
                    specs[item["base_id"]] = item
            for item in specs.values():
                if item["quality_status"] == "ok":
                    prices[item["price_date"]].append({**item, "date": item["price_date"], "currency": "TRY"})
            stem = re.sub(r"[^a-z0-9]+", "", brands.fold(source))
            out = common.DATA_DIR / category
            write(out / "clean" / f"{stem}_specs.csv", SPEC_FIELDS, sorted(specs.values(), key=lambda s: s["name"]))
            for old in (out / "prices").glob(f"{stem}_prices_*.csv"):
                old.unlink()
            for day, rows in prices.items():
                write(out / "prices" / f"{stem}_prices_{day}.csv", PRICE_FIELDS, sorted(rows, key=lambda r: r["name"]))
            status = Counter(s["quality_status"] for s in specs.values())
            print(f"{category}/{source}: {dates[0]}..{dates[-1]}: {status['ok']} ok, {status['exclude']} excluded, "
                  f"{merged} repeats merged")


if __name__ == "__main__":
    main()

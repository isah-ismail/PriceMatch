"""
Spec and price files for bank cards (yearly fees) and insurance (yearly premiums), from the inflation
study's daily files only (no requests).

Sources, under <INFLATION_DATAS>/12_Insurance/:
    AnnualCreditCardFees/  Akbank, DenizBank, GarantiBBVA
    EarthquakeInsurance/   DASK (the state tariff)
    HealthInsurance/       Akbank, TamamlayiciSaglik (İş Bankası - Anadolu Sigorta, Yapı Kredi - Allianz), TurkiyeFinans
    HomeInsurance/         Akbank, TurkiyeFinans
    MotorVehicleInsurance/ EnuygunSigorta (the highest premium allowed for compulsory traffic insurance)

A card or a policy is sold by one provider only, so two banks never have "the same product": the matcher
does not join them. compare_key says what may stand side by side: the same cover for the same person,
car or building, or the same kind of card fee ("card_fee|primary|first_year").

- The newest file that is complete is used: Garanti's file of 2026-12-12 has 2 cards, the one before 133.
- A fee of 0 TL is a real offer (a free card) and is kept.
- Excluded: cards closed to new applications, football club membership fees (not card fees) and
  Garanti rows where the page itself gives two different amounts.

Run: python scrapers/finance_specs.py
Output: data/finance/clean/<provider>_specs.csv, data/finance/prices/<provider>_prices_<date>.csv;
        the daily file used is copied to data/finance/raw/.
"""

import csv
import re
import shutil
from collections import Counter, defaultdict

import brands
import clean
import common

FOLDER = common.INFLATION_DATAS / "12_Insurance"
OUT = common.DATA_DIR / "finance"
DATE_RE = re.compile(r"_(\d{4}-\d{2}-\d{2})\.csv$")
COMPLETE = 0.8      # a file with fewer rows than this share of the biggest one is a broken run

SPEC_FIELDS = ["listing_id", "retailer", "retailer_product_id", "name", "product_type", "provider", "insurer",
               "card_name", "card_role", "fee_period", "card_network", "cover", "age", "city", "tariff_step",
               "building_type", "risk_group", "area_m2", "coverage_limit_tl", "compare_key", "tuik_code", "url",
               "source_update_date", "quality_status", "quality_reason", "first_seen", "last_seen", "source_name"]
PRICE_FIELDS = ["listing_id", "retailer", "retailer_product_id", "date", "price", "currency", "name", "product_type",
                "provider", "compare_key", "url"]

# The study writes these without Turkish letters.
TURKISH = {
    "Saglik": "Sağlık", "Sigortasi": "Sigortası", "Yas": "Yaş", "Yillik": "Yıllık", "Esya": "Eşya", "Esyam": "Eşyam",
    "Guvende": "Güvende", "Gelismis": "Gelişmiş", "Diger": "Diğer", "Yapi": "Yapı", "Istanbul": "İstanbul",
    "Izmir": "İzmir", "Is": "İş", "Bankasi": "Bankası", "4-4luk": "4-4'lük",
}
ROLES = {"primary": "Asıl Kart", "supplementary": "Ek Kart"}
PERIODS = {"first_year": "İlk Yıl", "subsequent_years": "İlk Yıldan Sonra", "yearly": "Yıllık"}
DENIZBANK_FEES = {
    "İlk Yıl Asıl Kart Ücreti": ("primary", "first_year"),
    "İlk Yıl Ek Kart Ücreti": ("supplementary", "first_year"),
    "Asıl Kart Üyelik Ücreti (ilk yıldan sonra)": ("primary", "subsequent_years"),
    "Ek Kart Üyelik Ücreti (ilk yıldan sonra)": ("supplementary", "subsequent_years"),
}
NETWORKS = ("American Express", "Mastercard/Visa", "Mastercard", "Visa")


def turkish(text):
    return " ".join(TURKISH.get(w, w) for w in (text or "").split())


def money(text):
    return f"{int(float(text)):,}".replace(",", ".") if text else ""


def card(provider, name, role, period, network="", reason=""):
    parts = [ROLES[role]] + ([PERIODS[period]] if period != "yearly" else []) + ([network] if network else [])
    return {"name": f"{provider} {name} – {', '.join(parts)}", "product_type": "card_fee", "provider": provider,
            "card_name": name, "card_role": role, "fee_period": period, "card_network": network,
            "compare_key": f"card_fee|{role}|{period}", "quality_reason": reason}


def akbank_card(row):
    name = " ".join(row["card_name"].split())
    role = "supplementary" if re.search(r"\bEk Kart\b", name) else "primary"
    return card("Akbank", " ".join(re.sub(r"\b(?:Ek )?Kart Ücreti\b", "", name).split()), role, "yearly")


def denizbank_card(row):
    _, name, fee = [" ".join(p.split()) for p in row["product_name"].split(" - ")][:3]
    role, period = DENIZBANK_FEES[fee]
    return card("DenizBank", name, role, period)


def garanti_card(row):
    _, name, *rest = [" ".join(p.split()) for p in row["product_name"].split(" - ")]
    role = "primary"
    if name.endswith("-Ek Kart") or "Ek Kart" in rest:
        name, role = name.removesuffix("-Ek Kart"), "supplementary"
    reasons = []
    if "Annual club membership fee" in rest:
        reasons.append("not_a_card_fee: football club membership")
    if "Not open for applications" in rest:
        reasons.append("closed to new applications")
    published = next((p for p in rest if p.startswith("Published amount")), "")
    if published:
        reasons.append(f"two different amounts on the bank's page ({published}, price {row['price']})")
    if "Annual club membership fee" in rest:
        name += f" Kulüp Üyeliği {row['price']} TL"
    return card("Garanti BBVA", name, role, "yearly", next((n for n in NETWORKS if n in rest), ""), "; ".join(reasons))


def dask(row):
    building, group, area = turkish(row["building_type"]), row["risk_group"], row["area_m2"]
    return {"name": f"DASK Zorunlu Deprem Sigortası – {group}. Risk Grubu, {building}, {area} m²",
            "product_type": "earthquake_insurance", "provider": "DASK", "insurer": "DASK", "building_type": building,
            "risk_group": group, "area_m2": area, "compare_key": f"earthquake|{group}|{brands.fold(building)}|{area}"}


def traffic(row):
    city, step = turkish(row["city"]), row["tariff_step"].replace("Basamak", "").strip(" .")
    return {"name": f"Zorunlu Trafik Sigortası – {city}, {row['vehicle_type']}, {step}. Basamak (azami prim)",
            "product_type": "traffic_insurance", "provider": "Enuygun Sigorta", "city": city, "tariff_step": step,
            "compare_key": f"traffic|{brands.fold(city)}|{brands.fold(row['vehicle_type'])}|{step}"}


def health_akbank(row):
    package, limit = turkish(row["package_name"]), money(row["coverage_limit_tl"])
    return {"name": f"Akbank {package} – {row['age_band']} Yaş" + (f", {limit} TL Teminat" if limit else ""),
            "product_type": "health_insurance", "provider": "Akbank", "cover": package, "age": row["age_band"],
            "coverage_limit_tl": row["coverage_limit_tl"], "compare_key": f"health_package|{brands.fold(package)}"}


def health_tss(row):
    insurer = turkish(row["insurer"]).replace("İş Bankası ", "İş Bankası – ").replace("Yapı Kredi ", "Yapı Kredi – ")
    cover = row["coverage_type"]
    return {"name": f"{insurer} Tamamlayıcı Sağlık Sigortası – {row['age']} Yaş, {cover}",
            "product_type": "health_insurance", "provider": insurer.split(" – ")[0], "insurer": insurer.split(" – ")[-1],
            "cover": cover, "age": row["age"], "compare_key": f"health_tss|{row['age']}|{brands.fold(cover)}"}


def health_turkiyefinans(row):
    visits = re.search(r"(\d+) Adet", row["package_name"])[1]
    return {"name": f"Türkiye Finans Tamamlayıcı Sağlık Sigortası – {row['age_band']} Yaş, Yatarak ve Ayakta ({visits} Adet)",
            "product_type": "health_insurance", "provider": "Türkiye Finans", "age": row["age_band"],
            "cover": f"Yatarak ve Ayakta ({visits} Adet)", "compare_key": f"health_tss|{row['age_band']}|yatarak ve ayakta|{visits}"}


def home(provider):
    def parse(row):
        package = turkish(row["package_name"])
        limit = row.get("coverage_limit_tl") or row.get("fire_coverage_limit_tl") or ""
        title = package if "Sigorta" in package else f"Eşyam Güvende Konut Eşya Sigortası {package}"
        return {"name": f"{provider} {title} – {money(limit)} TL Teminat", "product_type": "home_insurance",
                "provider": provider, "cover": title, "coverage_limit_tl": limit, "compare_key": "home_contents"}
    return parse


SOURCES = {
    "Akbank": [("AnnualCreditCardFees/Akbank", akbank_card), ("HealthInsurance/Akbank", health_akbank),
               ("HomeInsurance/Akbank", home("Akbank"))],
    "DenizBank": [("AnnualCreditCardFees/DenizBank", denizbank_card)],
    "GarantiBBVA": [("AnnualCreditCardFees/GarantiBBVA", garanti_card)],
    "DASK": [("EarthquakeInsurance/DASK", dask)],
    "EnuygunSigorta": [("MotorVehicleInsurance/EnuygunSigorta", traffic)],
    "TamamlayiciSaglik": [("HealthInsurance/TamamlayiciSaglik", health_tss)],
    "TurkiyeFinans": [("HealthInsurance/TurkiyeFinans", health_turkiyefinans),
                      ("HomeInsurance/TurkiyeFinans", home("Türkiye Finans"))],
}


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f) if (r.get("product_name") or "").strip()]


def write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, restval="", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    for retailer, folders in SOURCES.items():
        specs, prices, merged, dates = {}, defaultdict(list), 0, []
        for folder, parse in folders:
            days = sorted((DATE_RE.search(p.name)[1], p) for p in (FOLDER / folder).glob("*.csv") if DATE_RE.search(p.name))
            rows = {date: read(path) for date, path in days}
            biggest = max(map(len, rows.values()))
            date, path = [(d, p) for d, p in days if len(rows[d]) >= COMPLETE * biggest][-1]
            seen = defaultdict(list)
            for day in rows:
                for row in rows[day]:
                    seen[row["product_name"]].append(day)
            for row in rows[date]:
                item = parse(row)
                base = re.sub(r"[^a-z0-9]+", "-", brands.fold(item["name"])).strip("-")
                if base in specs:
                    merged += 1
                    continue
                pid = clean.prefixed_product_id(base, "12", row["sub_category_number"], default_cat="12")
                item.update(listing_id=clean.listing_id(retailer, pid), retailer=retailer, retailer_product_id=pid,
                            tuik_code=row["sub_category_number"], url=row.get("source_url", ""),
                            source_update_date=row.get("source_update_date") or row.get("bank_update_date") or "",
                            quality_status="exclude" if item.get("quality_reason") else "ok",
                            first_seen=seen[row["product_name"]][0], last_seen=seen[row["product_name"]][-1],
                            source_name=row["product_name"])
                specs[base] = item
                if item["quality_status"] == "ok":
                    prices[date].append({**item, "date": date, "price": float(row["price"]), "currency": "TRY"})
            (OUT / "raw").mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, OUT / "raw" / path.name)
            dates.append(date)
        write(OUT / "clean" / f"{retailer.lower()}_specs.csv", SPEC_FIELDS, sorted(specs.values(), key=lambda s: s["name"]))
        for old in (OUT / "prices").glob(f"{retailer.lower()}_prices_*.csv"):
            old.unlink()
        for date, rows in prices.items():
            write(OUT / "prices" / f"{retailer.lower()}_prices_{date}.csv", PRICE_FIELDS, sorted(rows, key=lambda r: r["name"]))
        status = Counter(s["quality_status"] for s in specs.values())
        print(f"{retailer}: {', '.join(dates)}: {status['ok']} products, {status['exclude']} excluded, {merged} repeats merged")


if __name__ == "__main__":
    main()

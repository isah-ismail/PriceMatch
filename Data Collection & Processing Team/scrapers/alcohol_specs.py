"""
Spec and price files for alcohol and tobacco, from the inflation study's daily files only (no requests).

Sources: 15 price lists in <INFLATION_DATAS>/02_Alcohol_Tobacco/ (newspapers, price trackers, shop lists).
Butikicki is not read: it sells aromas and mixing kits.

Every source writes the same bottle its own way ("70'lik Yeni Rakı Ala", "Yeni Rakı Ala | 70 cl | Şişe"),
so names are rewritten one way ("Yeni Rakı Ala 70 cl"). One line that prices several products
("Marlboro Touch Blue / Gray / White") becomes several products. source_name keeps the original name,
the key to the study's price history.

Excluded: mixers and accessories, tobacco sold by the kilo, outdated lists and doubtful prices.

Run: python scrapers/alcohol_specs.py
Output: data/alcohol/clean/<source>_specs.csv, data/alcohol/prices/<source>_prices_<date>.csv
"""

import csv
import re
import shutil
from collections import Counter
from statistics import median

import brands
import clean
import clean_grocery
import common
import grocery

FOLDER = common.INFLATION_DATAS / "02_Alcohol_Tobacco"
OUT = common.DATA_DIR / "alcohol"
SOURCES = ["AlkolFiyatlari", "AntalyaHurses", "AydinHavadisleri", "BirGun", "EnUcuzFiyatlari", "HaberGazetesi",
           "IyiSarap", "KarekodMetro", "KarekodMigros", "KarekodSigara", "MilliGazete", "PiyasaDetay",
           "RizeTakip", "TekelList", "WOWTURKEY"]
SPEC_FIELDS = grocery.GROCERY_FIELDS + ["source_name"]
PRICE_FIELDS = ["listing_id", "retailer", "retailer_product_id", "date", "price", "currency", "name", "brand",
                "barcode", "size", "amount", "base_unit", "url", "image_url"]
# Prices unchanged since October and below every other source's.
OUTDATED = {"EnUcuzFiyatlari", "WOWTURKEY"}
DOUBTFUL = 0.30     # distance from the other sources' median price
DATE_RE = re.compile(r"_(\d{4}-\d{2}-\d{2})\.csv$")

RAKI, VODKA, WHISKY, WINE, BEER, TOBACCO = "Rakı", "Votka", "Viski", "Şarap", "Bira", "Sigara"
TUIK_KIND = {"0211001": RAKI, "0211002": VODKA, "0211006": WHISKY, "0212101": WINE, "0213001": BEER,
             "0230101": TOBACCO}
# Words that say the kind of drink (folded). The first found wins.
KIND_WORDS = [
    (RAKI, {"raki", "rakisi"}), ("Likör", {"likor", "likoru", "liqueur"}), ("Cin", {"gin", "cin"}),
    ("Tekila", {"tekila", "tequila", "mezcal"}), ("Rom", {"rom", "rum"}), (VODKA, {"votka", "vodka"}),
    (WHISKY, {"viski", "viskisi", "whisky", "whiskey", "bourbon", "scotch"}),
    ("Vermut", {"vermut", "vermouth"}), ("Konyak", {"konyak", "cognac", "brandy"}),
    (WINE, {"sarap", "sarabi"}), (BEER, {"bira", "birasi"}),
]
# Brands of drinks the TÜİK codes leave out (sub-category 0), read from the sources that do name the kind.
KIND_BRANDS = {
    "Cin": ["beefeater", "bombay", "bulldog", "gordon", "hendrick", "monkey 47", "tanqueray", "malfy", "roku",
            "greenall", "larios", "stirling", "6th sense", "cork dry", "knut hansen", "ophir", "oxley", "sipsmith",
            "mosaik", "no.3 london", "fords"],
    "Tekila": ["olmeca", "patron", "don julio", "jose cuervo", "sierra", "casamigos", "el jimador", "codigo",
               "sauza", "herradura", "astral", "herencia", "butterfly cannon", "1800", "reserva de", "sombrero",
               "sip & sip", "mitre", "ojo de tigre"],
    "Rom": ["bacardi", "captain morgan", "havana club", "zacapa", "old captain", "diplomatico", "angostura",
            "ron ", "brugal", "bumbu", "capitan huk", "shipmaster", "takamaka", "santa teresa"],
    "Likör": ["baileys", "jagermeister", "malibu", "cointreau", "hare ", "kahlua", "amarula", "disaronno",
              "sambuca", "keglevich", "limoncello", "archers", "safari", "grand marnier", "sheridan", "campari",
              "aperol", "licor", "de kuyper", "chambord", "bottega limon", "bottega melon", "bottega pist",
              "bottega tira", "bottega esp", "bottega nero", "varnelli", "limonissimo", "caiman", "skinos"],
    "Konyak": ["martell", "hennessy", "remy martin"],
    "Vermut": ["martini", "garrone", "cinzano"],
}
DROP = {RAKI: set(), BEER: {"bira", "birasi", "fici"}, WINE: {"sarap", "sarabi"}, TOBACCO: {"sigara"}}

# (pattern, replacement), applied in this order
SPELLING = [
    (r"[’‘`´]", "'"), (r"[“”]", '"'), (r"\bCabarnet\b", "Cabernet"), (r"\bRasberry\b", "Raspberry"),
    (r"(\d+) ?YO\b", r"\1"), (r"\bnon_returnable\b|\breturnable(?:_\w+)?\b|\bLager\+", ""), (r"\bSerisi\b", "Seri"),
    (r"\bBawmore\b", "Bowmore"), (r"\bSaphire\b", "Sapphire"), (r"\bCilli\b", "Chilli"), (r"\bApeache\b", "Apeach"),
    (r"\bSevillia\b", "Sevilla"), (r"\bStrenght\b", "Strength"), (r"\bDestilers\b", "Distillers"),
    (r"\bWoordford\b", "Woodford"), (r"\bEl Ato\b", "El Alto"), (r"\bX\.O\b\.?", "XO"), (r"\bMalfy Rose\b", "Malfy Rosa"),
    (r"\bYO\b|\b(?:yaşında|yıllık|years? old|years?)\b", ""), (r"\bExtra\b(?=.*\bbira\b)", "Xtra"),
    (r"\bEfes Extra\b", "Efes Xtra"), (r"\bDeluxe\b|\bDe Lux\b|\bDelüks\b|\bDe Luxe\b", "De Luxe"),
    (r"\bDepozitolu\b|\bdepozitosuz\b|\bbelirtilmemiş\b|\bunspecified\b|\bHediyelik\b", ""),
    (r"\bİskoç Viskisi\b|\bBlended Scotch(?: Whisky)?\b|\bScotch Whisky\b|\bIrish Whiskey\b"
     r"|\bTennessee Whiskey\b|\bBourbon Whiskey\b", "Viski"),
    (r"\bOld No\.? ?7\b|\bNo\.? ?7\b", ""),
    (r"\b(?:London )?Dry Gin\b|\bLondon Dry\b|\b(?:Premium )?Dry Cin\b", "Cin"),
    (r"\bGin\b", "Cin"), (r"\bTequila\b", "Tekila"), (r"\bVodka\b", "Votka"), (r"\bWhiske?y\b", "Viski"),
    (r"\bRakısı\b", "Rakı"), (r"\bLikörü\b", "Likör"), (r"\bRum\b", "Rom"), (r"\bFüme\b", "Fume"),
    (r"\bRosé\b|\bRose\b(?= Şarap)|\bRoze\b", "Roze"), (r"\bSyrah\b", "Shiraz"),
]
# The plain product of a brand, which some sources give a longer name.
FLAGSHIP = [
    (r"\bJack Daniel's Tennessee\b", "Jack Daniel's"), (r"^Gentleman Jack\b", "Jack Daniel's Gentleman Jack"),
    (r"\bJameson Original\b", "Jameson"), (r"\bJägermeister Herb\b", "Jägermeister"),
    (r"\b(Bazooka|Gilbey's) Klasik\b", r"\1"), (r"\bBombay Sapphire Premium\b", "Bombay Sapphire"),
    (r"\bRoku Japanese Craft\b", "Roku"), (r"^Chivas (?!Regal)", "Chivas Regal "), (r"\bSingleton of Dufftown\b", "Singleton"),
    (r"\bJohnnie Walker & Sons\b", "Johnnie Walker"), (r"^Efe (?:Rakı )?(?=Sarı Zeybek)", ""), (r"^Stella$", "Stella Artois"),
    (r"\bTuborg Kırmızı (Shot )?Special\b", r"Tuborg \1Special"), (r"^Efes Özel Seri ?/ ?", "Efes "),
    (r"^Efes(?: Bira)?$", "Efes Pilsen"), (r"^(Roku|Royal Brackla \d+) Single Malt\b", r"\1"), (r"^Corona (?:33|Extra)$", "Corona"),
    (r"^(Yeni Rakı .+) Rakı$", r"\1"), (r"\bNo: ?10\b", "No.10"), (r"^Tekirdağ Rakı Klasik\b", "Tekirdağ Rakı"),
    (r"^Tekirdağ Rakı Rezerv\b", "Tekirdağ Rakı Altın Seri Rezerv"), (r"^Klasik Göbek\b", "Saki Rakı Klasik Göbek"),
    (r"\bLillet Blanc Aperitif\b", "Lillet Blanc"),
    (r"\bBell's Original\b", "Bell's"), (r"\bJ ?& ?B Rare\b", "J&B"), (r"\bBallantine's Finest\b", "Ballantine's"),
    (r"\bGrey Goose Original\b", "Grey Goose"), (r"\bAbsolut (?:Blue|Original)\b", "Absolut"),
    (r"\bBaileys (?:Original|Irish Cream)(?: ?/? ?Krema Likör)?\b", "Baileys"),
    (r"\b(?:The )?Famous Grouse\b", "The Famous Grouse"), (r"\bGrant's Triple Wood\b", "Grant's"),
    (r"\bJohnnie Walker (Red|Black|Double Black|Gold|Blue|Green)\b(?! Label)", r"Johnnie Walker \1 Label"),
    (r"\bİstanblue Klasik\b", "İstanblue"), (r"\bMalibu (?:Rom ?/ ?)?Coconut\b", "Malibu"),
    (r"\bJägermeister Original\b", "Jägermeister"), (r"\b(?:The )?Glenlivet\b", "The Glenlivet"),
    (r"\bOlmeca Blanco\b", "Olmeca Silver"),
]
NOT_A_DRINK = re.compile(r"\b(hazir karisim|aroma\w*|gliserin|tepsi|aritma|hazir kokteyl|yagi)\b")
LOOSE_TOBACCO = re.compile(r"\((?:1000|500) ?gr\)", re.I)

# ---- cigarettes ---------------------------------------------------------------------------------
CIGARETTE_BRANDS = ["Captain Black", "Monte Carlo", "Pall Mall", "Tekel 2000", "Tekel 2001", "Toros 2005",
                    "Marlboro", "Parliament", "Muratti", "Lark", "Chesterfield", "L&M", "Kent", "Rothmans", "Viceroy",
                    "Maltepe", "Samsun", "Winston", "Camel", "LD", "Davidoff", "Bianca", "Polo", "West", "Medley",
                    "MMC", "Hazar", "HD", "Esse", "Raison", "President", "Winner", "Wentor", "Violet", "Vigor", "Sitey",
                    "Point", "JXB", "Instark", "Borton", "Calbor", "Tekel"]
CIGARETTE_SPELLING = [
    (r"\bİnstark\b", "Instark"), (r"\bConpact\b", "Compact"), (r"\bXsense\b", "Xsence"), (r"\bD[- ]Range\b", "D Range"),
    (r"\bMuratti Blue\b", "Muratti Blu"), (r"\b(Size|Compact)[- ]G\b", r"\1 G"), (r"\bQ\.? ?Size\b", "Q Size"),
    (r"\bGrey\b", "Gray"), (r"\((?:T&T|Uzun|Klasik)\)", ""), (r"\bYellow 100(?: ?g(?:r|ram)?)?\b", "Yellow 100 g"), (r"\bIce Mentollü\b", "Ice"),
    (r"\b(?:tüm (?:ürünler|çeşitler|varyasyonlar)|serisi|serileri|standart|klasik)\b", ""),
    (r"\((?:gram\)? ?)?[^()]*(?:tütün)[^()]*\)|\(gram\)|sarmalık kıyılmış tütün", "Tütün"), (r"\bWinner Dore\b", "Winner Slims Dore"),
]


def squeeze(text):
    return " ".join(text.split()).strip(" -–|,:•")


def apply(rules, text):
    for pattern, replacement in rules:
        text = re.sub(pattern, replacement, text, flags=re.I)
    return squeeze(text)


def cigarette_brand(name):
    folded = brands.fold(name)
    return next((b for b in CIGARETTE_BRANDS if (folded + " ").startswith(brands.fold(b) + " ")), "")


def tidy_cigarette(name):
    """'WINSTON Slims' -> 'Winston Slims'; 'Rothmans (Tüm Ürünler)' -> 'Rothmans'"""
    name = re.sub(r"\bTütün Tütün\b", "Tütün", apply(CIGARETTE_SPELLING, name))
    name = squeeze(re.sub(r"\(\s*\)", " ", name))
    brand = cigarette_brand(name)
    if not brand:
        return name
    rest = " ".join(w if w in ("TF", "G", "SL") or not w.isupper() else w.title() for w in name[len(brand):].split())
    if not rest and brand != "Tütün":
        return brand
    if rest.startswith("Roll 50") or rest.endswith("100 g"):
        rest += "" if "Tütün" in rest else " Tütün"
    return squeeze(f"{brand} {rest}")


def split_cigarettes(name, known):
    """'Marlboro Touch Blue / Gray / White' -> three names. Which words the later parts share with the
    first ('Touch') is decided by the names other sources list on their own (known)."""
    name = squeeze(name.replace("•", " "))
    inside = re.search(r"^(.*?)\(([^()]*[,][^()]*)\)(.*)$", name)
    if inside and "/" not in inside[1] and "/" not in inside[3]:            # KENT Slims (Black, Grey)
        return [tidy_cigarette(f"{inside[1]} {part}") for part in inside[2].split(",")]
    if inside:                                                             # KENT Blue, White / Slims (Black, Grey)
        brand = cigarette_brand(name)
        found = []
        for part in name.split("/"):
            part = part if cigarette_brand(part.strip()) else f"{brand} {part}"
            head = re.match(r"^(.*?)\(([^()]*)\)$", squeeze(part))
            found += ([tidy_cigarette(f"{head[1]} {p}") for p in head[2].split(",")] if head
                      else split_cigarettes(re.sub(r",", " /", part), known))
        return found
    parts = [p for p in re.split(r"\s*/\s*|\s+&\s+", name) if p.strip()]
    if len(parts) == 1:
        return [tidy_cigarette(name)]
    first = tidy_cigarette(parts[0])
    found = [first]
    for part in parts[1:]:
        own = tidy_cigarette(part)
        if cigarette_brand(own):
            found.append(own)
            continue
        words = first.split()
        tries = [tidy_cigarette(" ".join(words[:n] + [part])) for n in range(len(words), 0, -1)]
        brand = cigarette_brand(first)
        found.append(next((t for t in tries if brands.fold(t) in known), tidy_cigarette(f"{brand} {part}")))
    return found


# ---- drinks -------------------------------------------------------------------------------------
NUM = r"(\d+(?:[.,]\d+)?)"
SIZE_FORMS = [                                                             # (pattern, factor to cl)
    (re.compile(rf"^{NUM} ?'? ?l[iıuü]k", re.I), 1),                      # 70'lik Yeni Rakı
    (re.compile(rf"\b{NUM} ?cl\b\.?", re.I), 1),
    (re.compile(rf"\b{NUM} ?(?:lt|litre|l)\b", re.I), 100),
    (re.compile(rf"\b{NUM} ?ml\b", re.I), 0.1),
]
WINE_COLOURS = {"kirmizi": "Kırmızı", "beyaz": "Beyaz", "roze": "Roze", "rose": "Roze", "blush": "Blush"}


def take_size(name):
    """('70'lik Yeni Rakı Ala') -> ('Yeni Rakı Ala', 70.0); size 0 when the name gives none."""
    name = re.sub(r"l[ÜUİIüuıi][Kk]", lambda m: m[0].lower().replace("i̇", "i"), name) if re.match(r"\d", name) else name
    size = 0
    for pattern, factor in SIZE_FORMS:
        found = pattern.search(name)
        if found and not size:
            size = round(float(found[1].replace(",", ".")) * factor, 2)
        name = pattern.sub(" ", name)
    return name, size


def drink_kind(folded, tuik):
    if folded.startswith("keglevich"):                  # a vodka liqueur: some lists say vodka, some liqueur
        return "Likör"
    words = set(folded.replace("'", " ").split())
    for kind, marks in KIND_WORDS:
        if words & marks:
            return kind
    if tuik in TUIK_KIND:
        return TUIK_KIND[tuik]
    return next((kind for kind, starts in KIND_BRANDS.items() if any(folded.startswith(b) for b in starts)), "")


def tidy_drink(raw, tuik):
    name = re.sub(r"[’‘`´]", "'", raw).replace("hacim:", " ")
    name, size = take_size(name)
    name = re.sub(r"[|()]", " ", name)
    box = next((b for b, p in (("Fıçı", r"\bf[ıi]ç[ıi]\b"), ("Kutu", r"\bkutu\b"), ("Şişe", r"\bşişe\b"))
                if re.search(p, name, re.I)), "")
    name = re.sub(r"\b(?:kutu|şişe)\b", " ", name, flags=re.I)
    name = apply(SPELLING, name)
    kind = drink_kind(brands.fold(name), tuik)
    name = apply(FLAGSHIP, name)
    if name.isupper() and len(name) > 4:
        name = " ".join(clean_grocery.title(w) for w in name.split())
    name = " ".join(w if not (len(w) > 4 and w.isupper() and w.isalpha()) else clean_grocery.title(w) for w in name.split())
    words = [w for w in name.split() if brands.fold(w).strip(".,") not in DROP.get(kind, set())]
    name = squeeze(" ".join(words))

    colours = [""]
    if kind == WINE:
        listed = re.search(r"\b(?:kırmızı|beyaz|roze|blush)(?:\s*[-/]\s*(?:kırmızı|beyaz|roze|blush))+\b", name, re.I)
        if listed and not re.search(r"roze\s*/\s*blush", listed[0], re.I):  # the same wine: 'Roze / Blush'
            colours = [WINE_COLOURS[brands.fold(c)] for c in re.split(r"\s*[-/]\s*", listed[0])]
            name = squeeze(name.replace(listed[0], " "))
    if kind and kind not in (WINE, BEER) and not any(
            brands.fold(w) in marks for k, marks in KIND_WORDS if k == kind for w in name.split()):
        name += f" {kind}"
    box = (box or ("Şişe" if name == "Corona" else "")) if kind == BEER else ""
    size_text = (f"{clean_grocery.show(size / 100)} L" if box == "Fıçı" else f"{clean_grocery.show(size)} cl") if size else ""
    names = [re.sub(r"Gold ?/ ?White", c, name) for c in ("Gold", "White")] if re.search("Gold ?/ ?White", name) else [name]
    return [(squeeze(" ".join(w for w in (n, c, box, size_text) if w)), kind) for n in names for c in colours]


# ---- files --------------------------------------------------------------------------------------

def daily_files(source):
    """[(date, path)], oldest first; a day that has two files (the old '_sigara_' name) is used once."""
    files = {}
    for path in sorted((FOLDER / source).glob("*.csv")):
        if found := DATE_RE.search(path.name):
            files[found[1]] = path
    return sorted(files.items())


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return [r for r in csv.DictReader(f) if (r.get("product_name") or "").strip()]


def products(raw, tuik, known):
    """[(clean name, kind, reason it is excluded)] of a daily file's line."""
    name = clean.text(raw).lstrip("- ")
    if LOOSE_TOBACCO.search(name):
        return [(name, "Tütün", "not_a_product: loose tobacco by the kilo")]
    if tuik == "0230101" or (cigarette_brand(tidy_cigarette(name)) and not re.search(r"\d ?cl\b", name, re.I)):
        return [(n, "Tütün" if n.endswith("Tütün") else TOBACCO, "") for n in dict.fromkeys(split_cigarettes(name, known))]
    if NOT_A_DRINK.search(brands.fold(name)):
        return [(name, "", "not_a_product: aroma or mixing kit")]
    return [(n, kind, "") for n, kind in tidy_drink(name, tuik)]


def write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, restval="", lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def mark_doubtful(everything):
    """Exclude a price that is far from what three or more other sources agree on for the same name,
    unless another source has it too."""
    by_name = {}
    for source, (specs, prices, *_) in everything.items():
        for base, spec in specs.items():
            if spec["quality_status"] == "ok":
                key = " ".join(sorted(brands.fold(spec["name"]).split()))
                by_name.setdefault(key, []).append((prices[base]["price"], spec))
    for offers in by_name.values():
        for price, spec in offers:
            others = [p for p, s in offers if s is not spec]
            middle = median(others) if len(others) >= 3 else 0
            if middle and sum(abs(p - middle) <= 0.1 * middle for p in others) >= 3 \
                    and abs(price - middle) > DOUBTFUL * middle and not any(abs(p - price) <= 0.1 * price for p in others):
                spec.update(quality_status="exclude", quality_reason=f"price_doubtful: {price:g}, others {middle:g}")


def main():
    files = {s: daily_files(s) for s in SOURCES}
    # names that stand alone in some list: they decide how a shared line is split
    known = {brands.fold(tidy_cigarette(r["product_name"].lstrip("- ")))
             for days in files.values() for r in read(days[-1][1]) if not re.search(r"[/,]| & ", r["product_name"])}
    everything = {}
    for source, days in files.items():
        first, last = {}, {}
        for date, path in days:
            for row in read(path):
                first.setdefault(row["product_name"], date)
                last[row["product_name"]] = date
        date, path = days[-1]
        specs, prices, merged = {}, {}, 0
        for row in read(path):
            raw, tuik = row["product_name"], (row.get("sub_category_number") or "").strip()
            price = float(row["price"] or 0)
            if price <= 0:
                continue
            for name, kind, reason in products(raw, tuik, known):
                base = re.sub(r"[^a-z0-9]+", "-", brands.fold(name)).strip("-")
                if base in specs:
                    merged += 1                              # the lower price stays
                    if price >= prices[base]["price"]:
                        continue
                pid = clean.prefixed_product_id(base, "02", tuik, default_cat="2")
                size = clean_grocery.pack_size(name) if kind not in (TOBACCO, "Tütün") else {}
                spec = {"listing_id": clean.listing_id(source, pid), "retailer": source, "retailer_product_id": pid,
                        "name": name, "brand": cigarette_brand(name) if kind in (TOBACCO, "Tütün") else "",
                        "category": ("Tütün > " if kind in (TOBACCO, "Tütün") else "Alkol > ") + (kind or "Diğer"),
                        "tuik_code": tuik if len(tuik) == 7 else "", **size,
                        "quality_status": "exclude" if reason else "ok", "quality_reason": reason,
                        "first_seen": first[raw], "last_seen": last[raw], "source_name": raw}
                specs[base] = spec
                prices[base] = {**spec, "date": date, "price": price, "currency": "TRY"}
        if source in OUTDATED:
            for spec in specs.values():
                spec.update(quality_status="exclude", quality_reason=spec["quality_reason"] or "outdated_price_list")
        everything[source] = (specs, prices, date, path, merged)

    mark_doubtful(everything)
    for source, (specs, prices, date, path, merged) in everything.items():
        ordered = sorted(specs, key=lambda b: specs[b]["name"])
        write(OUT / "clean" / f"{source.lower()}_specs.csv", SPEC_FIELDS, [specs[b] for b in ordered])
        for old in (OUT / "prices").glob(f"{source.lower()}_prices_*.csv"):
            old.unlink()
        write(OUT / "prices" / f"{source.lower()}_prices_{date}.csv", PRICE_FIELDS,
              [prices[b] for b in ordered if specs[b]["quality_status"] == "ok"])
        (OUT / "raw").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, OUT / "raw" / f"{source.lower()}_{date}.csv")
        status = Counter(s["quality_status"] for s in specs.values())
        print(f"{source}: {len(read(path))} lines ({date}) -> {status['ok']} products, "
              f"{status['exclude']} excluded, {merged} repeats merged")


if __name__ == "__main__":
    main()

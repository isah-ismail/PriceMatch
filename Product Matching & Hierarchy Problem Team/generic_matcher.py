
import argparse
import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz, process

import train_model

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parent / "Data Collection & Processing Team" / "data"
OUTPUT = ROOT / "data" / "results" / "generic"
VERSION = "generic-v5"

NAME_SAME = 90          # RapidFuzz token_sort_ratio (0-100) for a confirmed name match
NAME_REVIEW = 80        # below this a pair is not a candidate at all
MAX_GROUP = 15          # a bigger group is more likely a chain of mistakes than one product
MAX_PER_BARCODE = 3     # one barcode on more listings of one shop: the shop's placeholder
CHUNK = 2000            # rows compared at once in step 3 (keeps memory small)

# Which trained-model category and which conflict checks fit each data group.
# The model was trained on phones, cosmetics and food pairs; other groups use rules only.
ML_CATEGORY = {"tech": "phones", "cosmetics": "cosmetics", "health": "cosmetics",
               "grocery": "food", "pet": "food"}
RULE_CATEGORY = {"tech": "phones", "cosmetics": "cosmetics", "health": "cosmetics"}  # else "food"

# Groups where a different version number or colour means a different product.
# Not food (flavours, pack counts) and not cosmetics ('krem', shade numbers have their own check).
VERSION_COLOUR_GROUPS = {"tech", "construction", "homegoods", "hobby", "health", "pet"}

SAME_WORDS_ONLY = {"alcohol"}      # skips step 3
# Services: each is sold by one place only (a Bilkent dorm room, a Burger King menu), so never matched.
NOT_MATCHED = {"finance", "education", "restaurants", "accommodation", "vehicles", "health_services", "rent"}

# Words in a (folded) name that mean the item is not sold new.
# 'Yenilio' is a shop of refurbished devices; 'A/B/C Kalite' is the grade of a used device.
NOT_NEW = re.compile(r"\b(outlet|teshir|yenilenmis|refurbished|ikinci el|2 el|yenilio|[abc] kalite)\b")
# Sold with the importer's warranty, not the official Turkish one: a different offer.
# 'İthalatçı Garantili', 'On İthalat Garantili' (not book titles such as 'İthalat - İhracat').
IMPORTER = re.compile(r"\bithalatci\b|\bithalat garanti")
# A camera body or its lens kit: 'Body', 'Gövde', '16-50 mm', '1650MM', '18-135 mm'.
LENS = re.compile(r"\b(\d{2})\s?-?\s?(\d{2,3})\s?mm\b|\b(body|govde)\b")


def condition(name):
    folded = fold(name)
    if NOT_NEW.search(folded):
        return "outlet"
    return "importer_warranty" if IMPORTER.search(folded) else "new"


def lens_conflict(name_a, name_b):
    """The same camera code with a different lens: 'A6400 Body' / 'A6400 18-135 mm Kit'."""
    found = [LENS.search(fold(n)) for n in (name_a, name_b)]
    if not all(found):
        return False
    a, b = ("body" if f[3] else f"{f[1]}-{f[2]}" for f in found)
    return a != b

# A number followed by one of these is a size or count, not a version: '20 w', '128 gb', '3 lu'.
UNIT_WORDS = {"w", "kw", "gb", "tb", "mb", "mah", "mm", "cm", "m", "mt", "metre", "hz", "ms", "ml",
              "l", "lt", "g", "gr", "kg", "v", "inc", "inch", "in", "btu", "adet", "li", "lu", "lik",
              "luk", "parca", "x", "cekirdek", "cpu", "gpu", "core", "k", "p", "yas", "ay", "kisilik",
              "watt", "volt", "amper", "a", "db", "fps", "bit"}

# Colour words (folded) and their other forms: 'gok mavisi' -> mavi.
COLOURS = {
    "siyah": "siyah", "black": "siyah", "beyaz": "beyaz", "white": "beyaz",
    "kirmizi": "kirmizi", "red": "kirmizi", "mavi": "mavi", "mavisi": "mavi", "blue": "mavi",
    "lacivert": "lacivert", "navy": "lacivert", "yesil": "yesil", "yesili": "yesil",
    "green": "yesil", "sari": "sari", "sarisi": "sari", "yellow": "sari", "turuncu": "turuncu",
    "orange": "turuncu", "mor": "mor", "purple": "mor", "pembe": "pembe", "pink": "pembe",
    "gri": "gri", "grisi": "gri", "grey": "gri", "gray": "gri", "grafit": "grafit",
    "antrasit": "antrasit", "gumus": "gumus", "silver": "gumus", "altin": "altin", "gold": "altin",
    "kahverengi": "kahverengi", "kahve": "kahverengi", "brown": "kahverengi", "bej": "bej",
    "beige": "bej", "bordo": "bordo", "lila": "lila", "turkuaz": "turkuaz", "fusya": "fusya",
}

# Our file name -> retailer id in Fatima's database (her retailer list, 2026-12-12).
# Shops not listed here use the same id as the file name. Confirm with her.
SOURCE_IDS = {
    "afeks": "afeksyapimarket", "pozitif": "pozitifteknoloji", "vatan": "vatancomputer",
    "zuhalmuzik": "zuhal_muzik", "lcwhome": "lcwaikiki", "sanatyapi": "sanatyapionline",
    "tasciyapi": "tasciyapimarket",
}

COLUMNS = ["listing_id", "retailer", "name", "brand", "barcode", "model_code",
           "amount", "base_unit", "storage_gb", "url", "retailer_product_id", "image_url",
           "ram_gb", "color"]



def fold(value):
    """Lower case, Turkish letters folded, punctuation removed: 'Şampuan-400ML' -> 'sampuan 400ml'."""
    value = str(value or "").replace("İ", "i").replace("ı", "i").casefold()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w.]+", " ", value).split())


def valid_barcode(value):
    digits = re.sub(r"\D", "", str(value or ""))
    if len(digits) not in (8, 12, 13, 14) or len(set(digits)) == 1:
        return ""
    return digits


def size_key(row):
    """Pack size ('500 g') or storage ('256 gb'), or '' when unknown."""
    try:
        if row["amount"] and row["base_unit"]:
            return f"{float(row['amount']):g} {row['base_unit']}"
        if row["storage_gb"]:
            return f"{float(row['storage_gb']):g} gb"
    except ValueError:
        pass
    return ""


# How many items are in the pack: "48'li", "4 adet", "4x14 g", "14 g x4", "4*100 gr".
PACK_COUNT = re.compile(r"(?<![\d.,])(\d{1,3})\s*(?:['’`]?\s*(?:li|lı|lu|lü|lik|lık|luk|lük)\b|adet\b|[x×*](?=\s*\d))"
                        r"|[x×*]\s*(\d{1,3})\b(?!\s*(?:g|gr|ml|kg|l|lt)\b)")


def same_pack(size_a, size_b, name_a, name_b):
    """True when two pack sizes are the same pack written in two ways:
    '153 g' and '3.2 g' when both names say 48 items, '2.97 ml' and '2970 ml', '1000 gb' and '1024 gb'.
    The count must be in both names: '20x450 g' against '450 g' is a case of 20 against one bag."""
    (amount_a, unit), (amount_b, _) = size_a.split(), size_b.split()
    a, b = float(amount_a), float(amount_b)
    if unit == "gb":                                     # 1 TB is written as 1000, 1024 or 1044 GB
        return abs(a - b) <= 0.05 * max(a, b)
    if a * 1000 == b or b * 1000 == a:                   # '2.970' read as 2.97 instead of 2970
        return True
    count_a, count_b = ({int(n) for found in PACK_COUNT.findall(name.lower()) for n in found if n}
                        for name in (name_a, name_b))
    return any(n > 1 and (abs(a * n - b) <= 0.01 * b or abs(b * n - a) <= 0.01 * a) for n in count_a & count_b)


def version_tokens(name):
    """Folded words with letters and digits split apart: 'JBL Flip7' -> ['jbl', 'flip', '7']."""
    return re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", fold(name).replace(".", " ")).split()


def versions(tokens):
    """Short numbers that name a model or version (Flip 7, Lite 2, M5), not sizes or counts."""
    found = {}
    for k, token in enumerate(tokens):
        following = tokens[k + 1] if k + 1 < len(tokens) else ""
        if token.isdigit() and len(token) <= 2 and following not in UNIT_WORDS:
            found[str(int(token))] = tokens[k - 1] if k else ""   # number: the word before it
    return found


def version_conflict(name_a, name_b):
    tokens_a, tokens_b = version_tokens(name_a), version_tokens(name_b)
    va, vb = versions(tokens_a), versions(tokens_b)
    if set(va) - set(vb) and set(vb) - set(va):
        return True                                   # Flip 7 / Clip 5
    for mine, other_tokens, other in ((va, tokens_b, vb), (vb, tokens_a, va)):
        for number, before in mine.items():
            # 'Lite 2' against a name that has 'Lite' but no 2 anywhere
            if number not in other and len(before) >= 2 and not before.isdigit() and before in other_tokens:
                return True
    return False


def colour_conflict(name_a, name_b):
    ca = {COLOURS[w] for w in fold(name_a).split() if w in COLOURS}
    cb = {COLOURS[w] for w in fold(name_b).split() if w in COLOURS}
    return bool(ca and cb and not ca & cb)


def load_listings(only):
    frames, duplicates = [], 0
    for path in sorted(DATA.glob("*/clean/*_specs.csv")):
        group = path.parent.parent.name
        if group in NOT_MATCHED or (only and group not in only):
            continue
        shop = path.name.removesuffix("_specs.csv")
        specs = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
        if "quality_status" in specs:
            specs = specs[specs["quality_status"].str.strip() != "exclude"]
        specs = specs.reindex(columns=COLUMNS, fill_value="")
        specs["group"] = group
        specs["shop"] = shop
        specs["source_id"] = SOURCE_IDS.get(shop, shop)
        frames.append(specs)
    listings = pd.concat(frames, ignore_index=True)

    # D&R has a tech and a hobby file under one shop id; a listing may be in both.
    before = len(listings)
    listings = listings.drop_duplicates(["source_id", "listing_id"]).reset_index(drop=True)
    duplicates = before - len(listings)

    listings["brand_key"] = listings["brand"].map(fold).str.replace(" ", "")
    listings["barcode_key"] = listings["barcode"].map(valid_barcode)
    listings["code_key"] = listings["model_code"].str.strip().str.upper().where(
        listings["model_code"].str.strip().str.len() >= 4, "")
    listings["size_key"] = listings.apply(size_key, axis=1)
    listings["condition"] = listings["name"].map(condition)
    return listings, duplicates



class Results:
    """Collects pair decisions and which listings are already matched."""

    def __init__(self, listings):
        self.listings = listings
        self.pairs = []
        self.matched = set()        # row numbers already in a "same" pair
        self.counts = Counter()

    def add(self, i, j, method, decision, reason, similarity="", probability=""):
        a, b = self.listings.loc[i], self.listings.loc[j]
        self.pairs.append({
            "method": method, "decision": decision, "similarity": similarity,
            "ml_probability": probability, "reason": reason, "group": a["group"],
            "source_id_a": a["source_id"], "listing_key_a": a["listing_id"], "name_a": a["name"],
            "source_id_b": b["source_id"], "listing_key_b": b["listing_id"], "name_b": b["name"],
            "row_a": i, "row_b": j,
        })
        self.counts[f"{method}_{decision}"] += 1
        if decision == "same":
            self.matched.update((i, j))


def match_by_key(results, key, method, conflict_column, conflict_label):
    """Steps 1 and 2: listings from two or more shops that share a key are the same product.

    The first listing of the key is paired with each of the others (enough to form the group)."""
    listings = results.listings
    candidates = listings[(listings[key] != "") & ~listings.index.isin(results.matched)]
    for (value, _), rows in candidates.groupby([key, "condition"]):
        if rows["shop"].nunique() < 2:
            continue
        if rows["shop"].value_counts().max() > MAX_PER_BARCODE:
            results.counts[f"{method}_placeholder_skipped"] += 1
            continue
        first, *others = rows.index
        for other in others:
            a, b = listings.loc[first, conflict_column], listings.loc[other, conflict_column]
            name_a, name_b = listings.loc[first, "name"], listings.loc[other, "name"]
            # only a conflict in the same unit: '25 adet' vs '50 g' is unknown, not a difference
            if (a and b and a != b and a.split()[-1] == b.split()[-1]
                    and not same_pack(a, b, name_a, name_b)):
                results.add(first, other, method, "review", f"same {method}, {conflict_label} differs ({a} / {b})")
            elif lens_conflict(listings.loc[first, "name"], listings.loc[other, "name"]):
                results.add(first, other, method, "review", f"same {method}, lens or body differs")
            else:
                results.add(first, other, method, "same", f"same {method} {value}")


def best_pairs(names_a, names_b):
    """Mutual best name matches between two shops: (index in a, index in b, score)."""
    best_for_b = {}   # j: (score, i)
    best_for_a = {}   # i: (score, j)
    for start in range(0, len(names_a), CHUNK):
        scores = process.cdist(names_a[start:start + CHUNK], names_b, scorer=fuzz.token_sort_ratio,
                               score_cutoff=NAME_REVIEW, dtype="uint8", workers=-1)
        for offset, row in enumerate(scores):
            j = int(row.argmax())
            if row[j]:
                best_for_a[start + offset] = (int(row[j]), j)
        for j, i in enumerate(scores.argmax(axis=0)):
            score = int(scores[i, j])
            if score and score > best_for_b.get(j, (0, 0))[0]:
                best_for_b[j] = (score, start + int(i))
    return [(i, j, score) for i, (score, j) in best_for_a.items() if best_for_b.get(j, (0, -1))[1] == i]


def match_by_name(results, model):
    """Step 3: within one group, brand and pack size, compare names shop against shop."""
    listings = results.listings
    candidates = listings[(listings["brand_key"] != "") & ~listings.index.isin(results.matched)
                          & ~listings["group"].isin(SAME_WORDS_ONLY)]
    for (group, _, _, _), block in candidates.groupby(["group", "brand_key", "size_key", "condition"]):
        shops = list(block.groupby("shop"))
        if len(shops) < 2:
            continue
        rule_category = RULE_CATEGORY.get(group, "food")
        ml_category = ML_CATEGORY.get(group) if model else None
        cleaned = {shop: [train_model.clean(n, rule_category) for n in rows["name"]] for shop, rows in shops}
        for x in range(len(shops)):
            for y in range(x + 1, len(shops)):
                (shop_a, rows_a), (shop_b, rows_b) = shops[x], shops[y]
                for i, j, score in best_pairs(cleaned[shop_a], cleaned[shop_b]):
                    row_a, row_b = rows_a.index[i], rows_b.index[j]
                    if row_a in results.matched or row_b in results.matched:
                        continue
                    decide(results, row_a, row_b, score, group, rule_category, ml_category, model)


def decide(results, row_a, row_b, score, group, rule_category, ml_category, model):
    name_a, name_b = results.listings.loc[row_a, "name"], results.listings.loc[row_b, "name"]
    conflict = train_model.conflict_reason({"category": rule_category, "name_a": name_a, "name_b": name_b})
    if not conflict and group in VERSION_COLOUR_GROUPS:
        if version_conflict(name_a, name_b):
            conflict = "version conflict"
        elif colour_conflict(name_a, name_b):
            conflict = "colour conflict"
        elif lens_conflict(name_a, name_b):
            conflict = "lens conflict"
    if conflict:
        results.counts["name_conflict_different"] += 1
        results.counts[f"name_{conflict.replace(' ', '_')}"] += 1
        return
    similarity = f"{score / 100:.2f}"
    if score >= NAME_SAME:
        results.add(row_a, row_b, "name", "same", f"name score {similarity}, no conflict", similarity)
    elif ml_category:
        probability, _, _ = train_model.score_pair(model, name_a, name_b, ml_category)
        decision = "same" if probability >= model["threshold"] else "review"
        results.add(row_a, row_b, "name", decision,
                    f"name score {similarity}; model probability {probability:.2f} "
                    f"(threshold {model['threshold']:.2f})", similarity, f"{probability:.3f}")
    else:
        results.add(row_a, row_b, "name", "review", f"name score {similarity}, no model for this group",
                    similarity)



# ---- Step 4: second pass ----------------------------------------------------------------------

PART_NUMBER = re.compile(r"\b([A-Z0-9]{4,6}TU/A)\b")          # Apple, sold in Turkey: MTP03TU/A
NOT_A_PHONE = re.compile(r"kilif|koruyucu|\bcase\b|\bcam\b|kapak|kablo|sarj|uyumlu|tutucu|aksesuar|lens|adapt")
IPHONE = re.compile(r"\biphone (\d{2}|air|se)\s?(e\b)?\s?(pro max|pro|plus|max|mini)?")
# Apple's colour words that are not in COLOURS
APPLE_COLOURS = {"lavanta", "adacayi", "ultramarin", "gece", "yildiz", "col", "dogal", "bulut", "gokyuzu",
                 "sis", "derin", "uzay", "acik", "abis", "kozmik", "teal", "deniz"}
COLOUR_FORMS = {"beyazi": "beyaz", "siyahi": "siyah", "naturel": "dogal", "natural": "dogal"}


# Generic names are common here ('Siena Koltuk Takımı', 'Çekiç Sapı 100gr'), so the same words are only
# trusted when the shops give the same brand or the brand is written in the name.
BRAND_NEEDED = {"homegoods", "construction", "tech"}


def iphone_key(folded):
    """'apple iphone 15 128gb siyah' -> ('15', '', 128, {'siyah'}); None when a part is missing."""
    found = IPHONE.search(folded)
    if not found or NOT_A_PHONE.search(folded):
        return None
    sizes = [int(n) * (1024 if unit == "tb" else 1) for n, unit in re.findall(r"(\d+)\s?(gb|tb)\b", folded)]
    storage = max((n for n in sizes if n >= 64), default=0)      # smaller numbers are the RAM
    words = [COLOUR_FORMS.get(w, COLOURS.get(w, w)) for w in folded.split()]
    known = APPLE_COLOURS | set(COLOURS.values())
    colour = frozenset(w for w in words if w in known)
    if not storage or not colour:
        return None
    return found[1] + (found[2] or ""), found[3] or "", storage, tuple(sorted(colour))


# Xiaomi and Huawei: their own shops give no barcode and write the name in another order, so the
# device is read from the name: model words, RAM, storage, colour.
DEVICE_BRANDS = {"xiaomi", "redmi", "poco", "huawei"}
BRAND_SHOPS = {"xiaomi", "huawei"}
NOT_A_DEVICE = re.compile(
    r"kilif|koruyucu|kordon|kayis|uyumlu|kapak|kapag|\bcam\b|\bcase\b|strap|batarya|lcd|yedek|filtre|filter|aparat"
    r"|adaptor|\bicin\b|canta|paket|bundle|klavye|keyboard|kalem|cover|brush|mop pad|\blens\b|kumanda")
MEMORY_PAIR = re.compile(r"(?<![\w.])(\d{1,2}) ?(?:gb|g)? ?(?:ram)? ?[/+ ] ?(\d{2,4}|1|2) ?(gb|tb|g)\b"
                         r"|(?<![\w.])(4|6|8|12|16) ?g? (64|128|256|512)\b(?! ?mah)")
SHADE_COLOURS = {**COLOURS, "siyahi": "siyah", "midnight": "siyah", "beyazi": "beyaz", "moru": "mor", "gumusu": "gumus",
                 "pembesi": "pembe", "rose": "pembe", "turuncusu": "turuncu", "kirmizisi": "kirmizi",
                 "mocha": "kahverengi", "titanyum": "titanyum", "beji": "bej"}
SHADE_COLOURS.pop("grafit"), SHADE_COLOURS.pop("antrasit")
SHADES = set("gece yarisi obsidyen kozmik kum inci buz buzul okyanus sis sisli mint nane lavanta galaksi gok turkuaz "
             "saten bulut likit derin lotus mese canli palmiye orman koyu acik seramik ceramic nebula yildiz uzay "
             "parlak opal kesif isiltili denim kutup ardic celik steel graphite grafit mat gun batimi gunbatimi "
             "isiltisi kobalt ay isigi alacakaranlik deniz pearl ivory space deep light mystic titan rengi renk "
             "mist palm sand sandy glacier glacial frost forest".split())
DEVICE_NOISE = set("xiaomi huawei mi akilli telefon telefonu cep tablet android bluetooth tws anc kulak ici kulaklik "
                   "kulakligi saat saati bileklik hoparlor tasinabilir turkiye garantili resmi distributor ram rom "
                   "hafiza gb yeni new nesil eu gl inc inch emui harmonyos wifi wi fi cift sim dual dokunmatik ekran "
                   "amoled true wireless stereo robot supurge hava temizleyici temizleme cihazi makinesi "
                   "oyuncu monitor monitoru cocuk edition versiyonu twx ve ile kablosuz mah powerbank ghz "
                   "4gnet".split())
DEVICE_WORDS = {"aktif": "active", "kamera": "camera", "kamerasi": "camera", "xaomi": "xiaomi"}


def device_key(name, ram="", storage="", colour=""):
    """(model words, RAM, storage, colours); None for accessories and parts. The columns fill in
    what the name does not say. These two give the same key:
    'REDMI 17 Siyah 4 GB +256 GB', 'Xiaomi Redmi 17 4/256GB Akıllı Telefon Siyah'"""
    name = re.sub(r"(?i)\bpro\+", "pro plus ", name)
    # screen sizes are left out, except 9.7: the Redmi Pad 2 comes in 11 and 9.7 inches
    name = re.sub(r"(?i)\b9[.,]7\b", " size97 ", name)
    name = re.sub(r"(?i)\d+(?:[.,]\d+)?\s*(?:\"|''|”|inç|inc\b|inch|ghz)", " ", name)
    text = fold(name)
    if NOT_A_DEVICE.search(text):
        return None
    text = text.replace("ceramic edition", "ceramicedition")     # its own model, not a colour
    text = re.sub(r"\b([45]) ?g\b(?! ?\d{3}\b)", r"\1gnet", text)

    def gb(number, unit):
        return int(number) * (1024 if unit == "tb" else 1)

    ram, storage = (int(float(v)) if v else None for v in (ram, storage))
    pair = MEMORY_PAIR.search(text)
    if pair:
        first, second = (int(pair[1]), gb(pair[2], pair[3])) if pair[1] else (int(pair[4]), int(pair[5]))
        pair = pair if first < second and second >= 32 else None
    if pair:
        ram, storage = first, second
        text = text[:pair.start()] + " " + text[pair.end():]
    else:
        for number, unit in re.findall(r"\b(\d+) ?(gb|tb)\b", text):
            if gb(number, unit) >= 32:
                storage = gb(number, unit)
            else:
                ram = gb(number, unit)
        text = re.sub(r"\b\d+ ?(?:gb|tb)\b", " ", text)
    words = []
    for word in re.sub(r"(\d+) ?mm\b", r" \1mm ", text).split():
        word = DEVICE_WORDS.get(word, word)
        words += [word] if re.fullmatch(r"\d+mm|size97|[45]gnet", word) else version_tokens(word)
    if not any(w in SHADE_COLOURS for w in words):
        words += fold(colour).split()
    colours = {SHADE_COLOURS[w] for w in words if w in SHADE_COLOURS}
    if len(colours) > 1:
        colours.discard("titanyum")                      # Titanyum Gümüş
    if colours == {"gri", "gumus"}:
        colours = {"gri"}                                # Gümüş Gri
    model = tuple(sorted({w for w in words if w not in SHADE_COLOURS and w not in SHADES and w not in DEVICE_NOISE}))
    return (model, ram, storage, tuple(sorted(colours))) if model else None


def device_keys(column):
    """device_key for every Xiaomi / Huawei listing (None for the rest). A phone or tablet needs a colour.
    A missing RAM is filled in when the same model, storage and colour comes with one RAM size only."""
    keys = [device_key(n, r, s, c) if b in DEVICE_BRANDS and g == "tech" else None
            for n, r, s, c, b, g in zip(column["name"], column["ram_gb"], column["storage_gb"], column["color"],
                                        column["brand_key"], column["group"])]
    # The maker is part of the key: Huawei and Xiaomi both sell a "Watch 5"
    keys = [None if not k or (k[2] and not k[3]) else (("huawei" if b == "huawei" else "xiaomi", *k[0]), *k[1:])
            for k, b in zip(keys, column["brand_key"])]
    rams = defaultdict(set)
    for k in keys:
        if k and k[1]:
            rams[k[0], k[2], k[3]].add(k[1])
    return [(k[0], next(iter(rams[k[0], k[2], k[3]])), *k[2:]) if k and not k[1] and len(rams[k[0], k[2], k[3]]) == 1
            else k for k in keys]


# The size or count in a words key ('800g', '3x') or in the name itself ('20 li': the key's sorted words split it).
SIZE_IN_NAME = re.compile(r"\d(?:g|kg|ml|l)\b|\b\d+ (?:li|lu|lik|luk)\b|\d+x\b")


def words_key(folded):
    """The words of a name in alphabetical order, with sizes written one way:
    'Nestle G.25 Gr. Nesquik Bar' and 'Nestle Nesquik Bar 25 G 1 Adet' give the same key."""
    name = " ".join(re.sub(r"(?<!\d)\.|\.(?!\d)", " ", folded).split())
    name = re.sub(r"\b(\d+) ?(?:adet|li|lu)? ?x ?(?=\d)", r"\1x ", name)       # 3 adet x 25 g -> 3x 25 g
    name = re.sub(r"\b1 ?adet\b", "", name)
    for unit, forms in (("g", "gr|gram|g"), ("l", "lt|litre|l"), ("ml", "ml"), ("kg", "kg|kilo")):
        name = re.sub(rf"(\d) ?(?:{forms})\b", rf"\1{unit}", name)
    words = set(name.split()) - {"g"}
    if {"cereal", "gevrek"} <= words:
        words.discard("cereal")
    return " ".join(sorted(words))


def second_pass(results):
    listings = results.listings
    rows = range(len(listings))
    column = {c: listings[c].tolist() for c in ("group", "source_id", "condition", "barcode_key", "brand_key",
                                                "code_key", "size_key", "name", "ram_gb", "storage_gb", "color")}
    folded = [fold(n) for n in column["name"]]
    parent = list(rows)

    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for pair in results.pairs:
        if pair["decision"] == "same":
            parent[root(pair["row_a"])] = root(pair["row_b"])
    size = Counter(root(i) for i in rows)
    blocked = {r for r, n in size.items() if n > MAX_GROUP}

    in_name = [(PART_NUMBER.search(n.upper()) or [""])[0] for n in column["name"]]
    facts = defaultdict(lambda: (set(), set(), set()))                # root: (part numbers, barcodes, shops)
    for i in rows:
        numbers, barcodes, shops = facts[root(i)]
        numbers.add(in_name[i]); barcodes.add(column["barcode_key"][i]); shops.add(column["source_id"][i])
    for sets in facts.values():
        sets[0].discard(""); sets[1].discard("")

    def part_number(i):
        """The number in the name wins; the model_code column only when the group does not contradict it."""
        if in_name[i]:
            return in_name[i]
        code = column["code_key"][i]
        return code if code.endswith("TU/A") and not facts[root(i)][0] - {code} else ""

    numbers_of = [part_number(i) for i in rows]
    for i in rows:
        if numbers_of[i]:
            facts[root(i)][0].add(numbers_of[i])

    def join(i, j, method, reason):
        a, b = root(i), root(j)
        if a == b:
            return
        if a in blocked or b in blocked or size[a] + size[b] > MAX_GROUP:
            results.counts["second_pass_too_big"] += 1
            return
        if len(facts[a][0] | facts[b][0]) > 1:
            results.counts["second_pass_part_numbers_differ"] += 1
            return
        parent[a] = b
        size[b] += size[a]
        for mine, other in zip(facts[b], facts[a]):
            mine |= other
        results.add(i, j, method, "same", reason)
        return True

    def blocks(keys):
        found = defaultdict(list)
        for i in rows:
            if keys[i]:
                found[keys[i], column["condition"][i]].append(i)
        return [(key, members) for (key, _), members in found.items() if len(members) > 1]

    for number, members in blocks(numbers_of):
        for i in members[1:]:
            join(i, members[0], "part_number", f"same Apple part number {number}")

    for key, members in blocks([iphone_key(n) for n in folded]):
        for i in members[1:]:
            join(i, members[0], "phone_spec", f"same iPhone model, storage and colour {key}")

    for key, members in blocks(device_keys(column)):
        barcodes = {root(i) for i in members if facts[root(i)][1]}
        own = defaultdict(set)                 # two shades in the brand's own shop: which one is meant is unknown
        for i in members:
            if column["source_id"][i] in BRAND_SHOPS:
                own[column["source_id"][i]].add(folded[i])
        if len(barcodes) > 1 or any(len(names) > 1 for names in own.values()):
            results.counts["device_several_barcodes_or_shades"] += 1
            continue
        anchor = next((i for i in members if root(i) in barcodes), members[0])
        for i in members:
            join(i, anchor, "device_spec", f"same model, memory and colour {key}")

    # Not hobby: two editions of a book have the same title.
    keys = [words_key(n) if g != "hobby" else "" for n, g in zip(folded, column["group"])]
    # Two words are enough for alcohol and tobacco only ("Marlboro Edge", "Lark"); kept apart from other groups.
    keys = [f"{g}: {k}" if g in SAME_WORDS_ONLY else k if k.count(" ") >= 2 else ""
            for k, g in zip(keys, column["group"])]
    for key, members in blocks(keys):
        with_barcode = {root(i) for i in members if facts[root(i)][1]}
        codes = {column["code_key"][i] for i in members} - {""}
        sizes = {column["size_key"][i] for i in members} - {""}
        same_unit = len({s.split()[-1] for s in sizes}) < len(sizes)
        brands = {column["brand_key"][i] for i in members}
        new_barcode = False
        if len(with_barcode) > 1:
            # A maker sometimes gives the same product a new barcode (new packaging, new company).
            # Allowed only when the name says the size or count, and only one of the listings is
            # already in a group: lone listings join it, two groups are never merged.
            groups_with_barcode = [r for r in with_barcode if size[r] > 1]
            if len(groups_with_barcode) != 1 or not (SIZE_IN_NAME.search(key) or SIZE_IN_NAME.search(folded[members[0]])):
                results.counts["same_words_several_barcodes"] += 1
                continue
            new_barcode = True
        if len(codes) > 1 or (same_unit and not re.search(r"\d(?:g|kg|ml|l)\b", key)):
            results.counts["same_words_code_or_size_differs"] += 1
            continue
        if any(column["group"][i] in BRAND_NEEDED for i in members) and (len(brands) > 1 or "" in brands):
            name = folded[members[0]].replace(" ", "")
            if not any(len(b) >= 3 and b in name for b in brands):
                results.counts["same_words_brand_unknown"] += 1
                continue
        anchor = next((i for i in members if root(i) in (groups_with_barcode if new_barcode else with_barcode)),
                      members[0])
        for i in members:
            if root(i) != root(anchor) and facts[root(i)][2] & facts[root(anchor)][2]:
                results.counts["same_words_same_shop"] += 1
                continue
            if new_barcode and root(i) != root(anchor) and root(i) in with_barcode:
                if join(i, anchor, "same_words", "exactly the same name words and size; the barcode differs "
                                                 "(the maker's new barcode for the same product)"):
                    results.counts["same_words_new_barcode"] += 1
                continue
            join(i, anchor, "same_words", "exactly the same name words")


# ---- Step 5: groups ---------------------------------------------------------------------------

def tidy_phone_name(name):
    """'APPLE iPhone 15 6 GB 256 GB Akıllı Telefon Mavi MTP93TU/A' -> 'Apple iPhone 15 256 GB Mavi'"""
    name = re.sub(r"\([^)]*garanti[^)]*\)|\b[A-Z0-9]{4,6}TU/A\b|Ak[ıi]ll[ıi] (?:Cep )?Telefonu?|Cep Telefonu?"
                  r"|\b\d{1,2} GB RAM\b", "", name, flags=re.I)
    name = re.sub(r"\b(?:4|6|8|12) GB (?=\d+ ?[GT]B)", "", name)
    name = re.sub(r"(\d) ?(GB|TB)\b", lambda m: f"{m[1]} {m[2].upper()}", name, flags=re.I)
    return " ".join(re.sub(r"^(?:apple )?iphone", "Apple iPhone", name.strip(), flags=re.I).split()).strip(" -")


def display(rows):
    """One name and picture for a group: the listing whose name is most like all the others."""
    names = rows["name"].tolist()
    images = rows["image_url"].tolist()

    def score(name):
        points = sum(fuzz.token_set_ratio(name, other) for other in names)
        return points - 25 * name.isupper() - 15 * bool(re.search(r"[()|]", name)) - max(0, len(name) - 90)

    order = sorted(range(len(names)), key=lambda k: -score(names[k]))
    best = names[order[0]]
    if any(iphone_key(fold(n)) for n in names):
        best = tidy_phone_name(best)
    return best, next((images[k] for k in order if images[k].startswith("http")), "")


def join_pairs(pairs):
    """Union-find over "same" pairs: (root of each row, rows of each root)."""
    parent = {}

    def root(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for pair in pairs:
        parent[root(pair["row_a"])] = root(pair["row_b"])
    members = defaultdict(list)
    for row in list(parent):
        members[root(row)].append(row)
    return root, members


def one_listing_per_shop(results, rows):
    """A group shows one offer per shop. When a shop has two listings in one group (Beymen sells the same
    phone under two listings), the listing whose name is most like the other shops' listings stays in
    the group and the others are left out. The group itself stays whole."""
    shop_of, name_of = results.listings["source_id"], results.listings["name"]
    by_shop = defaultdict(list)
    for r in rows:
        by_shop[shop_of[r]].append(r)
    kept = []
    for shop, shop_rows in by_shop.items():
        others = [name_of[r] for r in rows if shop_of[r] != shop]
        kept.append(max(shop_rows, key=lambda r: sum(fuzz.token_set_ratio(name_of[r], o) for o in others)))
    return kept


def build_groups(results):
    """Join "same" pairs into groups (union-find); oversized groups go to review."""
    same = [p for p in results.pairs if p["decision"] == "same"]
    root, members = join_pairs(same)
    left_out = set()
    for r, member_rows in members.items():
        if len(member_rows) <= MAX_GROUP:
            kept = one_listing_per_shop(results, member_rows)
            left_out.update(set(member_rows) - set(kept))
    for pair in same:
        if pair["row_a"] in left_out or pair["row_b"] in left_out:
            pair["decision"] = "same_shop_duplicate"
            pair["reason"] += "; the shop already has another listing in this group, so this one is left out"
    results.counts["same_shop_duplicates_left_out"] = len(left_out)

    order = {"barcode": 0, "model_code": 1, "name": 2, "part_number": 3, "phone_spec": 4, "device_spec": 5,
             "same_words": 6}
    first_method = {}
    for pair in same:
        r = root(pair["row_a"])
        if order[pair["method"]] < order.get(first_method.get(r), 9):
            first_method[r] = pair["method"]

    listings, rows, group_id = results.listings, [], 0
    for r, member_rows in members.items():
        if len(member_rows) > MAX_GROUP:
            for pair in same:
                if root(pair["row_a"]) == r:
                    pair["decision"] = "review"
                    pair["reason"] += f"; group of {len(member_rows)} listings is too big to trust"
            results.counts["groups_too_big"] += 1
            continue
        group_id += 1
        first = listings.loc[member_rows[0]]
        method = first_method[r]
        if method == "barcode":
            identity = f"barcode:{first['barcode_key']}"
        elif method == "model_code":
            identity = f"code:{first['brand_key']}|{first['code_key']}"
        else:
            identity = f"name:{first['group']}|{first['brand_key']}|{first['size_key']}|{first['listing_id']}"
        if first["condition"] != "new":
            identity += f"|{first['condition']}"
        member_rows = [x for x in member_rows if x not in left_out]
        if len(member_rows) < 2:                 # all from one shop: not a match between shops
            group_id -= 1
            continue
        members_table = listings.loc[member_rows]
        shops = members_table["shop"].nunique()
        product_name, product_image = display(members_table)
        for row in member_rows:
            item = listings.loc[row]
            rows.append({
                "group_id": group_id, "identity_key": identity, "method": method,
                "group": item["group"], "listings_in_group": len(member_rows), "shops_in_group": shops,
                "source_id": item["source_id"], "listing_key": item["listing_id"],
                "retailer": item["retailer"], "condition": item["condition"],
                "name": item["name"], "brand": item["brand"],
                "barcode": item["barcode_key"], "url": item["url"],
                # the live database has no 7-digit category code in front of the shop's own id
                "retailer_product_id": re.sub(r"^\d{7}-", "", item["retailer_product_id"]),
                "product_name": product_name, "product_image": product_image,
            })
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description="Match every shop's listings across all categories.")
    parser.add_argument("--only", nargs="*", help="data groups to match, e.g. grocery cosmetics")
    parser.add_argument("--no-model", action="store_true", help="rules only, without the trained model")
    args = parser.parse_args()

    model = None
    if not args.no_model and train_model.MODEL_FILE.exists():
        model = train_model.load_model()

    listings, duplicates = load_listings(set(args.only or []))
    print(f"Loaded {len(listings)} listings from {listings['shop'].nunique()} shops "
          f"({duplicates} duplicate listings skipped)")

    results = Results(listings)
    match_by_key(results, "barcode_key", "barcode", "size_key", "pack size")
    print("Step 1 barcode:", results.counts["barcode_same"], "same,", results.counts["barcode_review"], "review")
    match_by_key(results, "code_key", "model_code", "size_key", "storage")
    print("Step 2 model code:", results.counts["model_code_same"], "same,", results.counts["model_code_review"], "review")
    match_by_name(results, model)
    print("Step 3 name:", results.counts["name_same"], "same,", results.counts["name_review"], "review,",
          results.counts["name_conflict_different"], "rejected by a conflict")
    second_pass(results)
    print("Step 4 second pass:", results.counts["part_number_same"], "part number,",
          results.counts["phone_spec_same"], "iPhone,", results.counts["device_spec_same"], "Xiaomi/Huawei,", results.counts["same_words_same"], "same words")
    groups = build_groups(results)

    OUTPUT.mkdir(parents=True, exist_ok=True)
    predictions = pd.DataFrame(results.pairs).drop(columns=["row_a", "row_b"], errors="ignore")
    predictions.insert(0, "algorithm_version", VERSION)
    predictions.to_csv(OUTPUT / "matching_predictions.csv", index=False, encoding="utf-8-sig")
    groups.to_csv(OUTPUT / "canonical_groups.csv", index=False, encoding="utf-8-sig")

    summary = {
        "algorithm_version": VERSION,
        "settings": {"name_same": NAME_SAME / 100, "name_review": NAME_REVIEW / 100, "max_group": MAX_GROUP,
                     "max_listings_per_barcode_per_shop": MAX_PER_BARCODE,
                     "model": model["version"] if model else "not used"},
        "groups_matched": sorted(listings["group"].unique()),
        "listings": len(listings),
        "duplicate_listings_skipped": duplicates,
        "counts": dict(results.counts),
        "product_groups": int(groups["group_id"].nunique()) if len(groups) else 0,
        "listings_in_groups": len(groups),
        "groups_per_category": groups.groupby("group")["group_id"].nunique().to_dict() if len(groups) else {},
        "source_id_mapping": SOURCE_IDS,
    }
    (OUTPUT / "matching_run.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ("product_groups", "listings_in_groups", "groups_per_category")},
                     indent=2))
    print(f"Saved in {OUTPUT}")


if __name__ == "__main__":
    main()

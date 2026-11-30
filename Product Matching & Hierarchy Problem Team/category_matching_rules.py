"""Category-specific experimental matching rules.

Cars:
    Specification agreement, NOT proof of the same physical used car.

Dorms:
    Room-specification agreement, NOT the same accommodation property.

Cosmetics:
    Product-variant matching using limited title-derived features.

Cars and dorms use supplied attributes from the comparison CSV.
They are therefore attribute-assisted experiments.
"""

import html
import re
import unicodedata


VERSION = "category-benchmark-v1"


def normalize(value):
    value = "" if value is None else str(value)
    value = html.unescape(value)
    value = value.replace("İ", "i").replace("ı", "i").casefold()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )
    return " ".join(value.split())


def clean_name(value, category):
    value = normalize(value)

    if category == "dorms":
        # Dorm names embed fees, billing explanations and URLs.
        # These must not influence specification similarity.
        pieces = []

        for piece in value.split("|"):
            if re.search(
                r"https?://|www\.|\.edu\.tr|"
                r"\bper semester\b|\bper academic year\b|"
                r"\bper month\b|\bmonths\b|\btl\b|₺",
                piece,
            ):
                continue

            # Drop a standalone academic-year segment.
            if re.fullmatch(r"\s*20\d{2}\s*-\s*20\d{2}\s*", piece):
                continue

            pieces.append(piece)

        value = " ".join(pieces)

    # Standardize units without deleting identity-bearing numbers.
    value = re.sub(r"\b(?:gr|gram)\b", "g", value)
    value = re.sub(r"\b(?:mililitre|mililiter)\b", "ml", value)
    value = re.sub(r"(\d)\s*,\s*(\d)", r"\1.\2", value)
    value = re.sub(
        r"(\d+(?:\.\d+)?)\s+(ml|g|kg|l|adet)\b",
        r"\1\2",
        value,
    )

    # Keep decimal points, hyphens and multiplication notation.
    value = re.sub(r"[^\w\s.\-×]", " ", value)
    return " ".join(value.split())


def tokens(value):
    return tuple(sorted(normalize(value).split()))


def decision(status, reason):
    return status, reason


def integer(value):
    value = normalize(value)

    if re.fullmatch(r"\d+(?:\.0+)?", value):
        return str(int(float(value)))

    return ""


def condition(value):
    value = normalize(value)

    if value in {"new", "yeni", "sifir"}:
        return "new"

    if value in {"used", "second hand", "second-hand", "ikinci el"}:
        return "used"

    return ""


# Deliberately limited vocabulary for the current car sample.
# Longest names are matched first, preserving Cross/electric variants.
CAR_MODELS = [
    "hyundai kona elektrik",
    "hyundai santa fe",
    "hyundai ioniq 3",
    "hyundai ioniq 5",
    "hyundai ioniq 6",
    "hyundai ioniq 9",
    "hyundai accent",
    "hyundai bayon",
    "hyundai inster",
    "hyundai tucson",
    "hyundai kona",
    "hyundai i20",
    "hyundai i30",
    "toyota corolla cross",
    "toyota yaris cross",
    "toyota corolla",
    "toyota c-hr",
    "toyota yaris",
    "renault austral",
    "renault boreal",
    "renault duster",
    "renault fluence",
    "renault megane",
    "renault symbol",
    "renault clio",
    "volkswagen passat",
    "volkswagen jetta",
    "volkswagen golf",
    "volkswagen polo",
    "citroen c4",
    "fiat egea",
    "fiat linea",
    "fiat palio",
    "fiat punto",
    "ford focus",
    "honda civic",
    "kia cerato",
    "opel astra",
    "opel corsa",
    "peugeot 307",
    "peugeot 308",
    "skoda octavia",
    "audi a3",
    "audi a6",
]

# Model names sometimes appear without the manufacturer in an advert.
CAR_ALIASES = {
    "egea": "fiat egea",
    "linea": "fiat linea",
    "palio": "fiat palio",
    "punto": "fiat punto",
    "corolla cross": "toyota corolla cross",
    "corolla": "toyota corolla",
    "yaris cross": "toyota yaris cross",
    "yaris": "toyota yaris",
    "megane": "renault megane",
    "clio": "renault clio",
    "fluence": "renault fluence",
}


def car_model(name):
    name = normalize(name)
    name = re.sub(r"[/|_]", " ", name)

    found = []

    for model in sorted(CAR_MODELS, key=len, reverse=True):
        if re.search(r"(?<!\w)" + re.escape(model) + r"(?!\w)", name):
            found.append(model)

    # Prefer a longer model that contains a shorter matched model.
    if found:
        longest = found[0]
        if any(model not in longest for model in found[1:]):
            return ""
        return longest

    for alias in sorted(CAR_ALIASES, key=len, reverse=True):
        if re.search(r"(?<!\w)" + re.escape(alias) + r"(?!\w)", name):
            return CAR_ALIASES[alias]

    # Unsupported/ambiguous models remain review cases.
    return ""


def car_attributes(a, b):
    model_a = car_model(a["name"])
    model_b = car_model(b["name"])
    year_a = integer(a.get("year", ""))
    year_b = integer(b.get("year", ""))
    state_a = condition(a.get("condition", ""))
    state_b = condition(b.get("condition", ""))
    version_a = tokens(a.get("version", ""))
    version_b = tokens(b.get("version", ""))

    comparisons = {
        "model": (model_a, model_b),
        "year": (year_a, year_b),
        "condition": (state_a, state_b),
        "version": (version_a, version_b),
    }

    conflicts = [
        field
        for field, (left, right) in comparisons.items()
        if left and right and left != right
    ]

    if conflicts:
        return decision(
            "different",
            "Car specification conflict: " + ", ".join(conflicts),
        )

    missing = [
        field
        for field, (left, right) in comparisons.items()
        if not left or not right
    ]

    if missing:
        return decision(
            "review",
            "Missing or unsupported car attributes: " + ", ".join(missing),
        )

    return decision(
        "same",
        "Supplied year, condition and version agree; parsed model agrees. "
        "This is specification agreement, not physical-vehicle identity.",
    )


def room_type(value):
    value = normalize(value)

    aliases = {
        "standart": "standard",
        "standard": "standard",
        "ensuite": "ensuite",
        "en-suite": "ensuite",
        "en suite": "ensuite",
        "suite": "suite",
        "suit": "suite",
        "studio": "studio",
        "studyo": "studio",
        "partitioned": "partitioned",
    }

    return aliases.get(value, "")


def dorm_features(name):
    name = normalize(name)

    bed = ""
    if "ranza" in name or "bunk" in name:
        bed = "bunk"
    elif re.search(r"\bnormal yatak|\bnormal bed", name):
        bed = "normal"

    kitchen = ""
    if "mutfaksiz" in name or "no kitchen" in name:
        kitchen = "no"
    elif re.search(r"mutfakli|kitchenette|with kitchen", name):
        kitchen = "yes"

    return {"bed": bed, "kitchen": kitchen}


def dorm_attributes(a, b):
    occupancy_a = integer(a.get("occupancy", ""))
    occupancy_b = integer(b.get("occupancy", ""))

    if occupancy_a and occupancy_b and occupancy_a != occupancy_b:
        return decision("different", "Different room occupancy")

    type_a = room_type(a.get("room_type", ""))
    type_b = room_type(b.get("room_type", ""))

    if type_a and type_b and type_a != type_b:
        return decision("different", "Different supplied room classes")

    features_a = dorm_features(a["name"])
    features_b = dorm_features(b["name"])

    for feature in ("bed", "kitchen"):
        left = features_a[feature]
        right = features_b[feature]

        if left and right and left != right:
            return decision("different", f"Explicit {feature} conflict")

    if not all((occupancy_a, occupancy_b, type_a, type_b)):
        return decision("review", "Missing occupancy or recognized room class")

    return decision(
        "same",
        "Supplied occupancy and room class agree; no parsed bed/kitchen "
        "conflict. Unstated amenities and location are not verified.",
    )


def package_size(value):
    """Return (unit, amount_per_item, count), or None.

    2x50ml and 100ml remain different packages.
    Ambiguous multi-size descriptions remain unknown.
    """
    value = normalize(value)
    value = re.sub(r"\b(?:gr|gram)\b", "g", value)
    value = value.replace(",", ".")

    pattern = (
        r"(?<![\w.])"
        r"(?:(\d+)\s*[x×]\s*)?"
        r"(\d+(?:\.\d+)?)\s*(ml|kg|g|l|adet)\b"
    )
    matches = list(re.finditer(pattern, value))

    if len(matches) != 1:
        return None

    match = matches[0]
    count = int(match.group(1) or 1)
    amount = float(match.group(2))
    unit = match.group(3)

    if unit == "l":
        amount *= 1000
        unit = "ml"
    elif unit == "kg":
        amount *= 1000
        unit = "g"

    if amount <= 0 or count <= 0:
        return None

    return unit, round(amount, 6), count


def cosmetic_features(row):
    name = clean_name(row["name"], "cosmetics")

    # First-token brand blocking is an experimental approximation.
    words = name.split()
    brand = words[0] if words else ""

    size = (
        package_size(row.get("size", ""))
        or package_size(name)
    )

    spf = re.search(r"\bspf\s*(\d+)", name)
    concentration = re.search(r"\b(edp|edt|edc)\b", name)

    # Remaining numeric tokens can include shade or model identifiers.
    without_size = re.sub(
        r"(?:\d+\s*[x×]\s*)?\d+(?:\.\d+)?\s*(ml|kg|g|l|adet)\b",
        " ",
        name,
    )
    numbers = tuple(sorted(re.findall(r"\b\d+\b", without_size)))

    markers = {
        term
        for term in (
            "sensitive", "extra", "hassas", "matte", "mat",
            "waterproof", "suya", "sekersiz", "sugar",
            "cilek", "strawberry", "vanilya", "vanilla",
            "lavanta", "lavender", "limon", "lemon",
            "kokusuz", "unscented",
        )
        if re.search(r"\b" + re.escape(term) + r"\b", name)
    }

    return {
        "name": name,
        "brand": brand,
        "size": size,
        "spf": spf.group(1) if spf else "",
        "concentration": concentration.group(1) if concentration else "",
        "numbers": numbers,
        "markers": markers,
    }


def cosmetics_gate(a, b):
    """Return rejection/review, or compatible-but-unconfirmed evidence."""
    left = cosmetic_features(a)
    right = cosmetic_features(b)

    if not left["brand"] or not right["brand"]:
        return "review", "Missing brand token"

    if left["brand"] != right["brand"]:
        return "review", "Different first-token brand; mapping needed"

    if left["size"] and right["size"] and left["size"] != right["size"]:
        return "different", "Different size or package configuration"

    for field in ("spf", "concentration"):
        if left[field] and right[field] and left[field] != right[field]:
            return "different", f"Different {field}"

    if left["numbers"] != right["numbers"]:
        return "review", "Different/missing shade or other numeric evidence"

    if left["markers"] != right["markers"]:
        return "review", "Different/missing variant words require verification"

    if not left["size"] or not right["size"]:
        return "review", "Missing or ambiguous size/pack evidence"

    return "compatible", "Parsed brand, size and variant indicators agree"


def category_decision(category, a, b, method, similarity, threshold):
    """
    method: attributes or hybrid
    similarity: freshly calculated cleaned token-sort score, 0..1

    Cosmetics hybrid is a heuristic, not guaranteed identity.
    Its false positives must be measured against independent labels.
    """
    if category == "cars":
        status, reason = car_attributes(a, b)

    elif category == "dorms":
        status, reason = dorm_attributes(a, b)

    elif category == "cosmetics":
        status, reason = cosmetics_gate(a, b)

        if status != "compatible":
            return status, reason

        same_descriptor = (
            tokens(clean_name(a["name"], category))
            == tokens(clean_name(b["name"], category))
        )

        if same_descriptor:
            return "same", "Equivalent cleaned descriptor and package"

        if method == "attributes":
            return "review", (
                "Parsed attributes agree, but product-line/variant "
                "equivalence is not established"
            )

        if similarity >= threshold:
            return "same", (
                f"Experimental cosmetics hybrid: compatible parsed "
                f"features and name similarity {similarity:.3f}"
            )

        return "review", (
            f"Compatible parsed features but similarity {similarity:.3f}"
        )

    else:
        raise ValueError(f"Unknown category: {category}")

    if method == "attributes" or status != "same":
        return status, reason

    if similarity >= threshold:
        return "same", reason + f"; name similarity {similarity:.3f}"

    return "review", (
        reason + f"; low name similarity {similarity:.3f}"
    )
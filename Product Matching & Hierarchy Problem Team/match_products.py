"""
Match Beymen and Pozitif iPhones and compare the prices of confirmed matches.

Decisions come from the Hybrid rules in matching_rules.py:
    same       confirmed match (written to product_matches.csv)
    review     uncertain; never confirmed automatically (matching_reviews.csv)
    different  known conflict in model, storage or colour

When the trained model exists (train_model.py), every confirmed and review
pair also gets the model's match probability as extra evidence. The model
never confirms a pair on its own.

Run
    python match_products.py
    python match_products.py --threshold 0.85
    python match_products.py --data "<folder with clean/ and prices/>" --output "<results folder>"
"""

import argparse
import json
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

import pandas as pd

from matching_rules import (
    DATA_TEAM,
    RESULTS,
    SHOPS,
    VERSION,
    THRESHOLD,
    candidate_pairs,
    hybrid_decision,
    iphone_scope,
    load_specs,
    read_csv,
    text,
)


def parse_price(value):
    """Return positive integer minor units, or None for invalid prices."""
    value = text(value)

    # Reject locale-formatted values rather than guessing their meaning.
    if not re.fullmatch(r"\d+(?:\.\d{1,2})?", value):
        return None

    try:
        amount = Decimal(value)
        if not amount.is_finite() or amount <= 0:
            return None
        return int(amount * 100)
    except InvalidOperation:
        return None


def price_text(value):
    if value is None:
        return ""
    return f"{Decimal(value) / 100:.2f}"


def load_offers(shop, data_dir):
    specs = load_specs(shop, data_dir)

    files = sorted(
        (Path(data_dir) / "prices").glob(f"{shop}_prices_*.csv")
    )
    if not files:
        raise FileNotFoundError(f"No price files found for {shop}")

    price_file = files[-1]
    prices = read_csv(price_file)

    required = {"listing_id", "price", "currency"}
    missing = required - set(prices.columns)
    if missing:
        raise ValueError(
            f"{price_file.name}: missing columns {sorted(missing)}"
        )

    prices["listing_id"] = prices["listing_id"].map(text)
    if prices["listing_id"].eq("").any():
        raise ValueError(f"{price_file.name}: blank listing IDs")
    if prices["listing_id"].duplicated().any():
        raise ValueError(
            f"{price_file.name}: duplicate listing IDs; "
            "select one current offer per listing upstream"
        )

    price_lookup = prices.set_index("listing_id").to_dict("index")
    offers = []

    for row in specs.to_dict("records"):
        price_row = price_lookup.get(row["listing_id"], {})

        row["price_minor"] = parse_price(price_row.get("price", ""))
        row["currency"] = text(price_row.get("currency", "")).upper()
        row["price_source"] = price_file.name
        row["observed_at"] = text(price_row.get("observed_at", ""))

        # Missing prices do not prevent identity matching.
        offers.append(row)

    return offers


def model_probability(model, a, b):
    """The trained model's match probability, or blank when no model is saved."""
    if model is None:
        return ""
    import train_model

    probability, _, _ = train_model.score_pair(model, a["name"], b["name"], "phones")
    return f"{probability:.3f}"


def comparison_row(a, b, reason, probability=""):
    result = {
        "beymen_listing_id": a["listing_id"],
        "pozitif_listing_id": b["listing_id"],
        "model": a["model"],
        "storage_gb": a["storage_gb"],
        "colour": a["colour"],
        "beymen_name": a["name"],
        "pozitif_name": b["name"],
        "beymen_model_code": a["model_code"],
        "pozitif_model_code": b["model_code"],
        "beymen_price": price_text(a["price_minor"]),
        "pozitif_price": price_text(b["price_minor"]),
        "beymen_currency": a["currency"],
        "pozitif_currency": b["currency"],
        "beymen_url": a["url"],
        "pozitif_url": b["url"],
        "beymen_price_source": a["price_source"],
        "pozitif_price_source": b["price_source"],
        "beymen_observed_at": a["observed_at"],
        "pozitif_observed_at": b["observed_at"],
        "best_price": "",
        "best_price_shop": "",
        "price_difference": "",
        "price_status": "",
        "decision_method": "hybrid rules",
        "reason": reason,
        "ml_probability": probability,
        "algorithm_version": VERSION,
    }

    if a["price_minor"] is None or b["price_minor"] is None:
        result["price_status"] = "missing_or_invalid_price"
    elif not a["currency"] or a["currency"] != b["currency"]:
        result["price_status"] = "missing_or_different_currency"
    else:
        pa, pb = a["price_minor"], b["price_minor"]
        result["best_price"] = price_text(min(pa, pb))
        result["price_difference"] = price_text(abs(pa - pb))
        result["best_price_shop"] = (
            "tie" if pa == pb else "beymen" if pa < pb else "pozitif"
        )
        result["price_status"] = "comparable_recorded_prices"

    return result


def save_rows(rows, destination, columns):
    pd.DataFrame(rows, columns=columns).to_csv(
        destination, index=False, encoding="utf-8-sig"
    )


def main():
    parser = argparse.ArgumentParser(description="Match Beymen and Pozitif iPhones.")
    parser.add_argument("--max-pairs", type=int, default=100_000)
    parser.add_argument(
        "--threshold", type=float, default=THRESHOLD,
        help="Name-similarity threshold for the Hybrid rule (default %(default)s)",
    )
    parser.add_argument(
        "--data", type=Path, default=DATA_TEAM,
        help="Folder holding the data team's clean/ and prices/ folders",
    )
    parser.add_argument(
        "--output", type=Path, default=RESULTS,
        help="Folder for the result files",
    )
    parser.add_argument(
        "--no-model", action="store_true",
        help="Do not add the trained model's probability",
    )
    args = parser.parse_args()
    if not 0 < args.threshold <= 1:
        parser.error("--threshold must be greater than 0 and at most 1")

    model = None
    if not args.no_model:
        import train_model

        if train_model.MODEL_FILE.exists():
            model = train_model.load_model()

    offers = {shop: load_offers(shop, args.data) for shop in SHOPS}
    confirmed = []
    reviews = []
    matched_ids = {shop: set() for shop in SHOPS}
    candidate_count = 0
    different_count = 0

    for a, b in candidate_pairs(
        offers["beymen"],
        offers["pozitif"],
        max_pairs=args.max_pairs,
    ):
        candidate_count += 1
        decision, reason = hybrid_decision(a, b, args.threshold)

        if decision == "same":
            confirmed.append(
                comparison_row(a, b, reason, model_probability(model, a, b))
            )
            matched_ids["beymen"].add(a["listing_id"])
            matched_ids["pozitif"].add(b["listing_id"])
        elif decision == "review":
            reviews.append({
                "beymen_listing_id": a["listing_id"],
                "pozitif_listing_id": b["listing_id"],
                "beymen_name": a["name"],
                "pozitif_name": b["name"],
                "decision": decision,
                "decision_method": "hybrid rules",
                "reason": reason,
                "ml_probability": model_probability(model, a, b),
                "algorithm_version": VERSION,
            })
        else:
            different_count += 1

    unmatched = []
    for shop in SHOPS:
        for row in offers[shop]:
            if row["listing_id"] in matched_ids[shop]:
                continue
            eligible, reason = iphone_scope(row)
            unmatched.append({
                "shop": shop,
                "listing_id": row["listing_id"],
                "name": row["name"],
                "url": row["url"],
                "reason": (
                    "No confirmed cross-shop match"
                    if eligible else reason
                ),
            })

    for row in confirmed + reviews:
        row["ml_model_version"] = model["version"] if model else ""

    output = args.output
    output.mkdir(parents=True, exist_ok=True)

    match_columns = [
        "beymen_listing_id", "pozitif_listing_id",
        "model", "storage_gb", "colour",
        "beymen_name", "pozitif_name",
        "beymen_model_code", "pozitif_model_code",
        "beymen_price", "pozitif_price",
        "beymen_currency", "pozitif_currency",
        "beymen_url", "pozitif_url",
        "beymen_price_source", "pozitif_price_source",
        "beymen_observed_at", "pozitif_observed_at",
        "best_price", "best_price_shop", "price_difference",
        "price_status", "decision_method", "reason", "ml_probability", "ml_model_version",
        "algorithm_version",
    ]
    save_rows(
        confirmed, output / "product_matches.csv", match_columns
    )
    save_rows(
        reviews,
        output / "matching_reviews.csv",
        [
            "beymen_listing_id", "pozitif_listing_id",
            "beymen_name", "pozitif_name",
            "decision", "decision_method", "reason", "ml_probability", "ml_model_version",
            "algorithm_version",
        ],
    )
    save_rows(
        unmatched,
        output / "unmatched_listings.csv",
        ["shop", "listing_id", "name", "url", "reason"],
    )

    metadata = {
        "algorithm_version": VERSION,
        "algorithm": "hybrid",
        "threshold": args.threshold,
        "data_folder": str(args.data),
        "ml_model": model["version"] if model else "not used",
        "shops": list(SHOPS),
        "listings": {s: len(offers[s]) for s in SHOPS},
        "candidate_pairs": candidate_count,
        "confirmed_pairs": len(confirmed),
        "review_pairs": len(reviews),
        "different_pairs": different_count,
        "price_scope": (
            "Recorded item prices only; no shipping adjustment "
            "or availability guarantee"
        ),
    }
    (output / "matching_run.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )

    print(json.dumps(metadata, indent=2))
    print(f"\nResults saved in: {output}")


if __name__ == "__main__":
    main()
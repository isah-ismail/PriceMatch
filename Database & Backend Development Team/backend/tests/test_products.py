from datetime import date, timedelta
from decimal import Decimal

API = "/api/v1"
TODAY = date.today()


# ------------------------------------------------------------------ search


def test_search_returns_page_and_meta(client):
    r = client.get(f"{API}/products")
    assert r.status_code == 200
    body = r.json()
    assert body["meta"] == {
        "page": 1, "page_size": 20, "total_items": 5, "total_pages": 1, "has_next": False, "has_prev": False,
    }
    assert {i["name"] for i in body["items"]} == {
        "iPhone 17 Pro 256GB Kozmik Turuncu", "Galaxy A18 128GB Açık Mavi", "iPhone 17 Pro Kılıfı", "USB-C Kablo",
        "Kategorisiz Ürün",
    }


def test_search_text_matches_every_word_and_model(client):
    names = lambda r: [i["name"] for i in r.json()["items"]]  # noqa: E731
    assert names(client.get(f"{API}/products?q=iphone 17")) == ["iPhone 17 Pro 256GB Kozmik Turuncu", "iPhone 17 Pro Kılıfı"]
    assert names(client.get(f"{API}/products?q=turuncu iphone")) == ["iPhone 17 Pro 256GB Kozmik Turuncu"]
    assert names(client.get(f"{API}/products?q=MG8Q4TU")) == ["iPhone 17 Pro 256GB Kozmik Turuncu"]
    assert names(client.get(f"{API}/products?q=apple")) == ["iPhone 17 Pro 256GB Kozmik Turuncu", "USB-C Kablo"]
    assert names(client.get(f"{API}/products?q=nothing-here")) == []


def test_text_search_keeps_counts_and_match_tier_across_pages(client):
    page_one = client.get(f"{API}/products", params={"q": "iphone", "page_size": 1}).json()
    page_two = client.get(f"{API}/products", params={"q": "iphone", "page_size": 1, "page": 2}).json()
    overflow = client.get(f"{API}/products", params={"q": "iphone", "page_size": 1, "page": 3}).json()
    assert page_one["meta"]["total_items"] == page_two["meta"]["total_items"] == 2
    assert page_one["items"][0]["product_id"] != page_two["items"][0]["product_id"]
    assert overflow["items"] == []
    assert overflow["meta"]["total_items"] == 2
    assert overflow["meta"]["has_prev"] is True

    fallback = client.get(f"{API}/products", params={"q": "phone", "sort": "name_asc"}).json()
    assert [item["product_id"] for item in fallback["items"]] == [
        item["product_id"] for item in client.get(f"{API}/products", params={"q": "iphone", "sort": "name_asc"}).json()["items"]
    ]
    assert fallback["meta"]["total_items"] == 2

    empty = client.get(f"{API}/products", params={"q": "no-catalog-match"}).json()
    assert empty["items"] == []
    assert empty["meta"]["total_items"] == 0


def test_search_lowest_price_ignores_out_of_stock(client, ids):
    r = client.get(f"{API}/products?q=iphone 17 pro 256")
    item = r.json()["items"][0]
    assert item["product_id"] == ids["p_multi"]
    # Beymen (119999) is out of stock; Samsung (122679.38, stock unknown, seen 5 days ago) counts.
    assert Decimal(item["lowest_price"]) == Decimal("122679.38")
    assert item["price_date"] == (TODAY - timedelta(days=5)).isoformat()
    assert item["stock_status"] == "unknown"
    assert item["offer_count"] == 3 and item["retailer_count"] == 3
    assert item["brand"] == {"name": "Apple"}
    assert item["category"]["category_id"] == ids["c_iphone_pro"]
    assert item["image_url"] == "https://img/1.webp"


def test_search_stock_status_of_lowest_offer(client, ids):
    items = {i["product_id"]: i for i in client.get(f"{API}/products").json()["items"]}
    assert items[ids["p_single"]]["stock_status"] == "in_stock"
    assert items[ids["p_multi"]]["stock_status"] == "unknown"
    assert items[ids["p_no_offers"]]["stock_status"] is None


def test_search_keeps_products_without_category_brand_or_price(client, ids):
    items = {i["product_id"]: i for i in client.get(f"{API}/products").json()["items"]}
    bare = items[ids["p_bare"]]
    assert bare["category"] is None and bare["brand"] is None
    assert bare["lowest_price"] is None and bare["price_date"] is None and bare["stock_status"] is None
    assert bare["offer_count"] == 1 and bare["retailer_count"] == 1
    assert bare["image_url"] == "https://img/6.webp"  # falls back to the listing's image

    no_offers = items[ids["p_no_offers"]]
    assert no_offers["lowest_price"] is None and no_offers["offer_count"] == 0


def test_search_sort_price(client):
    prices = lambda sort: [i["lowest_price"] for i in client.get(f"{API}/products?sort={sort}").json()["items"]]  # noqa: E731
    assert prices("price_asc") == ["399.00", "17999.00", "122679.38", None, None]
    assert prices("price_desc") == ["122679.38", "17999.00", "399.00", None, None]
    assert [i["name"] for i in client.get(f"{API}/products?sort=name_asc").json()["items"]][0] == "Galaxy A18 128GB Açık Mavi"


def test_search_relevance_prefers_multi_store_then_short_name(client):
    names = [i["name"] for i in client.get(f"{API}/products?q=iphone").json()["items"]]
    assert names == ["iPhone 17 Pro 256GB Kozmik Turuncu", "iPhone 17 Pro Kılıfı"]


def test_search_filters(client, ids):
    def total(qs):
        return client.get(f"{API}/products?{qs}").json()["meta"]["total_items"]

    assert total(f"category_id={ids['c_iphone_pro']}") == 1
    assert total(f"category_id={ids['c_iphone']}") == 1
    assert total(f"category_id={ids['c_phones']}") == 2  # three levels deep
    assert total(f"category_id={ids['c_acc']}") == 2
    assert total("brand=apple") == 2
    assert total("brand=Samsung") == 1
    assert total("retailer_id=beymen") == 1
    assert total("retailer_id=samsung") == 2
    assert total("retailer_id=pozitifteknoloji") == 3
    assert total("min_price=1000&max_price=20000") == 1
    assert total("max_price=500") == 1
    assert total("in_stock=true") == 3
    assert total("in_stock=false") == 2  # no listings, or no confirmed in-stock listing


def test_search_by_retailer_uses_only_that_store(client, ids):
    item = client.get(f"{API}/products?q=iphone 17 pro 256&retailer_id=pozitifteknoloji").json()["items"][0]
    assert item["lowest_price"] == "125999.00" and item["stock_status"] == "in_stock"
    assert item["price_date"] == TODAY.isoformat()
    assert item["offer_count"] == 1 and item["retailer_count"] == 1

    beymen = client.get(f"{API}/products?retailer_id=beymen").json()["items"]
    assert [i["lowest_price"] for i in beymen] == [None]
    assert client.get(f"{API}/products?retailer_id=beymen&in_stock=true").json()["items"] == []
    assert client.get(f"{API}/products?retailer_id=samsung&max_price=20000").json()["meta"]["total_items"] == 1

    cheap = client.get(f"{API}/products?q=kablo&retailer_id=pozitifteknoloji").json()["items"][0]
    assert cheap["offer_count"] == 2 and cheap["retailer_count"] == 1 and cheap["lowest_price"] == "399.00"


def test_search_pagination(client):
    r1 = client.get(f"{API}/products?sort=name_asc&page=1&page_size=3").json()
    r2 = client.get(f"{API}/products?sort=name_asc&page=2&page_size=3").json()
    assert r1["meta"]["total_pages"] == 2 and r1["meta"]["has_next"] and not r1["meta"]["has_prev"]
    assert len(r1["items"]) == 3 and len(r2["items"]) == 2
    assert r2["meta"]["has_prev"] and not r2["meta"]["has_next"]
    assert not {i["product_id"] for i in r1["items"]} & {i["product_id"] for i in r2["items"]}
    r3 = client.get(f"{API}/products?page=9").json()
    assert r3["items"] == [] and r3["meta"]["has_prev"] is True


def test_search_page_size_is_capped(client):
    assert client.get(f"{API}/products?page_size=5000").json()["meta"]["page_size"] == 100


def test_search_validation_errors(client):
    for qs in ("page=0", "page_size=0", "min_price=-1", "sort=cheapest", "category_id=abc", "retailer_id="):
        r = client.get(f"{API}/products?{qs}")
        assert r.status_code == 422, qs
        err = r.json()["error"]
        assert err["code"] == "validation_error" and err["details"]

    r = client.get(f"{API}/products?min_price=10&max_price=5")
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "min_price"


# ----------------------------------------------------------------- detail


def test_product_detail_offers_sorted_and_lowest_flagged(client, ids):
    r = client.get(f"{API}/products/{ids['p_multi']}")
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "iPhone 17 Pro 256GB Kozmik Turuncu"
    assert body["model"] == "MG8Q4TU/A" and body["variant"] == "256 GB · Kozmik Turuncu"
    assert body["offer_count"] == 3 and body["retailer_count"] == 3
    assert Decimal(body["lowest_price"]) == Decimal("122679.38")
    assert body["stock_status"] == "unknown"
    assert body["price_date"] == (TODAY - timedelta(days=5)).isoformat()

    offers = body["offers"]
    assert [o["price"] for o in offers] == ["119999.00", "122679.38", "125999.00"]
    assert [o["retailer"]["name"] for o in offers] == ["Beymen", "Samsung", "Pozitif Teknoloji"]
    assert [o["retailer"]["retailer_id"] for o in offers] == ["beymen", "samsung", "pozitifteknoloji"]
    assert [o["is_lowest"] for o in offers] == [False, True, False]
    assert [o["stock_status"] for o in offers] == ["out_of_stock", "unknown", "in_stock"]
    assert offers[0]["in_stock"] is False and offers[1]["in_stock"] is None
    assert offers[0]["product_url"].startswith("https://www.beymen.com/")
    assert offers[0]["retailer_product_id"] == "1865304"
    assert offers[0]["listing_id"] == "BEYMEN-1865304" and offers[0]["offer_id"] == ids["l_beymen"]
    assert offers[0]["currency"] == "TRY" and offers[0]["last_updated"]


def test_offer_price_is_an_observation_with_a_date(client, ids):
    offers = {o["retailer"]["name"]: o for o in client.get(f"{API}/products/{ids['p_multi']}/offers").json()}
    samsung, pozitif = offers["Samsung"], offers["Pozitif Teknoloji"]
    assert samsung["price_date"] == (TODAY - timedelta(days=5)).isoformat()
    assert samsung["price_age_days"] == 5 and samsung["price_source"] == "recorded_sample"
    assert pozitif["price_age_days"] == 0 and pozitif["price_source"] == "shared_inflation"
    assert samsung["product_url"] is None
    assert pozitif["specs"]["model_code"] == "MG8Q4TU/A" and pozitif["specs"]["storage_gb"] == 256
    assert samsung["specs"]["model_code"] is None


def test_offer_without_recorded_price(client, ids):
    body = client.get(f"{API}/products/{ids['p_bare']}").json()
    assert body["category"] is None and body["brand"] is None and body["lowest_price"] is None
    offer = body["offers"][0]
    assert offer["price"] is None and offer["price_date"] is None and offer["price_age_days"] is None
    assert offer["stock_status"] == "unknown" and offer["is_lowest"] is False


def test_two_listings_of_the_same_retailer(client, ids):
    cheap = client.get(f"{API}/products/{ids['p_cheap']}").json()
    assert cheap["offer_count"] == 2 and cheap["retailer_count"] == 1
    assert [o["price"] for o in cheap["offers"]] == ["399.00", "449.00"]
    assert [o["is_lowest"] for o in cheap["offers"]] == [True, False]
    assert {o["product_url"] for o in cheap["offers"]} == {"https://www.pt.com.tr/usb-c"}
    assert cheap["offers"][0]["condition"] == "display" and cheap["offers"][0]["listing_id"] == "POZITIF-9"


def test_superseded_product_resolves_to_canonical(client, ids):
    assert ids["p_old"] not in {i["product_id"] for i in client.get(f"{API}/products").json()["items"]}
    body = client.get(f"{API}/products/{ids['p_old']}").json()
    assert body["product_id"] == ids["p_multi"] and body["offer_count"] == 3
    assert client.get(f"{API}/products/{ids['p_old']}/history").json()["product_id"] == ids["p_multi"]
    assert len(client.get(f"{API}/products/{ids['p_old']}/offers").json()) == 3


def test_product_detail_without_offers(client, ids):
    body = client.get(f"{API}/products/{ids['p_no_offers']}").json()
    assert body["offers"] == [] and body["lowest_price"] is None and body["brand"] is None


def test_product_not_found(client):
    r = client.get(f"{API}/products/999999")
    assert r.status_code == 404
    assert r.json() == {"error": {"code": "not_found", "message": "Product 999999 not found", "details": None}}


def test_product_id_must_be_positive_int(client):
    assert client.get(f"{API}/products/0").status_code == 422
    assert client.get(f"{API}/products/abc").status_code == 422


# ----------------------------------------------------------------- offers


def test_offers_endpoint(client, ids):
    r = client.get(f"{API}/products/{ids['p_multi']}/offers")
    assert r.status_code == 200
    assert [o["price"] for o in r.json()] == ["119999.00", "122679.38", "125999.00"]

    desc = client.get(f"{API}/products/{ids['p_multi']}/offers?sort=price_desc").json()
    assert [o["price"] for o in desc] == ["125999.00", "122679.38", "119999.00"]

    in_stock = client.get(f"{API}/products/{ids['p_multi']}/offers?in_stock_only=true").json()
    assert [o["retailer"]["name"] for o in in_stock] == ["Pozitif Teknoloji"]
    assert in_stock[0]["is_lowest"] is False

    assert client.get(f"{API}/products/{ids['p_no_offers']}/offers").json() == []
    assert client.get(f"{API}/products/424242/offers").status_code == 404


# ---------------------------------------------------------------- history


def test_history_default_window_and_ordering(client, ids):
    r = client.get(f"{API}/products/{ids['p_multi']}/history")
    assert r.status_code == 200
    body = r.json()
    assert body["product_id"] == ids["p_multi"] and body["days"] == 30
    by_offer = {s["offer_id"]: s for s in body["series"]}
    assert set(by_offer) == {ids["l_pozitif"], ids["l_beymen"], ids["l_samsung"]}
    pozitif = by_offer[ids["l_pozitif"]]
    assert pozitif["retailer"] == {"retailer_id": "pozitifteknoloji", "name": "Pozitif Teknoloji", "logo_url": None}
    assert [p["price"] for p in pozitif["points"]] == ["129999.00", "127999.00", "125999.00"]  # 100-day-old point excluded
    assert pozitif["points"][-1]["recorded_at"] == TODAY.isoformat()
    assert [p["price"] for p in by_offer[ids["l_beymen"]]["points"]] == ["119999.00"]
    samsung = by_offer[ids["l_samsung"]]["points"]
    assert samsung == [{"recorded_at": (TODAY - timedelta(days=5)).isoformat(), "price": "122679.38", "price_source": "recorded_sample"}]


def test_history_days_and_retailer_filters(client, ids):
    body = client.get(f"{API}/products/{ids['p_multi']}/history?days=365&retailer_id=pozitifteknoloji").json()
    assert len(body["series"]) == 1
    assert len(body["series"][0]["points"]) == 4

    assert client.get(f"{API}/products/{ids['p_multi']}/history?days=0").status_code == 422
    assert client.get(f"{API}/products/{ids['p_multi']}/history?days=400").status_code == 422
    assert client.get(f"{API}/products/{ids['p_no_offers']}/history").json()["series"] == []
    assert client.get(f"{API}/products/{ids['p_bare']}/history").json()["series"][0]["points"] == []
    assert client.get(f"{API}/products/424242/history").status_code == 404

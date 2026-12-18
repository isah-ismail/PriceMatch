from datetime import date, timedelta

API = "/api/v1/inflation"
TODAY = date.today()


def test_catalog_page_with_latest_prices(client, ids):
    r = client.get(f"{API}/catalog")
    assert r.status_code == 200
    body = r.json()
    assert body["meta"]["total_items"] == 4
    items = {i["raw_product_id"]: i for i in body["items"]}

    milk = items[10000000001]
    assert milk["retailer"] == {"retailer_id": "migros", "name": "Migros", "logo_url": None}
    assert milk["brand"] == "Sütaş" and milk["pack"] == {"qty": 1, "unit": "L"}
    assert milk["category"] == {"category_id": ids["c_food"], "name": "Food", "slug": "food"}
    assert milk["classification_status"] == "coicop_mapped" and milk["integration_status"] == "raw_only"
    assert milk["latest_price"] == {"price": "54.90", "price_date": TODAY.isoformat(), "price_age_days": 0}
    assert milk["product_id"] is None and milk["listing_id"] is None

    bread = items[10000000003]
    assert bread["category"] is None and bread["classification_status"] == "missing_coicop"
    assert bread["latest_price"] is None and bread["brand"] is None

    phone = items[80000000001]
    assert phone["integration_status"] == "core_linked"
    assert phone["product_id"] == ids["p_multi"] and phone["listing_id"] == ids["l_pozitif"]
    assert phone["raw_category"] == "08"


def test_catalog_filters(client, ids):
    def total(qs):
        return client.get(f"{API}/catalog?{qs}").json()["meta"]["total_items"]

    assert total(f"category_id={ids['c_groceries']}") == 2  # via sub-category Food
    assert total(f"category_id={ids['c_food']}") == 2
    assert total("retailer_id=a101") == 2
    assert total("raw_category=08") == 1
    assert total("brand=pınar") == 1
    assert total("integration_status=core_linked") == 1
    assert total("classification_status=missing_coicop") == 1
    assert total("q=süt 1") == 2
    assert total("q=nothing") == 0
    assert [i["raw_product_id"] for i in client.get(f"{API}/catalog?raw_category=01&page_size=2&page=2").json()["items"]] == [10000000001]
    assert client.get(f"{API}/catalog?raw_category=1").status_code == 422
    assert client.get(f"{API}/catalog?page=0").status_code == 422


def test_catalog_item_and_history(client):
    item = client.get(f"{API}/catalog/10000000002").json()
    assert item["product_name"] == "Pınar Süt 1 L"
    assert item["latest_price"]["price"] == "49.75" and item["latest_price"]["price_age_days"] == 2

    history = client.get(f"{API}/catalog/10000000001/history").json()
    assert history["raw_product_id"] == 10000000001 and history["days"] == 30
    assert [p["price"] for p in history["points"]] == ["52.50", "54.90"]  # 45-day-old point excluded
    assert history["points"][0]["recorded_at"] == (TODAY - timedelta(days=1)).isoformat()
    assert len(client.get(f"{API}/catalog/10000000001/history?days=90").json()["points"]) == 3
    assert client.get(f"{API}/catalog/10000000003/history").json()["points"] == []

    assert client.get(f"{API}/catalog/99999999999").status_code == 404
    assert client.get(f"{API}/catalog/99999999999/history").status_code == 404
    assert client.get(f"{API}/catalog/abc").status_code == 422


def test_raw_ids_are_not_products(authenticated_client, ids):
    client = authenticated_client
    assert client.get("/api/v1/products/10000000001").status_code == 404
    r = client.post("/api/v1/favorites", json={"user_id": ids["user"], "product_id": 10000000001})
    assert r.status_code == 404

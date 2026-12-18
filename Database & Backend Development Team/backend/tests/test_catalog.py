API = "/api/v1"


def test_categories_parents_first_with_subtree_counts(client, ids):
    r = client.get(f"{API}/categories")
    assert r.status_code == 200
    cats = {c["category_id"]: c for c in r.json()}
    assert cats[ids["c_phones"]]["parent_category_id"] is None
    assert cats[ids["c_phones"]]["slug"] == "telefon"
    assert cats[ids["c_iphone"]]["parent_category_id"] == ids["c_phones"]
    assert cats[ids["c_iphone_pro"]]["parent_category_id"] == ids["c_iphone"]
    assert cats[ids["c_iphone_pro"]]["product_count"] == 1
    assert cats[ids["c_iphone"]]["product_count"] == 1  # only via the sub-category
    assert cats[ids["c_phones"]]["product_count"] == 2  # all descendants
    assert cats[ids["c_acc"]]["product_count"] == 2
    assert r.json()[0]["parent_category_id"] is None


def test_brands_are_names_with_counts(client):
    # p6 (Apple) is superseded and not counted
    assert client.get(f"{API}/brands").json() == [
        {"name": "Apple", "product_count": 2},
        {"name": "Samsung", "product_count": 1},
    ]


def test_retailers(client):
    retailers = {r["name"]: r for r in client.get(f"{API}/retailers").json()}
    assert retailers["Pozitif Teknoloji"]["offer_count"] == 4
    assert retailers["Samsung"]["offer_count"] == 2
    assert retailers["Beymen"] == {
        "retailer_id": "beymen", "name": "Beymen", "website_url": "https://www.beymen.com", "offer_count": 1, "logo_url": None,
    }

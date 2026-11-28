API = "/api/v1/favorites"
USER = "browser-abc"


def test_favorites_flow(client, ids, clean_user_tables):
    assert client.get(f"{API}?user_key={USER}").json() == []

    r = client.post(API, json={"user_key": USER, "product_id": ids["p_multi"]})
    assert r.status_code == 201
    body = r.json()
    assert body["product"]["product_id"] == ids["p_multi"]
    assert body["product"]["lowest_price"] == "122679.38" and body["product"]["offer_count"] == 3
    assert body["created_at"]

    again = client.post(API, json={"user_key": USER, "product_id": ids["p_multi"]})
    assert again.status_code == 200 and again.json()["favorite_id"] == body["favorite_id"]

    client.post(API, json={"user_key": USER, "product_id": ids["p_no_offers"]})
    mine = client.get(f"{API}?user_key={USER}").json()
    assert [f["product"]["product_id"] for f in mine] == [ids["p_no_offers"], ids["p_multi"]]
    assert mine[0]["product"]["lowest_price"] is None
    assert client.get(f"{API}?user_key=someone-else").json() == []

    assert client.delete(f"{API}/{ids['p_multi']}?user_key={USER}").status_code == 204
    assert [f["product"]["product_id"] for f in client.get(f"{API}?user_key={USER}").json()] == [ids["p_no_offers"]]
    assert client.delete(f"{API}/{ids['p_multi']}?user_key={USER}").status_code == 404


def test_favorites_validation(client):
    assert client.get(API).status_code == 422
    assert client.post(API, json={"user_key": USER}).status_code == 422
    assert client.post(API, json={"user_key": "", "product_id": 1}).status_code == 422
    r = client.post(API, json={"user_key": USER, "product_id": 999999})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"

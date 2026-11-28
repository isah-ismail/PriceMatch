API = "/api/v1/alerts"
USER = "browser-abc"


def test_alerts_flow(client, ids, clean_user_tables):
    r = client.post(API, json={"user_key": USER, "product_id": ids["p_multi"], "target_price": "120000"})
    assert r.status_code == 201
    low = r.json()
    assert low["target_price"] == "120000.00" and low["is_active"] is True
    assert low["triggered"] is False  # lowest is 122679.38 (Beymen 119999 is out of stock)
    assert low["product"]["name"] == "iPhone 17 Pro 256GB Kozmik Turuncu"

    high = client.post(API, json={"user_key": USER, "product_id": ids["p_multi"], "target_price": "123000"}).json()
    assert high["triggered"] is True

    none = client.post(API, json={"user_key": USER, "product_id": ids["p_no_offers"], "target_price": "10"}).json()
    assert none["triggered"] is False and none["product"]["lowest_price"] is None

    mine = client.get(f"{API}?user_key={USER}").json()
    assert [a["alert_id"] for a in mine] == [none["alert_id"], high["alert_id"], low["alert_id"]]
    assert client.get(f"{API}?user_key=someone-else").json() == []

    paused = client.patch(f"{API}/{high['alert_id']}?user_key={USER}", json={"is_active": False}).json()
    assert paused["is_active"] is False and paused["triggered"] is False
    assert len(client.get(f"{API}?user_key={USER}&active_only=true").json()) == 2
    resumed = client.patch(f"{API}/{high['alert_id']}?user_key={USER}", json={"is_active": True}).json()
    assert resumed["triggered"] is True

    assert client.delete(f"{API}/{high['alert_id']}?user_key={USER}").status_code == 204
    assert client.delete(f"{API}/{high['alert_id']}?user_key={USER}").status_code == 404
    assert client.patch(f"{API}/{low['alert_id']}?user_key=someone-else", json={"is_active": False}).status_code == 404


def test_alerts_validation(client):
    assert client.get(API).status_code == 422
    assert client.post(API, json={"user_key": USER, "product_id": 1, "target_price": "0"}).status_code == 422
    assert client.post(API, json={"user_key": USER, "product_id": 1}).status_code == 422
    r = client.post(API, json={"user_key": USER, "product_id": 999999, "target_price": "5"})
    assert r.status_code == 404

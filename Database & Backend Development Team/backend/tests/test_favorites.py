import pytest

@pytest.fixture
def client(authenticated_client):
    return authenticated_client

API = "/api/v1/favorites"


def test_favorites_flow(client, ids, clean_user_tables):
    user = ids["user"]
    assert client.get(f"{API}?user_id={user}").json() == []

    r = client.post(API, json={"user_id": user, "product_id": ids["p_multi"]})
    assert r.status_code == 201
    body = r.json()
    assert body["product"]["product_id"] == ids["p_multi"]
    assert body["product"]["lowest_price"] == "122679.38" and body["product"]["offer_count"] == 3
    assert body["created_at"]

    again = client.post(API, json={"user_id": user, "product_id": ids["p_multi"]})
    assert again.status_code == 200 and again.json()["product"]["product_id"] == ids["p_multi"]

    client.post(API, json={"user_id": user, "product_id": ids["p_bare"]})
    mine = client.get(f"{API}?user_id={user}").json()
    assert {f["product"]["product_id"] for f in mine} == {ids["p_bare"], ids["p_multi"]}
    assert client.get(f"{API}?user_id={ids['other_user']}", headers=client.other_user_headers).json() == []

    assert client.delete(f"{API}/{ids['p_multi']}?user_id={user}").status_code == 204
    assert [f["product"]["product_id"] for f in client.get(f"{API}?user_id={user}").json()] == [ids["p_bare"]]
    assert client.delete(f"{API}/{ids['p_multi']}?user_id={user}").status_code == 404
    assert client.delete(f"{API}/{ids['p_bare']}?user_id={ids['other_user']}", headers=client.other_user_headers).status_code == 404


def test_favorite_of_superseded_product_is_stored_as_canonical(client, ids, clean_user_tables):
    user = ids["user"]
    r = client.post(API, json={"user_id": user, "product_id": ids["p_old"]})
    assert r.status_code == 201 and r.json()["product"]["product_id"] == ids["p_multi"]
    assert client.post(API, json={"user_id": user, "product_id": ids["p_multi"]}).status_code == 200
    assert client.delete(f"{API}/{ids['p_old']}?user_id={user}").status_code == 204
    assert client.get(f"{API}?user_id={user}").json() == []


def test_favorites_validation(client, ids):
    assert client.get(API).status_code == 422
    assert client.get(f"{API}?user_id=not-a-uuid").status_code == 422
    assert client.post(API, json={"user_id": ids["user"]}).status_code == 422
    assert client.post(API, json={"user_id": "browser-abc", "product_id": 1}).status_code == 422
    r = client.post(API, json={"user_id": ids["user"], "product_id": 999999})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"

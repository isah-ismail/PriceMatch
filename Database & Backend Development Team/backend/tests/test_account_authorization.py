def test_favorites_requires_authentication(
    authenticated_client, ids
):
    response = authenticated_client.get(
        "/api/v1/favorites",
        params={"user_id": ids["user"]},
        headers={"Authorization": ""}
    )
    assert response.status_code == 401


def test_favorites_rejects_other_user(
    authenticated_client, ids
):
    client = authenticated_client
    other = ids["other_user"]
    product = ids["p_multi"]

    assert client.get(
        "/api/v1/favorites",
        params={"user_id": other}
    ).status_code == 403

    assert client.post(
        "/api/v1/favorites",
        json={"user_id": other, "product_id": product}
    ).status_code == 403

    assert client.delete(
        f"/api/v1/favorites/{product}",
        params={"user_id": other}
    ).status_code == 403


def test_alerts_requires_authentication(
    authenticated_client, ids
):
    response = authenticated_client.get(
        "/api/v1/alerts",
        params={"user_id": ids["user"]},
        headers={"Authorization": ""}
    )
    assert response.status_code == 401


def test_alerts_rejects_other_user(
    authenticated_client, ids
):
    client = authenticated_client
    other = ids["other_user"]

    assert client.get(
        "/api/v1/alerts",
        params={"user_id": other}
    ).status_code == 403

    assert client.post(
        "/api/v1/alerts",
        json={
            "user_id": other,
            "product_id": ids["p_multi"],
            "target_price": "1000"
        }
    ).status_code == 403

    assert client.patch(
        "/api/v1/alerts/1",
        params={"user_id": other},
        json={"is_active": False}
    ).status_code == 403

    assert client.delete(
        "/api/v1/alerts/1",
        params={"user_id": other}
    ).status_code == 403

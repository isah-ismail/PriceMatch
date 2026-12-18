import pytest

@pytest.fixture
def client(authenticated_client):
    return authenticated_client

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AlertEvent

API = "/api/v1/alerts"
TODAY = date.today()


def test_alerts_flow(client, engine, ids, clean_user_tables):
    user = ids["user"]
    r = client.post(API, json={"user_id": user, "product_id": ids["p_multi"], "target_price": "120000"})
    assert r.status_code == 201
    low = r.json()
    assert low["target_price"] == "120000.00" and low["currency"] == "TRY" and low["is_active"] is True
    assert low["listing_id"] is None
    assert low["triggered"] is False  # lowest is 122679.38 (Beymen 119999 is out of stock)
    assert low["observed_price"] == "122679.38" and low["last_triggered_at"] is None
    assert low["product"]["name"] == "iPhone 17 Pro 256GB Kozmik Turuncu"

    high = client.post(API, json={"user_id": user, "product_id": ids["p_multi"], "target_price": "123000"}).json()
    assert high["triggered"] is True and high["last_triggered_at"] is not None

    none = client.post(API, json={"user_id": user, "product_id": ids["p_bare"], "target_price": "10"}).json()
    assert none["triggered"] is False and none["observed_price"] is None

    mine = client.get(f"{API}?user_id={user}").json()
    assert {a["alert_id"] for a in mine} == {none["alert_id"], high["alert_id"], low["alert_id"]}
    assert client.get(f"{API}?user_id={ids['other_user']}", headers=client.other_user_headers).json() == []

    paused = client.patch(f"{API}/{high['alert_id']}?user_id={user}", json={"is_active": False}).json()
    assert paused["is_active"] is False and paused["triggered"] is False
    assert len(client.get(f"{API}?user_id={user}&active_only=true").json()) == 2
    resumed = client.patch(f"{API}/{high['alert_id']}?user_id={user}", json={"is_active": True}).json()
    assert resumed["triggered"] is True

    assert client.delete(f"{API}/{high['alert_id']}?user_id={user}").status_code == 204
    assert client.delete(f"{API}/{high['alert_id']}?user_id={user}").status_code == 404
    assert client.patch(f"{API}/{low['alert_id']}?user_id={ids['other_user']}", json={"is_active": False}, headers=client.other_user_headers).status_code == 404


def test_triggered_alert_writes_one_event_per_price_date(client, engine, ids, clean_user_tables):
    user = ids["user"]
    alert = client.post(API, json={"user_id": user, "product_id": ids["p_multi"], "target_price": "123000"}).json()
    client.get(f"{API}?user_id={user}")
    client.get(f"{API}?user_id={user}")
    with Session(engine) as db:
        events = db.scalars(select(AlertEvent).where(AlertEvent.alert_id == alert["alert_id"])).all()
    assert len(events) == 1
    assert str(events[0].observed_price) == "122679.38"
    assert events[0].price_date == TODAY - timedelta(days=5)
    assert events[0].delivery_status == "pending" and events[0].delivered_at is None


def test_listing_alert_watches_one_offer(client, ids, clean_user_tables):
    user = ids["user"]
    body = {"user_id": user, "product_id": ids["p_multi"], "listing_id": ids["l_beymen"], "target_price": "120000"}
    r = client.post(API, json=body)
    assert r.status_code == 201
    alert = r.json()
    assert alert["listing_id"] == ids["l_beymen"]
    assert alert["observed_price"] == "119999.00" and alert["triggered"] is True

    wrong = client.post(API, json={**body, "product_id": ids["p_single"]})
    assert wrong.status_code == 422 and wrong.json()["error"]["details"][0]["field"] == "listing_id"


def test_alerts_validation(client, ids):
    user = ids["user"]
    assert client.get(API).status_code == 422
    assert client.post(API, json={"user_id": user, "product_id": 1, "target_price": "0"}).status_code == 422
    assert client.post(API, json={"user_id": user, "product_id": 1}).status_code == 422
    assert client.post(API, json={"user_id": "browser-abc", "product_id": 1, "target_price": "5"}).status_code == 422
    r = client.post(API, json={"user_id": user, "product_id": 999999, "target_price": "5"})
    assert r.status_code == 404

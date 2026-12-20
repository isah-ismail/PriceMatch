from datetime import date, timedelta

API = "/api/v1/financial"
TODAY = date.today()


def test_services_cheapest_first_unpriced_last(client):
    r = client.get(f"{API}/services")
    assert r.status_code == 200
    body = r.json()
    assert body["meta"]["total_items"] == 4
    assert [s["service_id"] for s in body["items"]] == [1, 3, 2, 4]
    free = body["items"][0]
    assert free["provider"] == {"retailer_id": "akbank", "name": "Akbank"}
    assert free["fee"]["amount"] == "0.00" and free["fee"]["is_zero_fee"] is True and free["fee"]["currency"] == "TRY"
    assert free["fee"]["observation_date"] == TODAY.isoformat() and free["fee"]["fee_age_days"] == 0
    assert free["card_role"] == "primary" and free["fee_period"] == "first_year" and free["fee_type"] == "annual_card_fee"

    unknown_currency = body["items"][1]
    assert unknown_currency["fee"]["currency"] is None and unknown_currency["fee"]["currency_source"] == "unknown"
    assert unknown_currency["quality_status"] == "needs_review" and unknown_currency["review_reason"] == "currency missing"

    no_fee = body["items"][3]
    assert no_fee["fee"] is None and no_fee["name"] == "Wings Kart Yıllık Ücret"

    assert [s["service_id"] for s in client.get(f"{API}/services?sort=fee_desc").json()["items"]] == [2, 3, 1, 4]


def test_services_filters(client):
    def total(qs):
        return client.get(f"{API}/services?{qs}").json()["meta"]["total_items"]

    assert total("retailer_id=akbank") == 2
    assert total("card_role=supplementary") == 1
    assert total("fee_period=first_year") == 2
    assert total("currency=try") == 2
    assert total("quality_status=clean") == 3
    assert total("max_fee=500") == 2
    assert total("q=bonus kart") == 2
    assert total("q=nothing") == 0
    assert client.get(f"{API}/services?page=0").status_code == 422
    assert client.get(f"{API}/services?sort=cheapest").status_code == 422


def test_service_detail_with_comparison_candidates(client):
    r = client.get(f"{API}/services/2")
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Bonus Kart Yıllık Üyelik Ücreti" and body["fee"]["amount"] == "850.00"
    assert body["fee"]["fee_age_days"] == 3
    cmp = body["comparisons"]
    assert [c["comparison_id"] for c in cmp] == [100, 101]  # passing checks first
    assert cmp[0]["other_service"]["service_id"] == 1 and cmp[0]["other_service"]["provider_name"] == "Akbank"
    assert cmp[0]["other_service"]["fee"] == {"amount": "0.00", "currency": "TRY", "observation_date": TODAY.isoformat()}
    assert cmp[0]["decision"] == "comparable_service" and cmp[0]["passes_basic_fee_checks"] is True
    assert cmp[0]["similarity"] == "0.8100"
    assert cmp[1]["other_service"]["service_id"] == 3 and cmp[1]["passes_basic_fee_checks"] is False
    assert cmp[1]["other_service"]["fee"]["currency"] is None

    assert client.get(f"{API}/services/999").status_code == 404
    assert client.get(f"{API}/services/abc").status_code == 422


def test_service_comparisons_endpoint_filters(client):
    both = client.get(f"{API}/services/2/comparisons").json()
    assert len(both) == 2
    assert [c["comparison_id"] for c in client.get(f"{API}/services/2/comparisons?passes_checks=true").json()] == [100]
    assert [c["comparison_id"] for c in client.get(f"{API}/services/2/comparisons?decision=different_service").json()] == [101]
    assert client.get(f"{API}/services/4/comparisons").json() == []
    assert client.get(f"{API}/services/999/comparisons").status_code == 404


def test_fee_history(client):
    body = client.get(f"{API}/services/2/history").json()
    assert body["service_id"] == 2 and body["days"] == 365
    assert [p["amount"] for p in body["points"]] == ["800.00", "850.00"]  # 500-day-old point excluded
    assert body["points"][-1]["recorded_at"] == (TODAY - timedelta(days=3)).isoformat()
    assert len(client.get(f"{API}/services/2/history?days=730").json()["points"]) == 3
    assert client.get(f"{API}/services/1/history").json()["points"][0]["is_zero_fee"] is True
    assert client.get(f"{API}/services/4/history").json()["points"] == []
    assert client.get(f"{API}/services/2/history?days=0").status_code == 422
    assert client.get(f"{API}/services/999/history").status_code == 404


def test_providers(client):
    assert client.get(f"{API}/providers").json() == [
        {"retailer_id": "akbank", "name": "Akbank", "service_count": 2},
        {"retailer_id": "denizbank", "name": "DenizBank", "service_count": 1},
        {"retailer_id": "garantibbva", "name": "Garanti BBVA", "service_count": 1},
    ]

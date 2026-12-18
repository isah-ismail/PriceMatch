from app.views import retailer_branding

API = "/api/v1"
LOGO = "https://example.com/test-beymen-logo.svg"


def test_retailer_logo_in_all_endpoints(client, engine, ids):
    with engine.begin() as conn:
        conn.execute(
            retailer_branding.insert().values(
                retailer_id="beymen",
                logo_url=LOGO,
            )
        )

    try:
        r = client.get(f"{API}/retailers")
        assert r.status_code == 200

        retailers = {
            x["retailer_id"]: x for x in r.json()
        }

        assert retailers["beymen"]["logo_url"] == LOGO
        assert retailers["samsung"]["logo_url"] is None

        pid = ids["p_multi"]

        r = client.get(f"{API}/products/{pid}/offers")
        assert r.status_code == 200

        offers = {
            x["retailer"]["retailer_id"]: x["retailer"]
            for x in r.json()
        }

        assert offers["beymen"]["logo_url"] == LOGO
        assert offers["samsung"]["logo_url"] is None

        r = client.get(f"{API}/products/{pid}")
        assert r.status_code == 200

        assert any(
            x["retailer"]["retailer_id"] == "beymen"
            and x["retailer"]["logo_url"] == LOGO
            for x in r.json()["offers"]
        )

        r = client.get(f"{API}/products/{pid}/history")
        assert r.status_code == 200

        assert any(
            x["retailer"]["retailer_id"] == "beymen"
            and x["retailer"]["logo_url"] == LOGO
            for x in r.json()["series"]
        )

    finally:
        with engine.begin() as conn:
            conn.execute(
                retailer_branding.delete().where(
                    retailer_branding.c.retailer_id == "beymen"
                )
            )

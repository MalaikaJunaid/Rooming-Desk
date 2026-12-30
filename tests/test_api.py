import asyncio

import httpx

from api.main import app


def test_api(monkeypatch, api_headers):
    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            monkeypatch.delenv("PUBLIC_DEMO", raising=False)
            assert (await client.get("/health")).json()["public_demo"]
            assert (await client.get("/demo")).status_code == 404
            row = dict(guest_name="Alpha", arrival="2027-01-12", nights=2)
            data = dict(agency=[row], hotel=[row])
            assert (await client.post("/reconcile", json=data)).status_code == 403
            monkeypatch.setenv("PUBLIC_DEMO", "false")
            assert (await client.post("/reconcile", json=data)).status_code == 401
            client.headers.update(api_headers)
            res = await client.post("/reconcile", json=data)
            assert res.status_code == 200 and res.json()["counts"]["Pending"] == 1
            assert (
                await client.post("/reconcile", json={"agency": [], "hotel": []})
            ).status_code == 200
            data["hotel"] *= 301
            assert (await client.post("/reconcile", json=data)).status_code == 422
            bad = await client.post("/reconcile", json={"agency": [{"guest_name": "PRIVATE"}]})
            assert bad.status_code == 422 and "PRIVATE" not in bad.text

    asyncio.run(check())

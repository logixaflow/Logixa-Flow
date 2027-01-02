from __future__ import annotations

from unittest.mock import MagicMock

from urllib.parse import urlparse

from fastapi.testclient import TestClient

from .. import models, security
from ..database import get_db
from ..llm.providers import CloudflareAIProvider, CohereProvider
from ..llm.router import LLMRouter
from ..main import app


def test_cloudflare_and_cohere_free_providers(monkeypatch):
    import requests

    calls = []

    class FakeResp:
        def __init__(self, data):
            self._data = data

        def raise_for_status(self):
            return None

        def json(self):
            return self._data

    def fake_post(url, json=None, headers=None, timeout=60):
        calls.append((url, json, headers))
        host = (urlparse(url).hostname or "").lower()
        if host == "api.cloudflare.com" or host.endswith(".cloudflare.com"):
            return FakeResp({"result": {"response": "cf ok"}})
        return FakeResp({"message": {"content": [{"text": "cohere ok"}]}})

    monkeypatch.setattr(requests, "post", fake_post)

    cf = CloudflareAIProvider(api_key="cf-token", account_id="acct-1")
    assert cf.is_available() is True
    assert cf.generate("hi") == "cf ok"
    assert "/accounts/acct-1/ai/run/@cf/meta/llama-3.1-8b-instruct" in calls[0][0]

    co = CohereProvider(model="command-r-plus", api_key="co-key")
    assert co.model == "command-a-03-2025"
    assert co.generate("hi") == "cohere ok"
    assert calls[1][0] == "https://api.cohere.com/v2/chat"
    assert calls[1][1]["model"] == "command-a-03-2025"


def test_router_fails_over_across_free_tier_providers(monkeypatch):
    for k in (
        "GEMINI_API_KEY",
        "OPENROUTER_API_KEY",
        "CLOUDFLARE_API_TOKEN",
        "CLOUDFLARE_ACCOUNT_ID",
        "GROQ_API_KEY",
        "COHERE_API_KEY",
    ):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("GEMINI_API_KEY", "g-key")
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf-tok")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acct-1")

    db = MagicMock()
    db.query().filter().first.return_value = models.AppSetting(key="writer_ai_model", value="free-auto")
    router = LLMRouter(db, role="admin")
    router.providers["gemini-free"].generate = MagicMock(side_effect=RuntimeError("429 quota"))
    router.providers["cloudflare-free"].generate = MagicMock(return_value="Clean freight answer")

    text, model = router.generate_with_provider("hello freight")
    assert text == "Clean freight answer"
    assert model == "@cf/meta/llama-3.1-8b-instruct"


def test_ai_usage_settings_and_cargo_endpoints(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_API_TOKEN", "cf-tok")
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID", "acct-1")

    fake_db = MagicMock()
    fake_db.query().filter().first.return_value = None
    app.dependency_overrides[get_db] = lambda: fake_db
    app.dependency_overrides[security.require_admin] = lambda: {"sub": "admin-1", "role": "admin"}

    try:
        client = TestClient(app)

        usage_res = client.get("/api/ai/usage")
        assert usage_res.status_code == 200
        usage_body = usage_res.json()
        assert usage_body["providers"]["cloudflare"]["configured"] is True
        assert usage_body["active_chains"]["chat_priority"] == [
            "gemini",
            "openrouter",
            "cloudflare",
            "groq",
            "cohere",
        ]

        bad_patch = client.patch("/api/settings/ai", json={"selected_model": "gpt-4o"})
        assert bad_patch.status_code == 422

        ok_patch = client.patch("/api/settings/ai", json={"selected_model": "cloudflare-free"})
        assert ok_patch.status_code == 200
        assert ok_patch.json()["selected_model"] == "cloudflare-free"

        inspect_res = client.post(
            "/api/cargo/damage-inspection",
            json={
                "tracking_number": "LGF-TEST-1",
                "declared_value_usd": 10000,
                "tamper_seal_flag": True,
                "reported_incident_notes": "Corner dent noticed",
            },
        )
        assert inspect_res.status_code == 200
        assert inspect_res.json()["claim_recommended"] is True

        route_res = client.post(
            "/api/cargo/route-optimize",
            json={"origin": "Yangon Port", "destination": "Mandalay", "vehicle_type": "container_hauler"},
        )
        assert route_res.status_code == 200
        assert len(route_res.json()) == 3

        track_res = client.get("/api/cargo/track/LGF-TEST-1")
        assert track_res.status_code == 200
        assert track_res.json()["tracking_number"] == "LGF-TEST-1"
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(security.require_admin, None)

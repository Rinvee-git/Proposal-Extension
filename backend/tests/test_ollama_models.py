import json
from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from fastapi import HTTPException

from app.core.config import settings
from app.models import AppSetting
from app.modules.ai import conversion_router, ollama, router
from app.modules.ai.service import Draft, HTTPProvider, provider


def test_installed_model_discovery(monkeypatch):
    monkeypatch.setattr(settings, "ollama_base_url", "http://ollama:11434/")
    original_client = httpx.Client

    def respond(request):
        assert str(request.url) == "http://ollama:11434/api/tags"
        return httpx.Response(
            200,
            json={
                "models": [
                    {"name": "qwen2.5:1.5b"},
                    {"name": "llama3.2:latest"},
                    {"name": "qwen2.5:1.5b"},
                ]
            },
        )

    monkeypatch.setattr(
        ollama.httpx,
        "Client",
        lambda **kwargs: original_client(**kwargs, transport=httpx.MockTransport(respond)),
    )
    assert ollama.installed_models() == (["llama3.2:latest", "qwen2.5:1.5b"], True)


@pytest.mark.parametrize("response", [httpx.Response(503), httpx.Response(200, json={})])
def test_discovery_failure_is_recoverable(monkeypatch, response):
    monkeypatch.setattr(settings, "ollama_base_url", "http://ollama:11434")
    original_client = httpx.Client
    monkeypatch.setattr(
        ollama.httpx,
        "Client",
        lambda **kwargs: original_client(
            **kwargs, transport=httpx.MockTransport(lambda request: response)
        ),
    )
    assert ollama.installed_models() == ([], False)


def test_selected_model_uses_saved_value_or_environment(monkeypatch):
    monkeypatch.setattr(settings, "ollama_model", "qwen2.5:1.5b")
    db = MagicMock()
    db.scalar.return_value = None
    assert ollama.selected_model(db) == "qwen2.5:1.5b"
    db.scalar.return_value = AppSetting(key="ollama_model", value={"model": "llama3.2:latest"})
    assert ollama.selected_model(db) == "llama3.2:latest"


@pytest.mark.parametrize(
    "available, models, status",
    [
        (False, [], 503),
        (True, ["qwen2.5:1.5b"], 400),
    ],
)
def test_model_change_rejects_unavailable_selection(monkeypatch, available, models, status):
    monkeypatch.setattr(router, "installed_models", lambda: (models, available))
    db = MagicMock()
    with pytest.raises(HTTPException) as error:
        router.update(router.SettingsPatch(ollama_model="missing:latest"), SimpleNamespace(), db)
    assert error.value.status_code == status
    db.commit.assert_not_called()
    db.add.assert_not_called()


def test_model_change_is_saved_and_audited(monkeypatch):
    monkeypatch.setattr(router, "installed_models", lambda: (["qwen2.5:1.5b"], True))
    monkeypatch.setattr(router, "settings_view", lambda db: "updated")
    audit = MagicMock()
    monkeypatch.setattr(router, "audit", audit)
    db = MagicMock()
    db.scalar.return_value = None
    user = SimpleNamespace(uuid="admin")
    assert router.update(router.SettingsPatch(ollama_model="qwen2.5:1.5b"), user, db) == "updated"
    saved = db.add.call_args.args[0]
    assert saved.key == "ollama_model"
    assert saved.value == {"model": "qwen2.5:1.5b"}
    audit.assert_called_once_with(db, user, "ollama.model_change", "settings", "admin")
    db.commit.assert_called_once()


def test_conversion_snapshots_selected_model(monkeypatch):
    monkeypatch.setattr(conversion_router, "configured_providers", lambda db: ["ollama"])
    monkeypatch.setattr(conversion_router, "selected_model", lambda db: "qwen2.5:1.5b")
    monkeypatch.setattr(
        conversion_router, "latest_source", lambda db, id: SimpleNamespace(uuid="doc")
    )
    monkeypatch.setattr(
        conversion_router, "extraction_for", lambda db, doc: SimpleNamespace(structure={})
    )
    monkeypatch.setattr(conversion_router, "audit", MagicMock())
    db = MagicMock()
    db.scalar.return_value = None
    job = conversion_router.enqueue(
        db, SimpleNamespace(id=1), SimpleNamespace(id=1), SimpleNamespace(uuid="template"), "ollama"
    )
    monkeypatch.setattr(settings, "ollama_model", "changed:latest")
    adapter = provider("ollama", model=job.params["ollama_model"])
    assert isinstance(adapter, HTTPProvider)
    assert adapter.model == "qwen2.5:1.5b"


def test_generation_uses_selected_model_after_default_changes(monkeypatch):
    def respond(request):
        assert json.loads(request.content)["model"] == "qwen2.5:1.5b"
        return httpx.Response(
            200, json={"message": {"content": json.dumps({"paragraphs": ["Draft"]})}}
        )

    monkeypatch.setattr(settings, "ollama_base_url", "http://ollama:11434")
    adapter = HTTPProvider("ollama", httpx.MockTransport(respond), model="qwen2.5:1.5b")
    monkeypatch.setattr(settings, "ollama_model", "changed:latest")
    result = adapter.generate_structured(system="Draft", prompt="Source", schema=Draft, timeout_s=5)
    assert result.paragraphs == ["Draft"]

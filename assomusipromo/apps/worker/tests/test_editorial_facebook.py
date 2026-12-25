import json
from datetime import UTC, datetime

import httpx
import pytest
from env.editorial import env
from worker import editorial_facebook as facebook
from worker.editorial_models import PublicationSnapshot

from support.http_clients import patch_http_send


def snapshot(**changes: object) -> PublicationSnapshot:
    values = {
        "draft_id": 7,
        "status": "publishing",
        "content": "Cours de chant à Pornichet. Contactez-nous !",
        "source_url": "https://example.test/source",
        "content_sha256": "a" * 64,
        "publication_started_at": datetime(2026, 12, 23, 14, 0, tzinfo=UTC),
    }
    values.update(changes)
    return PublicationSnapshot(**values)


@pytest.fixture
def credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(env, "facebook_page_id", "page-1")
    monkeypatch.setattr(env, "facebook_page_access_token", "test-token")
    monkeypatch.setattr(env, "facebook_graph_api_base_url", "https://graph.facebook.com/v27.0")


async def test_publish_uses_bearer_header_and_never_puts_token_in_url(
    monkeypatch: pytest.MonkeyPatch,
    credentials: None,
) -> None:
    captured: list[httpx.Request] = []

    async def send(_client: object, request: httpx.Request, *args: object, **kwargs: object) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"id": "post-123"}, request=request)

    patch_http_send(monkeypatch, send)
    result = await facebook.publish_facebook_post(snapshot())
    assert result.post_id == "post-123"
    request = captured[0]
    assert request.url.path == "/v27.0/page-1/feed"
    assert request.headers["authorization"] == "Bearer test-token"
    assert "test-token" not in str(request.url)
    assert json.loads(request.content)["message"] == snapshot().content


async def test_publish_photo_uses_photo_endpoint(monkeypatch: pytest.MonkeyPatch, credentials: None) -> None:
    captured: list[httpx.Request] = []

    async def send(_client: object, request: httpx.Request, *args: object, **kwargs: object) -> httpx.Response:
        captured.append(request)
        return httpx.Response(200, json={"post_id": "photo-123"}, request=request)

    patch_http_send(monkeypatch, send)
    result = await facebook.publish_facebook_post(snapshot(image_url="https://example.test/photo.jpg"))
    assert result.post_id == "photo-123"
    request = captured[0]
    assert request.url.path == "/v27.0/page-1/photos"
    payload = json.loads(request.content)
    assert payload["url"] == "https://example.test/photo.jpg"
    assert payload["caption"] == snapshot().content


async def test_reconciliation_finds_only_matching_recent_post(
    monkeypatch: pytest.MonkeyPatch,
    credentials: None,
) -> None:
    async def send(_client: object, request: httpx.Request, *args: object, **kwargs: object) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "id": "post-existing",
                        "message": snapshot().content,
                        "created_time": "2026-12-23T14:05:00+00:00",
                    }
                ]
            },
            request=request,
        )

    patch_http_send(monkeypatch, send)
    result = await facebook.reconcile_facebook_publication(snapshot())
    assert result is not None
    assert result.post_id == "post-existing"


async def test_missing_credentials_fail_before_http(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(env, "facebook_page_id", None)
    monkeypatch.setattr(env, "facebook_page_access_token", None)
    with pytest.raises(Exception, match="facebook_credentials_missing"):
        await facebook.publish_facebook_post(snapshot())

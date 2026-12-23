import httpx
import pytest
from worker.editorial_sources import SOURCE_URLS, TextExtractor, fetch_editorial_documents

from support.http_clients import patch_http_send


def test_html_text_extractor_removes_scripts_and_normalizes_whitespace() -> None:
    parser = TextExtractor()
    parser.feed("<html><style>hidden</style><body><h1>Cours de chant</h1><script>secret</script><p>À Pornichet</p></body></html>")
    assert parser.text() == "Cours de chant À Pornichet"


def test_source_allowlist_excludes_pricing_and_uses_https() -> None:
    assert len(SOURCE_URLS) == 6
    assert all(url.startswith("https://") for _, url in SOURCE_URLS)
    assert all("tarif" not in url for _, url in SOURCE_URLS)


async def test_fetch_documents_uses_only_allowlisted_sources(monkeypatch: pytest.MonkeyPatch) -> None:
    requested: list[str] = []

    async def send(_client: object, request: httpx.Request, *args: object, **kwargs: object) -> httpx.Response:
        requested.append(str(request.url))
        return httpx.Response(
            200,
            text="<html><body><h1>Actualité musicale</h1><script>ignored</script></body></html>",
            request=request,
        )

    patch_http_send(monkeypatch, send)
    documents = await fetch_editorial_documents()
    assert len(documents) == len(SOURCE_URLS)
    assert requested == [url for _, url in SOURCE_URLS]
    assert all(document.text == "Actualité musicale" for document in documents)

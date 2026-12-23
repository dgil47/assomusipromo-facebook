from __future__ import annotations

import asyncio
from datetime import timedelta
from html.parser import HTMLParser
from typing import TYPE_CHECKING, Literal

import mistralai.workflows as workflows
from worker.editorial_models import EditorialInputs, NewsSnapshot, SourceDocument

if TYPE_CHECKING:
    import httpx

with workflows.workflow.unsafe.imports_passed_through():
    from db import get_session_maker
    from db.models.editorial_draft import PostDraft
    from db.models.editorial_news import NewsItem
    from sqlalchemy import select
    from sqlmodel import col

Origin = Literal["assomusipromo", "ville_de_pornichet"]
SOURCE_URLS: tuple[tuple[Origin, str], ...] = (
    ("assomusipromo", "https://www.assomusipromo.fr/"),
    ("assomusipromo", "https://www.assomusipromo.fr/nos-professeurs"),
    ("assomusipromo", "https://www.assomusipromo.fr/infos-et-evenements"),
    ("assomusipromo", "https://www.assomusipromo.fr/l-association"),
    ("ville_de_pornichet", "https://ville-pornichet.fr/je-bouge/agenda-de-pornichet/"),
    ("ville_de_pornichet", "https://ville-pornichet.fr/je-bouge/grands-evenements/"),
)


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript", "svg"}:
            self.ignored_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript", "svg"} and self.ignored_depth:
            self.ignored_depth -= 1

    def handle_data(self, data: str) -> None:
        if not self.ignored_depth:
            self.parts.append(data)

    def text(self) -> str:
        return " ".join(" ".join(self.parts).split())[:12000]


@workflows.activity(
    name="assomusipromo-load-editorial-inputs",
    start_to_close_timeout=timedelta(seconds=15),
    retry_policy_max_attempts=3,
)
async def load_editorial_inputs() -> EditorialInputs:
    async with get_session_maker()() as session:
        news_result = await session.execute(select(NewsItem).order_by(col(NewsItem.created_at).desc()).limit(20))
        themes_result = await session.execute(select(col(PostDraft.theme)).order_by(col(PostDraft.created_at).desc()).limit(8))
        news = [
            NewsSnapshot(
                id=item.id,
                title=item.title,
                body=item.body,
                source_url=item.source_url,
                image_url=item.image_url,
                event_date=item.event_date,
            )
            for item in news_result.scalars().all()
            if item.id is not None
        ]
        return EditorialInputs(news=news, recent_themes=list(themes_result.scalars().all()))


async def _fetch_document(client: httpx.AsyncClient, origin: Origin, url: str) -> SourceDocument:
    response = await client.get(url)
    if response.status_code != 200:
        raise workflows.WorkflowError(
            f"source_http_{response.status_code}",
            non_retryable=response.status_code < 500,
        )
    parser = TextExtractor()
    parser.feed(response.text)
    text = parser.text()
    if not text:
        raise workflows.WorkflowError("source_empty", non_retryable=True)
    return SourceDocument(origin=origin, url=url, text=text)


@workflows.activity(
    name="assomusipromo-fetch-editorial-documents",
    start_to_close_timeout=timedelta(seconds=60),
    retry_policy_max_attempts=3,
)
async def fetch_editorial_documents() -> list[SourceDocument]:
    import httpx

    async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
        return list(
            await asyncio.gather(
                *(_fetch_document(client, origin, url) for origin, url in SOURCE_URLS)
            )
        )

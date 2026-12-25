from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class NewsSnapshot(BaseModel):
    id: int
    title: str
    body: str
    source_url: str | None = None
    image_url: str | None = None
    event_date: date | None = None


class SourceDocument(BaseModel):
    origin: Literal["assomusipromo", "ville_de_pornichet"]
    url: str
    text: str


class EditorialInputs(BaseModel):
    news: list[NewsSnapshot] = Field(default_factory=list)
    recent_themes: list[str] = Field(default_factory=list)


class DraftComposition(BaseModel):
    content: str = Field(min_length=1, max_length=10000)
    theme: str = Field(min_length=1, max_length=100)
    source_urls: list[str] = Field(min_length=1, max_length=5)
    image_url: str | None = None
    is_external_event: bool = False


class PrepareDraftInput(BaseModel):
    week_key: str | None = Field(default=None, pattern=r"^\d{4}-W\d{2}$")
    replace_existing: bool = False


class PrepareDraftOutput(BaseModel):
    draft_id: int
    week_key: str
    status: str
    content: str
    theme: str
    source_urls: list[str]
    image_url: str | None = None
    is_external_event: bool
    content_sha256: str


class SaveDraftInput(BaseModel):
    week_key: str
    composition: DraftComposition
    replace_existing: bool = False


class PublishDraftInput(BaseModel):
    draft_id: int = Field(gt=0)
    dry_run: bool = True
    expected_content_sha256: str = Field(min_length=64, max_length=64)


class PublishDraftOutput(BaseModel):
    draft_id: int
    status: str
    dry_run: bool
    facebook_post_id: str | None = None
    content: str


class PublicationSnapshot(BaseModel):
    draft_id: int
    status: str
    content: str
    image_url: str | None = None
    source_url: str | None = None
    content_sha256: str
    facebook_post_id: str | None = None
    publication_started_at: datetime | None = None


class MarkPublishedInput(BaseModel):
    draft_id: int = Field(gt=0)
    facebook_post_id: str = Field(min_length=1, max_length=128)


class FacebookPostRef(BaseModel):
    post_id: str = Field(min_length=1, max_length=128)

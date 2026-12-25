from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, Column, DateTime, String, Text
from sqlmodel import Field, SQLModel


class PostDraft(SQLModel, table=True):
    __tablename__ = "editorial_drafts"

    id: int | None = Field(default=None, primary_key=True)
    week_key: str = Field(sa_column=Column(String(32), unique=True, nullable=False))
    status: str = Field(default="pending", sa_column=Column(String(32), nullable=False))
    content: str = Field(sa_column=Column(Text, nullable=False))
    theme: str = Field(sa_column=Column(String(100), nullable=False))
    source_urls: list[str] = Field(default_factory=list, sa_column=Column(JSON, nullable=False))
    image_url: str | None = Field(default=None, sa_column=Column(String(2048), nullable=True))
    is_external_event: bool = Field(default=False, sa_column=Column(Boolean, nullable=False))
    content_sha256: str = Field(sa_column=Column(String(64), nullable=False))
    facebook_post_id: str | None = Field(default=None, sa_column=Column(String(128), unique=True, nullable=True))
    publication_started_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    approved_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    published_at: datetime | None = Field(default=None, sa_column=Column(DateTime(timezone=True), nullable=True))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )

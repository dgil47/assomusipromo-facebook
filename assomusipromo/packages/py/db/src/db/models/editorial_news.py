from datetime import UTC, date, datetime

from sqlalchemy import Column, Date, DateTime, String, Text
from sqlmodel import Field, SQLModel


class NewsItem(SQLModel, table=True):
    __tablename__ = "editorial_news"

    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(sa_column=Column(String(200), nullable=False))
    body: str = Field(sa_column=Column(Text, nullable=False))
    source_url: str | None = Field(default=None, sa_column=Column(String(2048), nullable=True))
    image_url: str | None = Field(default=None, sa_column=Column(String(2048), nullable=True))
    event_date: date | None = Field(default=None, sa_column=Column(Date, nullable=True))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )

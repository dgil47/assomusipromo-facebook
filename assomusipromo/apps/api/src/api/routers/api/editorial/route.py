from datetime import UTC, date, datetime
from typing import Any, TypeVar

from db import get_session_maker
from db.models.editorial_draft import PostDraft
from db.models.editorial_news import NewsItem
from fastapi import APIRouter, HTTPException
from mistralai.client.errors import MistralError
from api.editorial_workflows import start_deployment_workflow
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlmodel import col
from worker.editorial_models import (
    PrepareDraftInput,
    PrepareDraftOutput,
    PublishDraftInput,
    PublishDraftOutput,
)
from worker.editorial_text import content_sha256, validate_public_text
from worker.workflows.prepare_draft import PrepareDraftWorkflow
from worker.workflows.publish_draft import PublishDraftWorkflow

router = APIRouter(tags=["editorial"])
ModelT = TypeVar("ModelT", bound=BaseModel)


class NewsCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=10000)
    source_url: str | None = Field(default=None, max_length=2048, pattern=r"^https://")
    image_url: str | None = Field(default=None, max_length=2048, pattern=r"^https://")
    event_date: date | None = None

    @field_validator("title", "body")
    @classmethod
    def reject_pricing(cls, value: str) -> str:
        validate_public_text(value)
        return value


class NewsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    body: str
    source_url: str | None = None
    image_url: str | None = None
    event_date: date | None = None
    created_at: datetime


class DraftRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    week_key: str
    status: str
    content: str
    theme: str
    source_urls: list[str]
    image_url: str | None = None
    is_external_event: bool
    content_sha256: str
    facebook_post_id: str | None = None
    approved_at: datetime | None = None
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class DraftUpdate(BaseModel):
    content: str = Field(min_length=1, max_length=10000)
    theme: str = Field(min_length=1, max_length=100)
    image_url: str | None = Field(default=None, max_length=2048, pattern=r"^https://")

    @field_validator("content", "theme")
    @classmethod
    def reject_pricing(cls, value: str) -> str:
        validate_public_text(value)
        return value


class GenerateRequest(BaseModel):
    replace_existing: bool = False


class ApprovalRequest(BaseModel):
    dry_run: bool = True


def _result(model: type[ModelT], value: Any) -> ModelT:
    return value if isinstance(value, model) else model.model_validate(value)


async def _draft(session: Any, draft_id: int) -> PostDraft:
    result = await session.execute(select(PostDraft).where(col(PostDraft.id) == draft_id))
    draft = result.scalar_one_or_none()
    if draft is None:
        raise HTTPException(status_code=404, detail="Brouillon introuvable.")
    return draft


@router.get("/news", operation_id="list_editorial_news")
async def list_news() -> list[NewsRead]:
    async with get_session_maker()() as session:
        result = await session.execute(select(NewsItem).order_by(col(NewsItem.created_at).desc()).limit(50))
        return [NewsRead.model_validate(item) for item in result.scalars().all()]


@router.post("/news", operation_id="create_editorial_news", status_code=201)
async def create_news(input: NewsCreate) -> NewsRead:
    async with get_session_maker()() as session:
        item = NewsItem(**input.model_dump())
        session.add(item)
        await session.commit()
        await session.refresh(item)
        return NewsRead.model_validate(item)


@router.get("/drafts", operation_id="list_editorial_drafts")
async def list_drafts() -> list[DraftRead]:
    async with get_session_maker()() as session:
        result = await session.execute(select(PostDraft).order_by(col(PostDraft.created_at).desc()).limit(50))
        return [DraftRead.model_validate(item) for item in result.scalars().all()]


@router.post("/drafts/generate", operation_id="generate_editorial_draft")
async def generate_draft(input: GenerateRequest) -> PrepareDraftOutput:
    run = await start_deployment_workflow(
        PrepareDraftWorkflow,
        PrepareDraftInput(replace_existing=input.replace_existing),
        wait_for_result=True,
        timeout_seconds=120,
    )
    return _result(PrepareDraftOutput, run.result)


@router.patch("/drafts/{draft_id}", operation_id="update_editorial_draft")
async def update_draft(draft_id: int, input: DraftUpdate) -> DraftRead:
    async with get_session_maker()() as session:
        draft = await _draft(session, draft_id)
        if draft.status not in {"pending", "rejected", "approved"}:
            raise HTTPException(status_code=409, detail="Ce brouillon ne peut plus être modifié.")
        draft.content = input.content
        draft.theme = input.theme
        draft.image_url = input.image_url
        draft.content_sha256 = content_sha256(input.content)
        draft.status = "pending"
        draft.approved_at = None
        draft.publication_started_at = None
        draft.updated_at = datetime.now(UTC)
        await session.commit()
        await session.refresh(draft)
        return DraftRead.model_validate(draft)


@router.post("/drafts/{draft_id}/reject", operation_id="reject_editorial_draft")
async def reject_draft(draft_id: int) -> DraftRead:
    async with get_session_maker()() as session:
        draft = await _draft(session, draft_id)
        if draft.status in {"publishing", "published"}:
            raise HTTPException(status_code=409, detail="Ce brouillon ne peut plus être rejeté.")
        draft.status = "rejected"
        draft.updated_at = datetime.now(UTC)
        await session.commit()
        await session.refresh(draft)
        return DraftRead.model_validate(draft)


@router.post("/drafts/{draft_id}/approve", operation_id="approve_editorial_draft")
async def approve_draft(draft_id: int, input: ApprovalRequest) -> PublishDraftOutput:
    async with get_session_maker()() as session:
        draft = await _draft(session, draft_id)
        if draft.status == "published":
            return PublishDraftOutput(
                draft_id=draft_id,
                status="published",
                dry_run=input.dry_run,
                facebook_post_id=draft.facebook_post_id,
                content=draft.content,
            )
        validate_public_text(draft.content)
        digest = content_sha256(draft.content)
        if draft.status == "publishing" and draft.content_sha256 != digest:
            raise HTTPException(status_code=409, detail="Le contenu a changé pendant la publication.")
        if draft.status != "publishing":
            draft.status = "approved"
            draft.content_sha256 = digest
            draft.approved_at = datetime.now(UTC)
            draft.updated_at = datetime.now(UTC)
            await session.commit()
    try:
        run = await start_deployment_workflow(
            PublishDraftWorkflow,
            PublishDraftInput(
                draft_id=draft_id,
                dry_run=input.dry_run,
                expected_content_sha256=digest,
            ),
            wait_for_result=True,
            timeout_seconds=90,
        )
    except MistralError as error:
        raise HTTPException(
            status_code=502,
            detail="La publication n'a pas abouti. Vérifiez l'état du brouillon avant de réessayer.",
        ) from error
    return _result(PublishDraftOutput, run.result)

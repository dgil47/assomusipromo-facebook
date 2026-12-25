from datetime import UTC, datetime, timedelta

import mistralai.workflows as workflows
from worker.editorial_models import (
    MarkPublishedInput,
    PrepareDraftOutput,
    PublicationSnapshot,
    PublishDraftInput,
    SaveDraftInput,
)
from worker.editorial_text import content_sha256

with workflows.workflow.unsafe.imports_passed_through():
    from db import get_session_maker
    from db.models.editorial_draft import PostDraft
    from sqlalchemy import select, update
    from sqlmodel import col


def _draft_id(draft: PostDraft) -> int:
    if draft.id is None:
        raise workflows.WorkflowError("draft_id_missing", non_retryable=True)
    return draft.id


def _output(draft: PostDraft) -> PrepareDraftOutput:
    return PrepareDraftOutput(
        draft_id=_draft_id(draft),
        week_key=draft.week_key,
        status=draft.status,
        content=draft.content,
        theme=draft.theme,
        source_urls=draft.source_urls,
        image_url=draft.image_url,
        is_external_event=draft.is_external_event,
        content_sha256=draft.content_sha256,
    )


def _snapshot(draft: PostDraft) -> PublicationSnapshot:
    return PublicationSnapshot(
        draft_id=_draft_id(draft),
        status=draft.status,
        content=draft.content,
        image_url=draft.image_url,
        source_url=draft.source_urls[0] if draft.source_urls else None,
        content_sha256=draft.content_sha256,
        facebook_post_id=draft.facebook_post_id,
        publication_started_at=draft.publication_started_at,
    )


def _verify_hash(draft: PostDraft, input: PublishDraftInput) -> None:
    if (
        draft.content_sha256 != input.expected_content_sha256
        or content_sha256(draft.content) != input.expected_content_sha256
    ):
        raise workflows.WorkflowError("draft_content_changed", non_retryable=True)


@workflows.activity(
    name="assomusipromo-save-draft",
    start_to_close_timeout=timedelta(seconds=15),
    retry_policy_max_attempts=1,
)
async def save_draft(input: SaveDraftInput) -> PrepareDraftOutput:
    async with get_session_maker()() as session:
        result = await session.execute(select(PostDraft).where(col(PostDraft.week_key) == input.week_key))
        draft = result.scalar_one_or_none()
        if draft is not None:
            if not input.replace_existing or draft.status in {"approved", "publishing", "published"}:
                return _output(draft)
            draft.status = "pending"
            draft.content = input.composition.content
            draft.theme = input.composition.theme
            draft.source_urls = input.composition.source_urls
            draft.image_url = input.composition.image_url
            draft.is_external_event = input.composition.is_external_event
            draft.content_sha256 = content_sha256(input.composition.content)
            draft.updated_at = datetime.now(UTC)
        else:
            draft = PostDraft(
                week_key=input.week_key,
                content=input.composition.content,
                theme=input.composition.theme,
                source_urls=input.composition.source_urls,
                image_url=input.composition.image_url,
                is_external_event=input.composition.is_external_event,
                content_sha256=content_sha256(input.composition.content),
            )
            session.add(draft)
        await session.commit()
        await session.refresh(draft)
        return _output(draft)


@workflows.activity(
    name="assomusipromo-load-publication-snapshot",
    start_to_close_timeout=timedelta(seconds=15),
    retry_policy_max_attempts=3,
)
async def load_publication_snapshot(input: PublishDraftInput) -> PublicationSnapshot:
    async with get_session_maker()() as session:
        result = await session.execute(select(PostDraft).where(col(PostDraft.id) == input.draft_id))
        draft = result.scalar_one_or_none()
        if draft is None:
            raise workflows.WorkflowError("draft_not_found", non_retryable=True)
        _verify_hash(draft, input)
        if draft.status not in {"approved", "publishing", "published"}:
            raise workflows.WorkflowError("draft_not_approved", non_retryable=True)
        return _snapshot(draft)


@workflows.activity(
    name="assomusipromo-mark-publishing",
    start_to_close_timeout=timedelta(seconds=15),
    retry_policy_max_attempts=1,
)
async def mark_publishing(input: PublishDraftInput) -> PublicationSnapshot:
    async with get_session_maker()() as session:
        result = await session.execute(select(PostDraft).where(col(PostDraft.id) == input.draft_id))
        draft = result.scalar_one_or_none()
        if draft is None:
            raise workflows.WorkflowError("draft_not_found", non_retryable=True)
        _verify_hash(draft, input)
        started_at = datetime.now(UTC)
        updated = await session.execute(
            update(PostDraft)
            .where(
                col(PostDraft.id) == input.draft_id,
                col(PostDraft.status) == "approved",
                col(PostDraft.content_sha256) == input.expected_content_sha256,
            )
            .values(status="publishing", publication_started_at=started_at, updated_at=started_at)
        )
        if getattr(updated, "rowcount", 0) != 1:
            raise workflows.WorkflowError("draft_state_changed", non_retryable=True)
        await session.commit()
        return PublicationSnapshot(
            draft_id=_draft_id(draft),
            status="publishing",
            content=draft.content,
            image_url=draft.image_url,
            source_url=draft.source_urls[0] if draft.source_urls else None,
            content_sha256=draft.content_sha256,
            publication_started_at=started_at,
        )


@workflows.activity(
    name="assomusipromo-mark-published",
    start_to_close_timeout=timedelta(seconds=15),
    retry_policy_max_attempts=1,
)
async def mark_published(input: MarkPublishedInput) -> None:
    async with get_session_maker()() as session:
        now = datetime.now(UTC)
        result = await session.execute(
            update(PostDraft)
            .where(col(PostDraft.id) == input.draft_id, col(PostDraft.status) == "publishing")
            .values(
                status="published",
                facebook_post_id=input.facebook_post_id,
                published_at=now,
                updated_at=now,
            )
        )
        if getattr(result, "rowcount", 0) != 1:
            raise workflows.WorkflowError("draft_state_changed", non_retryable=True)
        await session.commit()

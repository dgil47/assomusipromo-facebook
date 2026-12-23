import asyncio
from datetime import timedelta
from typing import Any

import mistralai.workflows as workflows
from mistralai.workflows.testing import create_test_worker
from worker.editorial_models import (
    DraftComposition,
    EditorialInputs,
    PrepareDraftInput,
    PrepareDraftOutput,
    PublicationSnapshot,
    PublishDraftInput,
    SaveDraftInput,
    SourceDocument,
)
from worker.editorial_text import content_sha256
from worker.workflows.prepare_draft import PrepareDraftWorkflow
from worker.workflows.publish_draft import PublishDraftWorkflow


@workflows.activity(name="assomusipromo-fetch-editorial-documents")
async def fake_documents() -> list[SourceDocument]:
    return [SourceDocument(origin="assomusipromo", url="https://example.test/source", text="Cours de chant")]


@workflows.activity(name="assomusipromo-load-editorial-inputs")
async def fake_inputs() -> EditorialInputs:
    return EditorialInputs()


@workflows.activity(name="assomusipromo-compose-draft")
async def fake_compose(documents: list[SourceDocument], inputs: EditorialInputs) -> DraftComposition:
    return DraftComposition(
        content="Cours de chant à Pornichet. Contactez-nous !",
        theme="Chant",
        source_urls=["https://example.test/source"],
    )


@workflows.activity(name="assomusipromo-save-draft")
async def fake_save(input: SaveDraftInput) -> PrepareDraftOutput:
    return PrepareDraftOutput(
        draft_id=1,
        week_key=input.week_key,
        status="pending",
        content=input.composition.content,
        theme=input.composition.theme,
        source_urls=input.composition.source_urls,
        image_url=input.composition.image_url,
        is_external_event=input.composition.is_external_event,
        content_sha256=content_sha256(input.composition.content),
    )


@workflows.activity(name="assomusipromo-load-publication-snapshot")
async def fake_load(input: PublishDraftInput) -> PublicationSnapshot:
    return PublicationSnapshot(
        draft_id=input.draft_id,
        status="approved",
        content="Cours de chant à Pornichet. Contactez-nous !",
        content_sha256=input.expected_content_sha256,
    )


@workflows.activity(name="assomusipromo-mark-publishing")
async def fake_mark_publishing(input: object) -> None:
    raise AssertionError("dry_run must not mark publishing")


@workflows.activity(name="assomusipromo-publish-facebook-post")
async def fake_publish(input: object) -> None:
    raise AssertionError("dry_run must not publish")


@workflows.activity(name="assomusipromo-reconcile-facebook-post")
async def fake_reconcile(input: object) -> None:
    raise AssertionError("dry_run must not reconcile")


@workflows.activity(name="assomusipromo-mark-published")
async def fake_mark_published(input: object) -> None:
    raise AssertionError("dry_run must not mark published")


async def test_prepare_workflow_runs_in_test_worker(temporal_env: Any) -> None:
    async with create_test_worker(
        temporal_env,
        workflows=[PrepareDraftWorkflow],
        activities=[fake_documents, fake_inputs, fake_compose, fake_save],
    ):
        handle = await temporal_env.client.start_workflow(
            "assomusipromo_prepare_draft",
            PrepareDraftInput(week_key="2026-W52").model_dump(mode="json"),
            id="test-prepare-editorial",
            task_queue="test-task-queue",
            execution_timeout=timedelta(seconds=10),
        )
        result = await asyncio.wait_for(handle.result(), timeout=15)
        assert result["draft_id"] == 1
        assert result["week_key"] == "2026-W52"
        assert result["status"] == "pending"


async def test_publish_dry_run_runs_in_test_worker_without_side_effects(temporal_env: Any) -> None:
    digest = content_sha256("Cours de chant à Pornichet. Contactez-nous !")
    async with create_test_worker(
        temporal_env,
        workflows=[PublishDraftWorkflow],
        activities=[
            fake_load,
            fake_mark_publishing,
            fake_publish,
            fake_reconcile,
            fake_mark_published,
        ],
    ):
        handle = await temporal_env.client.start_workflow(
            "assomusipromo_publish_draft",
            PublishDraftInput(draft_id=1, dry_run=True, expected_content_sha256=digest).model_dump(mode="json"),
            id="test-publish-editorial-dry-run",
            task_queue="test-task-queue",
            execution_timeout=timedelta(seconds=10),
        )
        result = await asyncio.wait_for(handle.result(), timeout=15)
        assert result["dry_run"] is True
        assert result["status"] == "approved"
        assert result["facebook_post_id"] is None

from datetime import UTC, datetime

import mistralai.workflows as workflows
import pytest
from worker.editorial_models import (
    DraftComposition,
    EditorialInputs,
    FacebookPostRef,
    PrepareDraftInput,
    PrepareDraftOutput,
    PublicationSnapshot,
    PublishDraftInput,
    SourceDocument,
)
from worker.editorial_text import content_sha256
from worker.workflows import prepare_draft as prepare_module
from worker.workflows import publish_draft as publish_module


def composition(content: str = "Cours de chant. Contactez-nous !") -> DraftComposition:
    return DraftComposition(
        content=content,
        theme="Chant",
        source_urls=["https://example.test/source"],
    )


def publication(status: str) -> PublicationSnapshot:
    return PublicationSnapshot(
        draft_id=4,
        status=status,
        content="Cours de chant. Contactez-nous !",
        content_sha256=content_sha256("Cours de chant. Contactez-nous !"),
        publication_started_at=datetime(2026, 12, 23, 14, 0, tzinfo=UTC),
    )


async def test_prepare_workflow_saves_validated_composition(monkeypatch: pytest.MonkeyPatch) -> None:
    async def documents() -> list[SourceDocument]:
        return [SourceDocument(origin="assomusipromo", url="https://example.test/source", text="Cours de chant")]

    async def inputs() -> EditorialInputs:
        return EditorialInputs()

    async def compose(documents: list[SourceDocument], editorial_inputs: EditorialInputs) -> DraftComposition:
        return composition()

    async def save(input: object) -> PrepareDraftOutput:
        return PrepareDraftOutput(
            draft_id=1,
            week_key="2026-W52",
            status="pending",
            content=composition().content,
            theme="Chant",
            source_urls=["https://example.test/source"],
            is_external_event=False,
            content_sha256=content_sha256(composition().content),
        )

    monkeypatch.setattr(prepare_module, "fetch_editorial_documents", documents)
    monkeypatch.setattr(prepare_module, "load_editorial_inputs", inputs)
    monkeypatch.setattr(prepare_module, "compose_draft", compose)
    monkeypatch.setattr(prepare_module, "save_draft", save)
    result = await prepare_module.PrepareDraftWorkflow().run(PrepareDraftInput(week_key="2026-W52"))
    assert result["draft_id"] == 1
    assert result["week_key"] == "2026-W52"


async def test_prepare_workflow_blocks_pricing(monkeypatch: pytest.MonkeyPatch) -> None:
    async def documents() -> list[SourceDocument]:
        return [SourceDocument(origin="assomusipromo", url="https://example.test/source", text="Cours")]

    async def inputs() -> EditorialInputs:
        return EditorialInputs()

    async def compose(documents: list[SourceDocument], editorial_inputs: EditorialInputs) -> DraftComposition:
        return composition("Cours à 20 €. Contactez-nous !")

    monkeypatch.setattr(prepare_module, "fetch_editorial_documents", documents)
    monkeypatch.setattr(prepare_module, "load_editorial_inputs", inputs)
    monkeypatch.setattr(prepare_module, "compose_draft", compose)
    with pytest.raises(workflows.WorkflowError, match="tarifs"):
        await prepare_module.PrepareDraftWorkflow().run(PrepareDraftInput(week_key="2026-W52"))


async def test_dry_run_never_marks_or_publishes(monkeypatch: pytest.MonkeyPatch) -> None:
    async def load(input: PublishDraftInput) -> PublicationSnapshot:
        return publication("approved")

    async def forbidden(input: object) -> None:
        raise AssertionError("No side effect expected")

    monkeypatch.setattr(publish_module, "load_publication_snapshot", load)
    monkeypatch.setattr(publish_module, "mark_publishing", forbidden)
    monkeypatch.setattr(publish_module, "publish_facebook_post", forbidden)
    result = await publish_module.PublishDraftWorkflow().run(
        PublishDraftInput(draft_id=4, dry_run=True, expected_content_sha256=publication("approved").content_sha256)
    )
    assert result["dry_run"] is True
    assert result["status"] == "approved"


async def test_publishing_reconciles_existing_post(monkeypatch: pytest.MonkeyPatch) -> None:
    marked: list[str] = []

    async def load(input: PublishDraftInput) -> PublicationSnapshot:
        return publication("publishing")

    async def reconcile(snapshot: PublicationSnapshot) -> FacebookPostRef:
        return FacebookPostRef(post_id="post-existing")

    async def mark(input: object) -> None:
        marked.append("published")

    monkeypatch.setattr(publish_module, "load_publication_snapshot", load)
    monkeypatch.setattr(publish_module, "reconcile_facebook_publication", reconcile)
    monkeypatch.setattr(publish_module, "mark_published", mark)
    result = await publish_module.PublishDraftWorkflow().run(
        PublishDraftInput(draft_id=4, dry_run=False, expected_content_sha256=publication("publishing").content_sha256)
    )
    assert result["status"] == "published"
    assert result["facebook_post_id"] == "post-existing"
    assert marked == ["published"]


async def test_unknown_publication_outcome_stops_instead_of_duplicating(monkeypatch: pytest.MonkeyPatch) -> None:
    async def load(input: PublishDraftInput) -> PublicationSnapshot:
        return publication("publishing")

    async def reconcile(snapshot: PublicationSnapshot) -> None:
        return None

    monkeypatch.setattr(publish_module, "load_publication_snapshot", load)
    monkeypatch.setattr(publish_module, "reconcile_facebook_publication", reconcile)
    with pytest.raises(workflows.WorkflowError, match="publication_outcome_unknown"):
        await publish_module.PublishDraftWorkflow().run(
            PublishDraftInput(draft_id=4, dry_run=False, expected_content_sha256=publication("publishing").content_sha256)
        )

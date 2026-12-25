import mistralai.workflows as workflows
from worker.editorial_facebook import publish_facebook_post, reconcile_facebook_publication
from worker.editorial_models import (
    MarkPublishedInput,
    PublicationSnapshot,
    PublishDraftInput,
    PublishDraftOutput,
)
from worker.editorial_store import load_publication_snapshot, mark_published, mark_publishing


def _output(snapshot: PublicationSnapshot, dry_run: bool) -> PublishDraftOutput:
    return PublishDraftOutput(
        draft_id=snapshot.draft_id,
        status=snapshot.status,
        dry_run=dry_run,
        facebook_post_id=snapshot.facebook_post_id,
        content=snapshot.content,
    )


@workflows.workflow.define(name="assomusipromo_publish_draft")
class PublishDraftWorkflow:
    @workflows.workflow.entrypoint
    async def run(self, input: PublishDraftInput) -> PublishDraftOutput:
        snapshot = await load_publication_snapshot(input)
        if snapshot.status == "published":
            return _output(snapshot, input.dry_run)
        if input.dry_run:
            return _output(snapshot, True)
        if snapshot.status == "publishing":
            existing = await reconcile_facebook_publication(snapshot)
            if existing is None:
                raise workflows.WorkflowError("publication_outcome_unknown", non_retryable=True)
            await mark_published(MarkPublishedInput(draft_id=input.draft_id, facebook_post_id=existing.post_id))
            snapshot.facebook_post_id = existing.post_id
            snapshot.status = "published"
            return _output(snapshot, False)
        publishing = await mark_publishing(input)
        published = await publish_facebook_post(publishing)
        await mark_published(MarkPublishedInput(draft_id=input.draft_id, facebook_post_id=published.post_id))
        publishing.facebook_post_id = published.post_id
        publishing.status = "published"
        return _output(publishing, False)

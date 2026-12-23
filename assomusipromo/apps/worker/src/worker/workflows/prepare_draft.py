import mistralai.workflows as workflows
from mistralai.workflows import workflow
from worker.editorial_compose import compose_draft
from worker.editorial_models import PrepareDraftInput, PrepareDraftOutput, SaveDraftInput
from worker.editorial_sources import fetch_editorial_documents, load_editorial_inputs
from worker.editorial_store import save_draft
from worker.editorial_text import validate_composition


@workflows.workflow.define(name="assomusipromo_prepare_draft")
class PrepareDraftWorkflow:
    @workflows.workflow.entrypoint
    async def run(self, input: PrepareDraftInput) -> PrepareDraftOutput:
        if input.week_key is None:
            current = workflow.now()
            iso = current.isocalendar()
            week_key = f"{iso.year}-W{iso.week:02d}"
        else:
            week_key = input.week_key
        documents = await fetch_editorial_documents()
        editorial_inputs = await load_editorial_inputs()
        composition = await compose_draft(documents, editorial_inputs)
        allowed_sources = {document.url for document in documents} | {
            item.source_url for item in editorial_inputs.news if item.source_url
        }
        allowed_images = {item.image_url for item in editorial_inputs.news if item.image_url}
        try:
            validate_composition(composition, allowed_sources, allowed_images)
        except ValueError as error:
            raise workflows.WorkflowError(str(error), non_retryable=True) from None
        return await save_draft(
            SaveDraftInput(
                week_key=week_key,
                composition=composition,
                replace_existing=input.replace_existing,
            )
        )

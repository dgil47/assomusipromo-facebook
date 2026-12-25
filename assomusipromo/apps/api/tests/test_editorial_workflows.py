from types import SimpleNamespace
from typing import Any

import pytest
from api import editorial_workflows
from worker.editorial_models import PrepareDraftInput
from worker.workflows.prepare_draft import PrepareDraftWorkflow


async def test_workflow_start_uses_the_app_client_and_deployment(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    class Workflows:
        async def execute_workflow_async(self, **kwargs: Any) -> SimpleNamespace:
            captured.update(kwargs)
            return SimpleNamespace(execution_id="execution-1", result={})

    class Client:
        workflows = Workflows()

    monkeypatch.setattr(editorial_workflows, "mistral_client", lambda server_url: Client())
    monkeypatch.setattr(editorial_workflows.env, "workflows_base_url", "https://workflows.test")
    monkeypatch.setattr(editorial_workflows.env, "deployment_name", "deployment-test")
    await editorial_workflows.start_deployment_workflow(
        PrepareDraftWorkflow,
        PrepareDraftInput(week_key="2026-W52"),
        wait_for_result=True,
        timeout_seconds=12,
    )
    assert captured["workflow_identifier"] == "assomusipromo_prepare_draft"
    assert captured["deployment_name"] == "deployment-test"
    assert captured["input"] == {"week_key": "2026-W52"}
    assert captured["wait_for_result"] is True
    assert captured["timeout_seconds"] == 12

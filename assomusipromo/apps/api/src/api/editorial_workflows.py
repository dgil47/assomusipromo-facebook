from typing import Any

import mistralai.workflows as workflows
from env.workflows import env
from pydantic import BaseModel
from utils.mistral import mistral_client


async def start_deployment_workflow(
    workflow_class: type,
    workflow_input: BaseModel,
    *,
    wait_for_result: bool,
    timeout_seconds: float,
) -> Any:
    client = mistral_client(server_url=env.workflows_base_url)
    return await client.workflows.execute_workflow_async(
        workflow_identifier=workflows.get_workflow_definition(workflow_class).name,
        input=workflow_input.model_dump(mode="json", exclude_unset=True),
        wait_for_result=wait_for_result,
        timeout_seconds=timeout_seconds,
        deployment_name=env.deployment_name,
    )

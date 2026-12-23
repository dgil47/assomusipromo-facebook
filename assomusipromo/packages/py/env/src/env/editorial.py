from typing import Annotated

from pydantic import Field

from env import BaseEnv, WorkspaceSecret


class Env(BaseEnv):
    editorial_model: str = "mistral-small-2603"
    facebook_page_access_token: Annotated[str | None, WorkspaceSecret()] = Field(default=None, repr=False)
    facebook_page_id: str | None = None
    facebook_graph_api_base_url: str = "https://graph.facebook.com/v27.0"


env = Env()

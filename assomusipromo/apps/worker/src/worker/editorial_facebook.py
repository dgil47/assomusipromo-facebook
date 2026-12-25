from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

import mistralai.workflows as workflows
from worker.editorial_models import FacebookPostRef, PublicationSnapshot

with workflows.workflow.unsafe.imports_passed_through():
    from env.editorial import env


def _config() -> tuple[str, str, str]:
    base_url = env.facebook_graph_api_base_url.rstrip("/")
    parsed = urlparse(base_url)
    if parsed.scheme != "https" or parsed.hostname != "graph.facebook.com":
        raise workflows.WorkflowError("facebook_base_url_invalid", non_retryable=True)
    if not env.facebook_page_id or not env.facebook_page_access_token:
        raise workflows.WorkflowError("facebook_credentials_missing", non_retryable=True)
    return base_url, env.facebook_page_id, env.facebook_page_access_token


def _http_error(status_code: int) -> workflows.WorkflowError:
    return workflows.WorkflowError(
        f"facebook_http_{status_code}",
        non_retryable=400 <= status_code < 500 and status_code != 429,
    )


@workflows.activity(
    name="assomusipromo-publish-facebook-post",
    start_to_close_timeout=timedelta(seconds=30),
    retry_policy_max_attempts=1,
)
async def publish_facebook_post(snapshot: PublicationSnapshot) -> FacebookPostRef:
    import httpx

    base_url, page_id, token = _config()
    if snapshot.image_url:
        path = f"/{page_id}/photos"
        payload = {"url": snapshot.image_url, "caption": snapshot.content}
    else:
        path = f"/{page_id}/feed"
        payload = {"message": snapshot.content}
        if snapshot.source_url:
            payload["link"] = snapshot.source_url
    async with httpx.AsyncClient(base_url=base_url, timeout=20, follow_redirects=False) as client:
        response = await client.post(
            path,
            headers={"Authorization": f"Bearer {token}"},
            json=payload,
        )
    if response.status_code not in {200, 201}:
        raise _http_error(response.status_code)
    body = response.json()
    post_id = body.get("id") or body.get("post_id")
    if not isinstance(post_id, str) or not post_id:
        raise workflows.WorkflowError("facebook_response_invalid", non_retryable=True)
    return FacebookPostRef(post_id=post_id)


@workflows.activity(
    name="assomusipromo-reconcile-facebook-post",
    start_to_close_timeout=timedelta(seconds=30),
    retry_policy_max_attempts=3,
)
async def reconcile_facebook_publication(snapshot: PublicationSnapshot) -> FacebookPostRef | None:
    import httpx

    if snapshot.publication_started_at is None:
        raise workflows.WorkflowError("publication_start_missing", non_retryable=True)
    base_url, page_id, token = _config()
    async with httpx.AsyncClient(base_url=base_url, timeout=20, follow_redirects=False) as client:
        response = await client.get(
            f"/{page_id}/feed",
            headers={"Authorization": f"Bearer {token}"},
            params={"fields": "id,message,created_time,link", "limit": 50},
        )
    if response.status_code != 200:
        raise _http_error(response.status_code)
    earliest = snapshot.publication_started_at - timedelta(minutes=5)
    for post in response.json().get("data", []):
        if post.get("message") != snapshot.content:
            continue
        raw_created = post.get("created_time")
        if not isinstance(raw_created, str):
            continue
        created = datetime.fromisoformat(raw_created.replace("Z", "+00:00"))
        if created.tzinfo is None:
            created = created.replace(tzinfo=UTC)
        post_id = post.get("id")
        if created >= earliest and isinstance(post_id, str):
            return FacebookPostRef(post_id=post_id)
    return None

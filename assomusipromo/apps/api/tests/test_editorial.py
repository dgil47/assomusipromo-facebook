import pytest
from api.routers.api.editorial import require_caller
from api.routers.api.editorial.route import DraftUpdate, NewsCreate
from fastapi.testclient import TestClient
from mistralai_capabilities.apps.tokens import bound_token
from pydantic import ValidationError

from conftest import build_app


def test_editorial_routes_require_a_caller() -> None:
    client = TestClient(build_app())
    response = client.get("/api/editorial/news")
    assert response.status_code == 401
    assert response.json()["detail"] == "Authentification requise."


def test_caller_dependency_accepts_a_gateway_token() -> None:
    with bound_token("test-token"):
        require_caller()


def test_news_rejects_course_pricing() -> None:
    with pytest.raises(ValidationError, match="tarifs"):
        NewsCreate(title="Cours de batterie", body="Module de 30 cours à 615 €.")


def test_draft_update_rejects_pricing() -> None:
    with pytest.raises(ValidationError, match="tarifs"):
        DraftUpdate(content="Tarif : 20 €.", theme="Batterie")


def test_news_accepts_non_pricing_content() -> None:
    item = NewsCreate(title="Atelier de groupe", body="Venez jouer ensemble à Pornichet !")
    assert item.title == "Atelier de groupe"

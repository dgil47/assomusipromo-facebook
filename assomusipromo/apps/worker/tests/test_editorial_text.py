import pytest
from worker.editorial_models import DraftComposition
from worker.editorial_text import content_sha256, validate_composition, validate_public_text


@pytest.mark.parametrize(
    "text",
    [
        "Module de 30 cours à 615 €.",
        "Tarif : 525 euros.",
        "Prix sur demande.",
        "Adhésion 2026 : 30 EUR.",
        "Coût du stage : 20,50 €.",
    ],
)
def test_pricing_is_always_rejected(text: str) -> None:
    with pytest.raises(ValueError, match="tarifs"):
        validate_public_text(text)


def test_non_pricing_text_is_accepted() -> None:
    validate_public_text("Cours de guitare le lundi. Contactez-nous pour rejoindre l’aventure !")


def test_composition_requires_known_sources_and_external_label() -> None:
    composition = DraftComposition(
        content="Concert à Pornichet. Contactez-nous !",
        theme="Concert",
        source_urls=["https://example.test/event"],
        is_external_event=True,
    )
    with pytest.raises(ValueError, match="extérieur"):
        validate_composition(composition, {"https://example.test/event"}, set())
    composition.content = "Événement extérieur à Pornichet. Contactez-nous !"
    validate_composition(composition, {"https://example.test/event"}, set())
    with pytest.raises(ValueError, match="sources"):
        validate_composition(composition, set(), set())


def test_composition_rejects_unknown_image() -> None:
    composition = DraftComposition(
        content="Cours de chant. Contactez-nous !",
        theme="Chant",
        source_urls=["https://example.test/source"],
        image_url="https://example.test/unknown.jpg",
    )
    with pytest.raises(ValueError, match="photo"):
        validate_composition(composition, {"https://example.test/source"}, set())


def test_content_hash_is_stable() -> None:
    assert content_sha256("Bonjour") == content_sha256("Bonjour")
    assert len(content_sha256("Bonjour")) == 64

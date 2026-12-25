import hashlib
import re

from worker.editorial_models import DraftComposition

PRICING_PATTERN = re.compile(
    r"€|\b\d+(?:[.,]\d+)?\s*(?:euros?|eur)\b|\b(?:tarifs?|prix|coûts?|montants?)\b|\badhésion\b[^.\n]{0,40}\d",
    re.IGNORECASE,
)


def pricing_problem(text: str) -> str | None:
    match = PRICING_PATTERN.search(text)
    return match.group(0) if match else None


def validate_public_text(text: str) -> None:
    if pricing_problem(text):
        raise ValueError("Les tarifs, prix et montants sont interdits dans les publications.")


def content_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_composition(
    composition: DraftComposition,
    allowed_source_urls: set[str],
    allowed_image_urls: set[str],
) -> None:
    validate_public_text(composition.content)
    validate_public_text(composition.theme)
    if not composition.source_urls or any(url not in allowed_source_urls for url in composition.source_urls):
        raise ValueError("La publication doit citer uniquement des sources fournies.")
    if composition.image_url and composition.image_url not in allowed_image_urls:
        raise ValueError("La photo doit provenir des actualités fournies.")
    if composition.is_external_event and "extérieur" not in composition.content.lower():
        raise ValueError("Un événement extérieur doit être présenté comme tel.")

import json
from datetime import timedelta

import mistralai.workflows as workflows
from mistralai.workflows.plugins.mistralai import (
    ChatCompletionRequest,
    SystemMessage,
    UserMessage,
    chat_parse_to_model,
)
from worker.editorial_models import DraftComposition, EditorialInputs, SourceDocument

with workflows.workflow.unsafe.imports_passed_through():
    from env.editorial import env

SYSTEM_PROMPT = """Tu es le community manager bénévole d'AssoMusiPromo, école de musique associative à Pornichet.
Rédige un post Facebook en français de 80 à 150 mots, chaleureux et concret, avec au maximum deux emojis.
Utilise uniquement les faits présents dans les documents et actualités fournis. N'invente aucune date, heure, lieu, personne, tarif ou information.
N'écris jamais de tarif, prix, coût, montant ou somme, même pour l'adhésion ou les inscriptions.
Ne cite que les URLs présentes dans les données. Termine par une invitation à contacter AssoMusiPromo.
Si le sujet vient de la Ville de Pornichet, présente-le clairement comme un événement extérieur et ne laisse jamais entendre qu'AssoMusiPromo l'organise ou y participe.
Choisis un sujet nouveau par rapport aux thèmes récents, sauf actualité importante. image_url doit être null ou reprendre exactement une photo fournie dans les actualités."""


@workflows.activity(
    name="assomusipromo-compose-draft",
    start_to_close_timeout=timedelta(seconds=90),
    retry_policy_max_attempts=3,
)
async def compose_draft(
    documents: list[SourceDocument],
    editorial_inputs: EditorialInputs,
) -> DraftComposition:
    payload = {
        "documents": [document.model_dump(mode="json") for document in documents],
        "actualites_fournies": [item.model_dump(mode="json") for item in editorial_inputs.news],
        "themes_recents_a_eviter": editorial_inputs.recent_themes,
    }
    request = ChatCompletionRequest(
        model=env.editorial_model,
        messages=[
            SystemMessage(content=SYSTEM_PROMPT),
            UserMessage(content=json.dumps(payload, ensure_ascii=False)),
        ],
    )
    return await chat_parse_to_model(DraftComposition, request)

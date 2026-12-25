from fastapi import Depends, HTTPException, params
from mistralai_capabilities.apps.tokens import current_token


def require_caller() -> None:
    if current_token() is None:
        raise HTTPException(status_code=401, detail="Authentification requise.")


dependencies: tuple[params.Depends, ...] = (Depends(require_caller),)

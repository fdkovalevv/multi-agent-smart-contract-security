from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.session import get_session
from app.services.auth import token_is_valid
from app.services.prediction import Classifier

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")


def require_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> str:
    if not token_is_valid(token, settings):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Токен недействителен или истёк",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return settings.demo_username


def get_classifier(request: Request) -> Classifier:
    classifier: Classifier | None = request.app.state.classifier
    if classifier is None:
        raise HTTPException(status_code=503, detail="Модель недоступна")
    return classifier


Database = Annotated[Session, Depends(get_session)]
Model = Annotated[Classifier, Depends(get_classifier)]

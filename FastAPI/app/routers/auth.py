from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.config import Settings, get_settings
from app.schemas.auth import ErrorResponse, TokenResponse
from app.services.auth import issue_token

router = APIRouter(tags=["Авторизация"])


@router.post(
    "/auth/token",
    summary="Получить JWT на 30 минут",
    responses={
        401: {"model": ErrorResponse, "description": "Неверный логин или пароль"},
    },
)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenResponse:
    """Введите логин и пароль демопользователя через кнопку Authorize в Swagger UI."""
    token = issue_token(form.username, form.password, settings)
    if token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(access_token=token)

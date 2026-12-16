from datetime import UTC, datetime, timedelta
from secrets import compare_digest

import jwt

from app.config import Settings

ALGORITHM = "HS256"
TOKEN_LIFETIME = timedelta(minutes=30)


def issue_token(username: str, password: str, settings: Settings) -> str | None:
    # Сравниваем обе пары байтов, даже если имя пользователя введено неверно.
    valid_user = compare_digest(username.encode(), settings.demo_username.encode())
    valid_password = compare_digest(
        password.encode(), settings.demo_password.get_secret_value().encode()
    )
    if not (valid_user and valid_password):
        return None

    expires = datetime.now(UTC) + TOKEN_LIFETIME
    return jwt.encode(
        {"sub": settings.demo_username, "exp": expires},
        settings.jwt_secret.get_secret_value(),
        algorithm=ALGORITHM,
    )


def token_is_valid(token: str, settings: Settings) -> bool:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except jwt.InvalidTokenError:
        return False

    # После смены демопользователя старые токены теряют доступ.
    subject = payload["sub"]
    return isinstance(subject, str) and subject == settings.demo_username

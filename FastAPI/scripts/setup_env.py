"""Создать настройки для демонстрации. Существующий .env остаётся без изменений."""

from pathlib import Path
from secrets import token_hex


def main() -> None:
    template = Path(".env.example").read_text()
    for key in ("POSTGRES_PASSWORD", "DEMO_PASSWORD", "JWT_SECRET"):
        template = template.replace(f"{key}=\n", f"{key}={token_hex(24)}\n")
    path = Path(".env")
    if path.exists():
        print("Существующий .env оставлен без изменений.")
        return
    path.touch(mode=0o600, exist_ok=False)
    path.write_text(template)
    print("Настройки сохранены в .env. Пароль для Swagger указан в DEMO_PASSWORD.")


if __name__ == "__main__":
    main()

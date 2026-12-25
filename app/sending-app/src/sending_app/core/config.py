from pathlib import Path
from typing import Literal

from core_utils.core.base_config import BaseSettings
from pydantic_settings import SettingsConfigDict
from yadisk_utils.core.config import YadiskSettings

AppEnv = Literal["dev", "test", "prod"]
ENV_TO_FILE = {"dev": ".env", "test": ".env.test", "prod": ".env.prod"}


class AppSettings(BaseSettings):
    """Единая модель настроек всего приложения.

    Каждая секция соответствует имени сервиса в MainDumpService._services.
    """

    yadisk: YadiskSettings | None = None

    model_config = SettingsConfigDict(
        extra="ignore",
        env_prefix="APP_",
        env_nested_delimiter="__",
    )


def resolve_env_file(
    *, env: AppEnv | None = None, env_file: str | Path | None = None
) -> Path | None:
    if env_file is not None:
        path = Path(env_file).expanduser().resolve()
        if not path.exists():
            raise FileNotFoundError(f"Env file not found: {path}")
        return path
    if env is None:
        return None
    path = Path(ENV_TO_FILE[env])
    return path if path.exists() else None


def load_app_settings(
    *, env: AppEnv | None = None, env_file: str | Path | None = None
) -> AppSettings:
    selected = resolve_env_file(env=env, env_file=env_file)
    if selected is None:
        return AppSettings()
    return AppSettings(_env_file=selected)

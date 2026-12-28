from pathlib import Path

from core_utils.core.base_config import BaseSettings
from core_utils.core.cli_meta import cli_field
from pydantic import BaseModel as PBM
from pydantic import SecretStr, field_validator


class YadiskSettings(PBM):
    base_remote_dir: Path = cli_field(
        default=Path("/"),
        description="APP_YADISK__BASE_REMOTE_DIR Базовая удалённая директория на Яндекс.Диске",
    )
    y_client_token: SecretStr = cli_field(
        ...,  # обязательное
        description="APP_YADISK__Y_CLIENT_TOKEN OAuth-токен Яндекс.Диска",
        secret=True,
    )

    @field_validator("base_remote_dir", mode="before")
    @classmethod
    def _coerce_path(cls, v):
        if isinstance(v, (str, Path)):
            return Path(v)
        raise ValueError(f"base_remote_dir must be str|Path, got {type(v)}")


class YadiskAppSettings(BaseSettings):
    """Настройки приложения для работы с Яндекс.Диском.

    Наследует общий BaseSettings, добавляя секцию yadisk.
    """

    yadisk: YadiskSettings

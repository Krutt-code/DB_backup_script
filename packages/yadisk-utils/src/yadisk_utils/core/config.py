from pathlib import Path

from core_utils.core.base_config import BaseSettings
from pydantic import BaseModel as PBM
from pydantic import SecretStr, field_validator


class YadiskSettings(PBM):
    base_remote_dir: Path = Path("/")
    y_client_token: SecretStr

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

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import BaseModel as PBM
from pydantic import Field
from pydantic_settings import BaseSettings as PBS
from pydantic_settings import SettingsConfigDict


class DBDataSchema(PBM):
    dbms_name: str
    db_name: str

    @property
    def dump_path(self) -> Path:
        tz = ZoneInfo("Europe/Moscow")
        now = datetime.now(tz=tz)
        return Path(
            f"/{self.dbms_name}/{self.db_name}/{now.year}/{now.month}/{now.day}"
        )


class BaseSettings(PBS):
    """Базовые настройки, общие для всех сервисов."""

    db_data: DBDataSchema = Field(default_factory=DBDataSchema)

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_prefix="APP_",
        env_nested_delimiter="__",
    )

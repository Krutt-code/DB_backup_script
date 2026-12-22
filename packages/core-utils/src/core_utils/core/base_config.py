from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import BaseModel as PBM
from pydantic import Field, PrivateAttr
from pydantic_settings import BaseSettings as PBS
from pydantic_settings import SettingsConfigDict

from core_utils.core.paths import PathsConfig


class DBDataSchema(PBM):
    dbms_name: str
    db_name: str

    @property
    def dump_path(self):
        tz = ZoneInfo("Europe/Moscow")
        now = datetime.now(tz=tz)
        return Path(
            f"/{self.dbms_name}/{self.db_name}/{now.year}/{now.month}/{now.day}"
        )


class BaseSettings(PBS):
    _paths: PathsConfig = PrivateAttr(default_factory=PathsConfig)
    db_data: DBDataSchema = Field(default_factory=DBDataSchema)

    @property
    def paths(self) -> PathsConfig:
        return self._paths

    model_config = SettingsConfigDict(
        extra="ignore",
        env_file=".env",
        env_prefix="APP_",
        env_nested_delimiter="__",
    )

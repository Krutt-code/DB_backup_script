from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar, Generic, TypeVar

from pydantic import BaseModel as PBM

from core_utils.core.base_config import BaseSettings
from core_utils.core.logger import get_class_logger
from core_utils.core.paths import PathsConfig

ServiceSettingsT = TypeVar("ServiceSettingsT", bound=PBM)


class BaseDumpService(ABC, Generic[ServiceSettingsT]):
    """Базовый сервис загрузки дампа.

    Каждый наследник обязан объявить Settings - pydantic-модель
    своих специфичных настроек. Общие настройки приходят через
    `BaseSettings`.
    """

    Settings: ClassVar[type[PBM]]  # переопределяется в наследниках

    def __init__(
        self,
        settings: BaseSettings,
        service_settings: ServiceSettingsT,
        base_remote_dir: Path | str | None = None,
    ) -> None:
        self.settings = settings
        self.service_settings = service_settings
        self.base_remote_dir = (
            self._file_path_normalize(base_remote_dir)
            if base_remote_dir
            else Path("/")
        )
        self.logger = get_class_logger(self)

    @staticmethod
    def _file_path_normalize(file_path: Path | str) -> Path:
        return PathsConfig.validate_file(file_path, exists_ok=True)

    @staticmethod
    def _file_path_validate(file_path: Path | str) -> Path:
        return PathsConfig.validate_file(file_path)

    @abstractmethod
    def remote_exists(self, remote_path: Path) -> bool: ...

    @abstractmethod
    def remote_mkdir(self, remote_dir_path: Path) -> None: ...

    @abstractmethod
    def _remote_rename(self, old_remote_path: Path, new_name: str) -> bool: ...

    def remote_rename(
        self, old_remote_path: Path, new_name: str, *, exists_ok: bool = True
    ) -> Path | None:
        if not self.remote_exists(old_remote_path) and not exists_ok:
            raise ValueError(
                f"Объект {old_remote_path} не существует на удаленном хранилище"
            )

        if self._remote_rename(old_remote_path, new_name):
            return old_remote_path.with_name(new_name)
        return None

    @abstractmethod
    def remote_rm(self, remote_path: Path) -> None: ...

    @abstractmethod
    def _upload_file(
        self, local_dump_file_path: Path, remote_file_path: Path
    ) -> None: ...

    def _upload(
        self, local_dump_file_path: Path, remote_file_path: Path
    ) -> None:
        dirs = list(remote_file_path.parents)[:-1]
        dirs.reverse()
        for d in dirs:
            self.remote_mkdir(d)
        i = 1
        while self.remote_exists(remote_file_path):
            file_name = remote_file_path.name
            name = file_name.split(".")[0]
            suffix = file_name[file_name.index(".") :]

            new_name = f"{name}_{i}{suffix}" if name else f"{i}{suffix}"
            remote_file_path = remote_file_path.with_name(new_name)

            i += 1

        self._upload_file(local_dump_file_path, remote_file_path)

    def upload(
        self, local_dump_file_path: Path | str, newest_dump: bool = True
    ) -> bool:
        local_dump_file_path = self._file_path_validate(local_dump_file_path)
        file_name = local_dump_file_path.name

        newest_remote_dir_path = self.base_remote_dir / "NewestDump"
        remote_dump_dir_path = (
            self.base_remote_dir / self.settings.db_data.dump_path
        )

        newest_remote_file_path = newest_remote_dir_path / file_name
        remote_dump_file_path = remote_dump_dir_path / file_name

        if newest_dump:
            self.logger.info("Заменяем новейший дамп...")
            old_newest_remote_dir_path = self.remote_rename(
                newest_remote_dir_path, "Old_NewestDump"
            )
            self._upload(local_dump_file_path, newest_remote_file_path)
            if old_newest_remote_dir_path:
                self.remote_rm(old_newest_remote_dir_path)
            self.logger.info(
                f"Новейший дамп загружен в {newest_remote_file_path}!"
            )

        self.logger.info("Начинаем загружать резервный дамп...")
        self._upload(local_dump_file_path, remote_dump_file_path)
        self.logger.info("Резервный дамп загружен!")

        return True

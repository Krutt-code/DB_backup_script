from pathlib import Path
from typing import ClassVar

from core.config import AppEnv, load_app_settings
from core_utils.core.logger import get_class_logger
from core_utils.schemas import BaseDumpService
from yadisk_utils.service import YadiskService


class MainDumpService:
    _services: ClassVar[dict[str, type[BaseDumpService]]] = {
        "yadisk": YadiskService,
    }

    def __init__(
        self,
        *services: str,
        env: AppEnv | None = None,
        env_file: Path | str | None = None,
    ) -> None:
        self.services = services
        self.logger = get_class_logger(self)

        self.settings = load_app_settings(env=env, env_file=env_file)

    def run_upload(
        self, local_dump_file_path: Path | str, newest_dump: bool = True
    ) -> None:
        for name in self.services:
            service_cls = self._services.get(name)
            if service_cls is None:
                self.logger.warning("Unknown service: %s", name)
                continue

            # Собираем service_settings из общего settings по имени секции
            service_settings = getattr(self.settings, name, None)
            if service_settings is None:
                raise RuntimeError(
                    f"В настройках нет секции '{name}' для сервиса {service_cls.__name__}"
                )

            obj = service_cls(
                settings=self.settings,
                service_settings=service_settings,
            )
            obj.upload(
                local_dump_file_path=local_dump_file_path,
                newest_dump=newest_dump,
            )

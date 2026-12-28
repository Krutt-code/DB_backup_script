from pathlib import Path
from typing import ClassVar

from core_utils.core.logger import get_class_logger
from core_utils.schemas import BaseDumpService
from yadisk_utils.service import YadiskService

from sending_app.core.config import AppSettings


class MainDumpService:
    _services: ClassVar[dict[str, type[BaseDumpService]]] = {
        "yadisk": YadiskService,
    }

    def __init__(
        self,
        *services: str,
        settings: AppSettings | None = None,
    ) -> None:
        self.services = services
        self.logger = get_class_logger(self)

        self.settings = settings or AppSettings()

        if self.settings.db_data is None:
            raise RuntimeError(
                "Не заданы общие настройки db_data. "
                "Укажите APP_DB_DATA__DBMS_NAME / APP_DB_DATA__DB_NAME "
                "или --db_data__dbms_name / --db_data__db_name."
            )

    def run_upload(
        self, local_dump_file_path: Path | str, newest_dump: bool = True
    ) -> None:
        self.logger.info("Начинаем загрузку дампа в сервисы...")
        for name in self.services:
            service_cls = self._services.get(name)
            if service_cls is None:
                self.logger.warning("Неизвестный сервис: %s", name)
                continue
            self.logger.info(f"Загружаем дамп в сервис {name}")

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
        self.logger.info("Загрузка в все сервисы завершена!")

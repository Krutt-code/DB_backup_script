import weakref
from pathlib import Path

import yadisk
from core_utils.schemas import BaseDumpService

from yadisk_utils.core.config import YadiskAppSettings, YadiskSettings


class YadiskService(BaseDumpService[YadiskSettings]):
    Settings = YadiskSettings

    def __init__(
        self,
        settings: YadiskAppSettings,
        service_settings: YadiskSettings | None = None,
        base_remote_dir: Path | str | None = None,
    ) -> None:
        # если service_settings не передали — берём из общих
        service_settings = service_settings or settings.yadisk
        super().__init__(
            settings=settings,
            service_settings=service_settings,
            base_remote_dir=base_remote_dir
            or service_settings.base_remote_dir,
        )

        self.session: yadisk.Client = self._get_session()
        self._finalizer = weakref.finalize(self, self._cleanup, self.session)

    def _get_session(self):
        return yadisk.YaDisk(
            token=self.service_settings.y_client_token.get_secret_value()
        )

    @staticmethod
    def _cleanup(session):
        try:
            session.close()
            print("Сессия закрыта")  # TODO: Убрать вывод после тестирования
        except Exception:
            pass

    def close(self):
        self._cleanup(self.session)

    def remote_exists(self, remote_path: Path) -> bool:
        return self.session.exists(str(remote_path))

    def upload(
        self, local_dump_file_path: Path | str, newest_dump: bool = True
    ) -> bool:
        with self.session:
            if not self.session.check_token():
                self.logger.error("Не получилось авторизоваться")
                return False

            return super().upload(local_dump_file_path, newest_dump)

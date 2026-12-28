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
        service_settings: YadiskSettings,
        base_remote_dir: Path | str | None = None,
    ) -> None:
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
    def _get_app_path(path: Path | str) -> str:
        return f"app:{path}"

    @staticmethod
    def _cleanup(session):
        try:
            session.close()
        except Exception:
            pass

    def close(self):
        self._cleanup(self.session)

    def remote_exists(self, remote_path: Path) -> bool:
        return self.session.exists(self._get_app_path(remote_path))

    def remote_mkdir(self, remote_dir_path: Path) -> None:
        try:
            self.session.mkdir(self._get_app_path(remote_dir_path))
        except yadisk.exceptions.DirectoryExistsError:
            pass

    def _remote_rename(self, old_remote_path: Path, new_name: str) -> bool:
        if not self.remote_exists(old_remote_path):
            return False
        self.session.rename(self._get_app_path(old_remote_path), new_name)
        return True

    def remote_rm(self, remote_path: Path) -> None:
        self.session.remove(self._get_app_path(remote_path), permanently=True)

    def _upload_file(
        self, local_dump_file_path: Path, remote_file_path: Path
    ) -> None:
        self.session.upload(
            str(local_dump_file_path),
            self._get_app_path(remote_file_path),
            overwrite=True,
        )
        self.logger.info(
            f"Переносим файл {local_dump_file_path} на яндекс диск: {remote_file_path}"
        )

    def upload(
        self, local_dump_file_path: Path | str, newest_dump: bool = True
    ) -> bool:
        with self.session:
            if not self.session.check_token():
                self.logger.error("Не получилось авторизоваться")
                return False

            return super().upload(local_dump_file_path, newest_dump)

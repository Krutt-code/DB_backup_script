from __future__ import annotations

import argparse
from pathlib import Path

from sending_app.core.cli_settings import add_common_args, add_service_args
from sending_app.core.config import AppSettings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="sending-app",
        description="Загрузка дампа БД в удалённые хранилища",
    )
    parser.add_argument(
        "--env",
        choices=["dev", "test", "prod"],
        default=None,
        help="Окружение (выбирает .env / .env.test / .env.prod)",
    )
    parser.add_argument(
        "--env-file",
        type=Path,
        default=None,
        help="Путь до .env файла (переопределяет --env)",
    )
    parser.add_argument(
        "--dump-file",
        type=Path,
        required=True,
        help="Путь до локального файла дампа",
    )
    parser.add_argument(
        "--newest-dump",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Обновлять ли директорию NewestDump",
    )

    from sending_app.main_dump_service import MainDumpService

    add_common_args(
        parser,
        AppSettings,
        exclude=set(MainDumpService._services),
        group_title="общие настройки",
    )

    for name, service_cls in MainDumpService._services.items():
        add_service_args(parser, name, service_cls.Settings)

    return parser

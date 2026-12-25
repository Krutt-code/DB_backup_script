from __future__ import annotations

import argparse
from pathlib import Path

from sending_app.core.cli_settings import add_service_subparser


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

    subparsers = parser.add_subparsers(
        dest="services",
        required=True,
        title="сервисы",
        description="Какие сервисы использовать. Флаги внутри — переопределения настроек.",
    )

    from main_dump_service import MainDumpService

    for name, service_cls in MainDumpService._services.items():
        add_service_subparser(subparsers, name, service_cls.Settings)

    return parser

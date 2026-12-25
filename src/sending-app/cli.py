import argparse


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="sending-app")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # core = subparsers.add_parser("core", help="Общие настройки")
    # core_sub = core.add_subparsers(dest="core_cmd", required=True)
    #
    # core_params = core_sub.add_parser("core_params", help="Общие параметры")
    #
    # dbms_name
    # db_name

    # yadisk = subparsers.add_parser(
    #     "yadisk", help="Управление yadisk загрузкой"
    # )
    # yd_sub = yadisk.add_subparsers(dest="yadisk_cmd", required=True)
    #
    # run = yd_sub.add_parser(
    #     "run",
    #     help="Запустить watchdog в foreground (обычно используется systemd сервисом)",
    # )
    # run.add_argument(
    #     "--env-file",
    #     type=Path,
    #     default=None,
    #     help="Путь к .env (MY* переменные для БД). Полезно для Windows Scheduled Task.",
    # )

    return parser
